"""Reproducible, single-product commercial panel. No input files or network.

Each week closes in this order: spending, orders, then CRM activities.
Orders depend only on *prior* personal contacts. An order is observable on
its as_of week; the latest version replaces, never adds to, the prior one.
Use snapshot() for analysis. The simulator's truth table is for audits only.

Table keys and units:
    facilities: facility_id → region, territory, rep, kind, size (fixed scale)
    hcps: hcp_id → facility_id (one affiliation throughout)
    contacts: event_id → week, facility_id, hcp_id, kind, minutes of rep time
    marketing: (region, week, channel) → spend in yen
    orders: (facility_id, week, as_of) → quantity in units, zero if absent
    truth: facility_id → latent interest, first_week (zero if never ordered)
"""
from math import cos, exp, pi, sin
from random import Random

PRODUCT = "AM-01"  # Constant across all tables. Week 1 is launch.
CUTOFF, END, CLOSE = 156, 169, 173
REGIONS = ("R1", "R2", "R3", "R4")
CHANNELS = ("webinar", "regional", "media", "email", "ondemand")
MEANS = (577_000, 481_000, 385_000, 96_000, 385_000)  # yen / region / week
_BETA = (0.50, 0.34, 0.44, 0.16, 0.22)


def _campaigns(rng):
    """Independent campaigns plus a seasonal calendar and four-week flights."""
    rows, demand, webinar = [], {}, {}
    for i, region in enumerate(REGIONS):
        stock = [0.0] * len(CHANNELS)
        for week in range(1, END + 1):
            angle = 2 * pi * week / 52
            if (week - 1) % 4 == 0:
                flight = [rng.uniform(0.48, 1.52) for _ in CHANNELS]
            log_demand = 0.09 * sin(angle) + 0.03 * cos(angle)
            for j, (channel, mean) in enumerate(zip(CHANNELS, MEANS)):
                scale = 1 + (i - 1.5) * 0.03 + 0.10 * sin(angle + j)
                spend = round(mean * scale * flight[j] * rng.uniform(0.68, 1.32))
                rows.append(dict(region=region, week=week, channel=channel, spend=spend))
                stock[j] = 0.5 * stock[j] + spend
                response = stock[j] / (stock[j] + 2 * mean)
                log_demand += _BETA[j] * (response - 0.5)
                if channel == "webinar":
                    webinar[region, week] = spend / mean
            demand[region, week] = exp(log_demand)
    return rows, demand, webinar


def _contacts(rng, site, people, interest, webinar, rows):
    """Unobserved interest drives targeting. Follow-ups keep the same HCP."""
    previous, last_week, person = None, 0, None
    for week in range(1, END + 1):
        recent = previous if week - last_week <= 2 else None
        p_follow = 0.32 if recent == "webinar" else 0
        p_visit = 0.045 + 0.45 * interest ** 2
        p_web = (0.16 if recent == "visit" else 0.045) * webinar[site["region"], week]
        draw = rng.random()
        if draw < p_follow:
            kind, minutes = "followup", 30
        elif draw < p_web + p_follow:
            kind, minutes = "webinar", 0  # no individual rep minutes
            if recent != "visit":
                person = rng.choice(people)
        elif draw < p_web + p_visit + p_follow:
            kind, minutes = "visit", 60
            person = rng.choice(people)
        else:
            continue
        rows.append(dict(event_id=f"E{len(rows) + 1:06}", week=week,
                         facility_id=site["facility_id"], hcp_id=person,
                         kind=kind, minutes=minutes))
        previous, last_week = kind, week


def _orders(rng, site, interest, events, demand, world, rows):
    """Common random numbers couple the base and zero-contact-effect worlds."""
    first = 0
    latest = {}
    for week in range(1, END + 1):
        # Draw even if ineligible, so adoption timing cannot shift later draws.
        adopt, repeat, noise = rng.random(), rng.random(), rng.uniform(0.8, 1.2)
        delay, revise, correction = rng.random(), rng.random(), rng.random()
        effect = 0.0
        if world == "base":
            for kind, gain in (("visit", 0.001), ("webinar", 0.0005), ("followup", 0.0014)):
                if week - latest.get(kind, -10) <= 4:
                    effect += gain
        # No visit-count threshold, even in the base world.
        hazard = (0.0014 + 0.014 * interest ** 2) * (1 + 1.8 * exp(-week / 18))
        if not first and adopt < hazard + effect:
            first = week
        if first and (first == week or repeat < 0.90):
            quantity = round(site["size"] * demand[site["region"], week] * noise)
            lag = 0 if delay < 0.65 else 1 if delay < 0.90 else 2
            row = dict(facility_id=site["facility_id"], week=week,
                       as_of=week + lag, quantity=quantity)
            if revise < 0.08:
                delta = max(1, round(0.10 * quantity))
                rows.append(dict(row, quantity=quantity + (delta if correction < 0.5 else -delta)))
                row["as_of"] = week + (3 if correction < 0.5 else 4)
            rows.append(row)
        if week in events:
            latest[events[week]] = week
    return first


def generate(seed=2027, world="base"):
    """Return five versioned or immutable source tables and a separate oracle.

    The null removes all personal-contact effects on first adoption. Regional
    advertising still changes quantities on positive orders. Neither world is empirical data.
    """
    if world not in ("base", "null"):
        raise ValueError("world must be 'base' or 'null'")
    sites, hcps, contacts, orders, truth = [], [], [], [], []
    marketing, demand, webinar = _campaigns(Random(f"{seed}/campaign"))
    population = Random(f"{seed}/sites")
    for i in range(720):
        fid = f"F{i + 1:04}"
        hospital = i % 60 < 20
        site = dict(facility_id=fid, region=REGIONS[i // 180], territory=f"T{i // 60 + 1:02}",
                    rep=f"M{2 * (i // 60) + i % 2 + 1:02}",
                    kind="hospital" if hospital else "clinic",
                    size=population.randint(25, 70) if hospital else population.randint(8, 30))
        sites.append(site)
        people = []
        for _ in range(4 if hospital else 1):
            person = f"H{len(hcps) + 1:04}"
            hcps.append(dict(hcp_id=person, facility_id=fid))
            people.append(person)
        interest = population.random()
        start = len(contacts)
        _contacts(Random(f"{seed}/{fid}/crm"), site, people, interest, webinar, contacts)
        events = {r["week"]: r["kind"] for r in contacts[start:]}
        first = _orders(Random(f"{seed}/{fid}/sales"), site, interest, events, demand, world, orders)
        truth.append(dict(facility_id=fid, interest=interest, first_week=first))
    return dict(facilities=sites, hcps=hcps, contacts=contacts, marketing=marketing,
                orders=orders, truth=truth)


def snapshot(data, as_of=CUTOFF):
    """Latest known order quantities per facility-week. Treat returned rows as read-only."""
    if type(as_of) is not int or not 0 <= as_of <= CLOSE:
        raise ValueError(f"as_of must be an integer between 0 and {CLOSE}")
    latest = {}
    for row in data["orders"]:
        if row["as_of"] <= as_of and row["week"] <= as_of:
            key = row["facility_id"], row["week"]
            if key not in latest or latest[key]["as_of"] < row["as_of"]:
                latest[key] = row
    return dict(facilities=data["facilities"], hcps=data["hcps"],
                contacts=[r for r in data["contacts"] if r["week"] <= as_of],
                marketing=[r for r in data["marketing"] if r["week"] <= as_of],
                orders=list(latest.values()))

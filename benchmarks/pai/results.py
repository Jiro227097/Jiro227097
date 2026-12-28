"""Check published counts. Optional local ZIP input checks them against study ledgers."""
import argparse
import csv
import io
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

# Redacted counts by domain, repair category and retrieval configuration.
# Export any one with --csv answers, --csv repairs or --csv retrieval.
TABLES = {
    "answers": """model,domain,responses,content_n,content_ok,format_n,format_ok,both_ok,code_n,code_ok,empty,text_by_30s
Qwen4,code,30,0,0,30,29,0,30,30,0,28
Qwen4,aime,30,30,21,30,8,8,0,0,7,13
Qwen4,mmlu,100,100,83,100,81,71,0,0,3,88
Qwen4,gpqa,50,50,35,50,21,21,0,0,12,31
Qwen4,ifeval,50,0,0,50,44,0,0,0,2,45
Qwen4,numeric,50,49,49,49,44,44,0,0,0,50
Qwen4,japanese,30,30,29,30,25,24,0,0,0,30
DeepSeek,code,30,0,0,30,13,0,30,30,0,26
DeepSeek,aime,30,30,17,30,20,17,0,0,10,6
DeepSeek,mmlu,100,100,78,100,93,78,0,0,7,85
DeepSeek,gpqa,50,50,33,50,36,33,0,0,14,22
DeepSeek,ifeval,50,0,0,50,49,0,0,0,1,49
DeepSeek,numeric,50,49,49,49,49,49,0,0,0,50
DeepSeek,japanese,30,30,29,30,26,26,0,0,1,29
Mistral,code,30,0,0,30,30,0,30,30,0,28
Mistral,aime,30,30,23,30,23,23,0,0,7,11
Mistral,mmlu,100,100,83,100,100,83,0,0,0,89
Mistral,gpqa,50,50,38,50,39,38,0,0,11,30
Mistral,ifeval,50,0,0,50,50,0,0,0,0,42
Mistral,numeric,50,49,49,49,49,49,0,0,0,50
Mistral,japanese,30,30,30,30,30,30,0,0,0,30
""",
    "repairs": """model,category,tasks,fixed_ok,unjudged,ready_60s,ready_120s,ready_180s,ready_300s,ready_600s,added_test_block,format_block,quota_evidence_block,unchanged
Qwen4,missing,4,3,1,0,2,3,3,3,0,0,1,4
Qwen4,keys,4,4,0,0,3,3,3,3,1,0,0,4
Qwen4,period,4,4,0,0,2,3,3,3,1,0,0,4
Qwen4,scale,4,3,1,0,2,3,3,3,0,1,0,4
Qwen4,filters,4,3,1,0,1,2,2,2,1,1,0,4
DeepSeek,missing,4,4,0,0,0,4,4,4,0,0,0,4
DeepSeek,keys,4,4,0,0,3,4,4,4,0,0,0,4
DeepSeek,period,4,4,0,0,0,4,4,4,0,0,0,4
DeepSeek,scale,4,4,0,0,1,2,4,4,0,0,0,4
DeepSeek,filters,4,4,0,0,1,4,4,4,0,0,0,4
Mistral,missing,4,4,0,0,3,4,4,4,0,0,0,4
Mistral,keys,4,4,0,0,3,4,4,4,0,0,0,4
Mistral,period,4,4,0,0,3,4,4,4,0,0,0,4
Mistral,scale,4,4,0,0,4,4,4,4,0,0,0,4
Mistral,filters,4,4,0,0,3,3,3,3,1,0,0,4
""",
    "retrieval": """arm,answerable,unsupported,top3,correct,wrong_positive,missed,correct_refusals,false_support,shown,cross_language_ok,japanese_ok,p50_ms
E5.off.hybrid,60,20,59,41,11,8,13,7,59,11,30,17.3
E5.off.stock,60,20,59,43,6,11,14,6,55,12,31,1111.9
M3.BR.dense,60,20,60,50,5,5,13,7,62,18,32,595.0
M3.QR.dense,60,20,60,50,5,5,13,7,62,18,32,1397.9
M3.off.dense,60,20,59,48,5,7,13,7,60,16,32,41.7
Q06.QR.dense,60,20,60,50,5,5,15,5,60,18,32,1433.4
""",
}

MODELS = {"qwen": "Qwen4", "deepseek": "DeepSeek", "mistral": "Mistral"}
DOMAINS = dict(gpqa=50, mmlu=100, aime=30, code=30, ifeval=50, numeric=50, japanese=30)
TYPES = ("missing", "keys", "period", "scale", "filters")
ARMS = ("E5.off.stock", "E5.off.hybrid", "M3.off.dense", "M3.BR.dense",
        "M3.QR.dense", "Q06.QR.dense")
CUTS = (60, 120, 180, 300, 600)
FIELDS = {
    "answers": "model domain responses content_n content_ok format_n format_ok both_ok "
               "code_n code_ok empty text_by_30s",
    "repairs": "model category tasks fixed_ok unjudged ready_60s ready_120s ready_180s "
               "ready_300s ready_600s added_test_block format_block quota_evidence_block unchanged",
    "retrieval": "arm answerable unsupported top3 correct wrong_positive missed "
                 "correct_refusals false_support shown cross_language_ok japanese_ok p50_ms",
}


def require(holds, message):
    if not holds:
        raise ValueError(message)


def yes(rows, name):
    return sum(r[name] == "1" for r in rows)


def from_zip(path):
    """Read only three CSV members. Never extract files or run bundled code."""
    with zipfile.ZipFile(path) as z:
        def read(member):
            info = z.getinfo(member)
            require(z.namelist().count(member) == 1 and info.file_size <= 2_000_000, member)
            return list(csv.DictReader(io.StringIO(z.read(info).decode("utf-8-sig"))))

        h = read("08HI/H_trials.csv")
        i = read("08HI/I_trials.csv")
        j = read("08J/trials.csv")

    def grouped(rows, size):
        ids = defaultdict(set)
        parts = defaultdict(list)
        for r in rows:
            if r["model"] == "glm":
                require(r["status"] == "hold", "Unexpected GLM trial")
                continue
            m = MODELS[r["model"]]
            require(r["status"] == "settled", "Unsettled measured model")
            ids[m].add((r["domain"], r["item"]))
            parts[m, r["domain"]].append(r)
        require(len(rows) == 4 * size and sum(map(len, parts.values())) == 3 * size,
                "Unexpected size")
        require(all(ids[m] == ids["Qwen4"] and len(ids[m]) == size for m in MODELS.values()),
                "Unmatched tasks")
        return parts

    data = {k: {} for k in FIELDS}
    for key, rows in grouped(h, 340).items():
        out = [len(rows)]
        for k in ("semantic", "format"):
            out.extend([sum(r[k] != "" for r in rows), yes(rows, k)])
        joint = sum(r["semantic"] == r["format"] == "1" for r in rows)
        require(joint == yes(rows, "both"), key)
        out.extend([joint, sum(r["execution"] != "" for r in rows), yes(rows, "execution"),
                    yes(rows, "empty"), sum(bool(r["nonblank_s"]) and float(r["nonblank_s"]) <= 30
                                            for r in rows)])
        data["answers"][key] = out

    for key, rows in grouped(i, 20).items():
        ready = [r for r in rows if r["review"] == "1"]
        require(all(r["correct"] == r["limits_proved"] == r["isolation_ok"] == "1"
                    and 0 <= float(r["t_review_s"]) <= 600 for r in ready), key)
        by = [sum(float(r["t_review_s"]) <= t for r in ready) for t in CUTS]
        why = Counter(r["reason"] for r in rows)
        data["repairs"][key] = [len(rows), yes(rows, "correct"), sum(r["correct"] == "" for r in rows),
                               *by, why["proposal_tests"], why["invalid_proposal"], why["cgroup"],
                               yes(rows, "original_ok")]

    arms = defaultdict(list)
    for r in j:
        if r["stage"] == "hold":
            arms[".".join(r[k] for k in ("encoder", "rerank", "view"))].append(r)
    panel = {(r["role"], r["item"]) for r in arms["E5.off.stock"]}
    for name, rows in arms.items():
        require(len(panel) == len(rows) == 80 and panel == {(r["role"], r["item"]) for r in rows}, name)
        pos = [r for r in rows if r["role"] == "positive"]
        neg = [r for r in rows if r["role"] == "negative"]
        correct = [r for r in pos if r["shown"] == r["source_ok"] == r["page_ok"] == r["key_in_quote"] == "1"]
        hits = sum(0 < int(r["rank"]) <= 3 for r in pos)
        times = sorted(sum(int(v) for k, v in r.items() if k.endswith("_ns")) for r in rows)
        lang = Counter(r["direction"] for r in correct)
        data["retrieval"][(name,)] = [len(pos), len(neg), hits, len(correct),
              yes(pos, "shown") - len(correct), len(pos) - yes(pos, "shown"),
              len(neg) - yes(neg, "shown"), yes(neg, "shown"), yes(rows, "shown"),
              lang["EJ"] + lang["JE"], lang["JJ"], round(times[39] / 1e6, 1)]
    return data


def read_public():
    data = {}
    for file, fields in FIELDS.items():
        rows = {}
        width = 1 if file == "retrieval" else 2
        with io.StringIO(TABLES[file]) as stream:
            reader = csv.reader(stream)
            require(next(reader) == fields.split(), file + " header")
            for row in reader:
                key = tuple(row[:width])
                require(len(row) == len(fields.split()) and key not in rows, key)
                nums = [float(v) if k == "p50_ms" else int(v)
                        for k, v in zip(fields.split()[width:], row[width:])]
                require(all(0 <= n < 1_000_000 for n in nums), key)
                rows[key] = nums
        data[file] = rows
    return data


def check(data):
    h, i, j = (data[f] for f in FIELDS)
    require(set(h) == {(m, d) for m in MODELS.values() for d in DOMAINS}, "Answer panel")
    require(set(i) == {(m, d) for m in MODELS.values() for d in TYPES}, "Repair panel")
    require(set(j) == {(a,) for a in ARMS}, "Retrieval arms")
    for (_, d), (n, cn, c, fn, f, b, en, e, empty, early) in h.items():
        require(n == DOMAINS[d] and fn == n - (d == "numeric"), d)
        require(cn == (0 if d in ("code", "ifeval") else fn) and en == (30 if d == "code" else 0), d)
        require(c <= cn and f <= fn and e <= en and max(0, c + f - fn) <= b <= min(c, f), d)
        require(early + empty <= n and max(c, f, e) <= n - empty, d)
    for (m, d), row in i.items():
        n, fixed, unknown, *tail = row
        curve = tail[:5]
        added, form, quota, intact = tail[5:]
        require(n == intact == 4 and curve == sorted(curve), (m, d))
        require(unknown == form + quota and fixed == curve[-1] + added and fixed + unknown == n, (m, d))
    for (a,), (p, n, hits, good, wrong, miss, reject, unsupported, shown, cross, jp, ms) in j.items():
        require(p == 60 and n == 20 and good <= hits <= p and good + wrong + miss == p, a)
        require(reject + unsupported == n and shown == good + wrong + unsupported, a)
        require(cross <= 23 and jp <= 37 and cross + jp == good and ms > 0, a)


def totals(table, name):
    return [sum(col) for col in zip(*(row for key, row in table.items() if key[0] == name))]


def summarize(data):
    for name in MODELS.values():
        n, cn, c, fn, f, b, en, e, empty, early = totals(data["answers"], name)
        tasks, _, _, *rest = totals(data["repairs"], name)
        print(f"{name}: content {c}/{cn}, format {f}/{fn}, both {b}/{cn}, code {e}/{en}, "
              f"empty {empty}/{n}, body by 30s {early}/{n}")
        print(f"  Ready out of {tasks}: " + ", ".join(f"{t}s {x}" for t, x in zip(CUTS, rest)))
    for (a,), r in data["retrieval"].items():
        print(f"{a}: top 3 {r[2]}/{r[0]}, correct {r[3]}/{r[0]}, "
              f"refusals {r[6]}/{r[1]}, wrong {r[4] + r[7]}/{r[8]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, help="Optional original private review ZIP")
    parser.add_argument("--page", type=Path, help="Check the data embedded in the portfolio HTML")
    parser.add_argument("--csv", choices=FIELDS, help="Write one validated table to stdout")
    args = parser.parse_args()
    source = args.archive
    public = read_public()
    check(public)
    if args.page:
        page = args.page.read_text(encoding="utf-8")
        found = re.findall(r'<script type="application/json" id="study-tables">(.*?)</script>', page, re.S)
        require(len(found) == 1 and json.loads(found[0]) == TABLES, "Portfolio data differ")
    if source is not None:
        require(from_zip(source) == public, "Study ledger aggregates differ")
    if args.csv:
        sys.stdout.write(TABLES[args.csv])
        sys.exit(0)
    if args.page:
        print("Portfolio matches all three published tables.")
    if source:
        print("All published data rows match the supplied ledgers.")
    summarize(public)
    print("Aggregate checks passed. Underlying execution and private scoring were not audited.")

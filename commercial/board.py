"""Offline data contract for the Aomisaki decision room. From the repository root,
python commercial/board.py recomputes and checks every deterministic input.
Use --write to update the data block after reviewing model changes. Run
python commercial/invest.py --pymc separately for the independent sampler audit.
"""
from pathlib import Path
import sys, json, re, math, argparse
from collections import Counter
if __package__:
    from . import resources, journey, invest, generate, report
else:
    import resources, journey, invest, generate, report

PAGE = Path(__file__).resolve().parents[1] / "docs/commercial/board.html"
BLOCK = re.compile(r'(<script id="board-data" type="application/json">)(.*?)(</script>)',re.S)

def pack():
    raw = generate.generate(seed=2027)
    ledger = generate.snapshot(raw,156)
    ids = {s["facility_id"] for s in ledger["facilities"]}
    if len(ids)!=720 or len({e['event_id'] for e in ledger['contacts']})!=len(ledger['contacts']):
        raise ValueError('Invalid CRM keys')
    if len({(o['facility_id'],o['week']) for o in ledger['orders']})!=len(ledger['orders']):
        raise ValueError('More than one order version')
    if any(e["facility_id"] not in ids for k in ['contacts','orders','hcps'] for e in ledger[k]):
        raise ValueError('Unknown facility')
    buys={o["facility_id"] for o in ledger["orders"] if o["quantity"]>0}
    recent=Counter(e['facility_id'] for e in ledger['contacts'] if e['week']>=144)
    regular=Counter(e['facility_id'] for e in ledger['contacts'] if e['week']>=144 and e["kind"]=="visit")
    def i(s): return int(s[1:])
    crm=[[i(s['facility_id']),int(s['kind']=='hospital'),int(s['facility_id'] in buys),
          regular[s['facility_id']],recent[s['facility_id']]] for s in ledger['facilities']]
    assert [sum(1 for _,_,b,v,c in crm if not b and eligible(v,c)) for eligible in
            (lambda v,c:True,lambda v,c:v==0,lambda v,c:c==0)]==[248,77,36]
    assert [r[0] for r in crm]==list(range(1,721))
    res=resources.snapshot()
    resources.check(res)
    findings=journey.snapshot()
    journey.check(findings)
    params=invest._prepare(raw)
    invest._check(params)
    return dict(seed=2027, cut=156, product="AM-01", resources=res, journey=findings,
                market=params[0], crm=crm, pools=report.pools(ledger))

def verify(actual,expected,key='root'):
    if isinstance(expected,dict) and isinstance(actual,dict) and actual.keys()==expected.keys():
        for k,v in expected.items():verify(actual[k],v,key+'.'+k)
    elif isinstance(expected,list) and isinstance(actual,list) and len(actual)==len(expected):
        for i,v in enumerate(expected):verify(actual[i],v,f'{key}[{i}]')
    elif type(expected) is float and type(actual) is float:
        if not math.isclose(actual,expected,rel_tol=1e-8,abs_tol=1e-8):raise ValueError(key)
    elif type(actual)!=type(expected) or actual!=expected:raise ValueError(key)

if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--json',action='store_true')
    opt=cli.parse_args()
    result=pack()
    encoded=json.dumps(result,allow_nan=False,separators=(',',':'),sort_keys=True)
    if opt.json:
        print(encoded)
        sys.exit()
    html=PAGE.read_text(encoding='utf8')
    if len(BLOCK.findall(html))!=1:raise ValueError('Missing or duplicate data block')
    if opt.write:
        PAGE.write_text(BLOCK.sub(lambda m:m[1]+encoded.replace('<',r'\u003c')+m[3],html),encoding='utf8')
    verify(json.loads(BLOCK.search(PAGE.read_text(encoding='utf8'))[2]),result)
    print("Verified five-channel forecast, weekly cohorts, 20 seeds, territory inputs and CRM pools.")

"""Read only the prior aggregate. No recordings, samples or model execution."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REPO = 'TrillionniumFoundation/hepta-private-ci'
REVISION = 'dcda588b8f16bd3abaf886adbf5469abd1ac5ea5'
PREFIX = 'tools/hcsn/programmed_stem_20261230/all_triples/'
PINS = {
    "count.py": {
        "blob": "53486a84f7ce01a6d9f78269b8c8600057815675",
        "sha256": "c39157731372961ab0e99e0810683dc9bd2529afc4c4ef86bae11c678166cfee"
    },
    "README_ZH.md": {
        "blob": "29e32a8726fad7381842a310e3f08fb819c6d5c3",
        "sha256": "54fb14fa7afe559aa9f384b64854f7521c7ce4b3cba0266cab42e5ab539e5d43"
    },
    "RESULTS.json": {
        "blob": "e3936d02d00ea456375a344fe20695bdcad99141",
        "sha256": "d8f393f6c6491b7051faeaff0a18f3ffd27d9155c1af4be04c5b66a1d4c5e853"
    }
}
PANELS = ('prior','reserve','third')


def check(test,label):
    if not test:
        raise ValueError(label)


def extract(raw):
    check(sha256(raw).hexdigest()==PINS['RESULTS.json']['sha256'],'source drift')
    data = json.loads(raw)
    check(data['authority']=='DENY_ALL' and data['executed'] is False
          and data['external_actions']==0,'scope')
    check(set(data['panels'])==set(PANELS),'panels')
    result = {}
    for panel in PANELS:
        row = data['panels'][panel]
        check(row['triples']==row['n']**3,'Cartesian count')
        by = row['by_digit']
        check(set(by)==set(map(str,range(10))),'class count')
        for key,total in row['full'].items():
            check(sum(item[key] for item in by.values())==total,'sum '+key)
        for key,total in row['brute'].items():
            check(row['full'][key]==total,'published brute '+key)
        fields = ['tp_voice','fp_voice','add_pairs','add_correct','add_voice_conflict','add_harm']
        result[panel] = dict(n=row['n'],totals=row['full'],
                             classes=[[by[str(d)][k] for k in fields] for d in range(10)])
    check(sum(p['n']**3 for p in result.values())==data['triples'],'product count')
    return dict(columns=fields,panels=result,source=dict(repository=REPO,commit=REVISION,
                directory=PREFIX,sha256=PINS['RESULTS.json']['sha256']))


@dataclass(frozen=True)
class Row:
    digit: int
    t: int
    f: int
    r: int
    g: int

    @property
    def fee(self):
        return (self.r-self.g)*(self.t+self.f)

    @property
    def correct(self):
        return self.t*self.g

    @property
    def errors(self):
        return self.f*self.g+self.fee


def groups(panel):
    rows = []
    for d,items in enumerate(panel['classes']):
        check(all(type(z) is int and z>=0 for z in items),'count')
        t,f,r,c,cost,h = items
        check(t>0 and f>0 and c%t==0,'positive voice bins')
        item = Row(d,t,f,r,c//t)
        check(item.g<=r and item.g*f==cost and item.errors==h,'per-class identity')
        rows.append(item)
    check(len(rows)==10 and sum(x.f+x.t for x in rows)==panel['n'],'voice count')
    for field,total in (('correct','add_correct'),('errors','add_harm')):
        check(sum(getattr(x,field) for x in rows)==panel['totals'][total],total)
    check(sum(x.g*x.f for x in rows)==panel['totals']['add_voice_conflict'],'voice conflicts')
    return rows


def load():
    raw = (HERE/'SUMMARY.json').read_bytes()
    check(sha256(raw).hexdigest()==SUMMARY,'summary drift')
    obj = json.loads(raw)['panels']
    return {name:groups(obj[name]) for name in PANELS}


def recheck(path):
    for name,pin in PINS.items():
        content = (path/name).read_bytes()
        check(sha256(content).hexdigest()==pin['sha256'],name+' SHA-256')
    return extract((path/'RESULTS.json').read_bytes())


SUMMARY = 'bde4c8c5725fc978115bc39f143f8aaf5c1781966405fa6c28ea89d609d1e5e1'
if __name__=='__main__':
    print(json.dumps(recheck(Path(sys.argv[1])),indent=1,sort_keys=True))

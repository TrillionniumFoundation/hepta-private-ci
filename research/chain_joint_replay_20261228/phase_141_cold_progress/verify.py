"""No package imports. Offline copy: python3 -IBO verify.py. With source: add --stage96 .."""
import argparse
from pathlib import Path
import hashlib
import json
import runpy

BASE=Path(__file__).resolve().parent
PIN='3d1e229c0c6fd246b7e1c2529f1cdeb7807911808d286cbcfefe45fa5f4745d6'


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def read():
    data=(BASE/'evidence.json').read_bytes()
    require(hashlib.sha256(data).hexdigest()==PIN,'reviewed projection')
    return json.loads(data)


def check(raw=None):
    e=read()
    if raw is not None:
        rebuilt=runpy.run_path(str(BASE/'evidence.py'))['audit'](Path(raw))
        require(e==rebuilt,'source, test and matrix replay')
    number=runpy.run_path(str(BASE/'limits.py'))['proof']()
    require(json.dumps(number,indent=2,sort_keys=True)+'\n'==(BASE/'limits.json').read_text(),'all finite checks')
    files=e['sources']['files']
    require(len(files)==7 and sorted(x['stage'] for x in files.values())==['cache130']*4+['window132']*3,'stages')
    j=e['tests']['journals']
    for k,n in [('A',10),('B',10),('joint',28)]:
        require(n==j[k]['passed']==len(set(j[k]['passed_selectors'])) and
                j[k]['total']==n+j[k]['ignored'] and j[k]['ignored']==int(k=='joint'),'test set '+k)
    require(j['A']['passed_selectors']==j['B']['passed_selectors'],'comparable selectors')
    m=e['matrix']
    schema=m['schema']
    require(schema['manifest'][0]==128*6+2 and schema['payload'][0]==128*7,'N=128 rows')
    require(schema['manifest'][1]+schema['payload'][1]==m['logical']==5529923,'N=128 logical bytes')
    require(len(set(m['programs'].values()))==2 and len(m['logs'])==len(m['processes'])==6,'readback coverage')
    require(schema['plan'][0]==1440802<2*1024**2 and schema['plan'][1]!=e['sources']['protocol_pin'],'different digest roles')
    return dict(status='OK',scope='source and archive replay' if raw is not None else 'pinned projection and arithmetic',
                finite_first_choices=number['quota']['all_first_choices'],matrix_processes=6,
                distinct_passed={k:q['passed'] for k,q in j.items()},new_load=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--stage96',type=Path,help='optional read-only root containing original snapshots')
    print(json.dumps(check(parser.parse_args().stage96),sort_keys=True))

"""Checksums and light internal checks by default, with optional source and dense replay."""
from pathlib import Path
from hashlib import sha256
import argparse,subprocess,sys,json
D=Path(__file__).resolve().parent

def manifest(name):
    seen=set()
    for line in (D/name).read_text().splitlines():
        digest,filename=line.split('  ')
        file=(D/filename).resolve()
        assert file.is_relative_to(D.parent) and filename not in seen
        assert sha256(file.read_bytes()).hexdigest()==digest,filename
        seen.add(filename)
    return len(seen)

def get(file):
    return json.loads((D/file).read_bytes())

def reproduce(script,path,expected):
    raw=subprocess.check_output([sys.executable,'-IB',D/script,path])
    assert raw==(D/expected).read_bytes(),script

def check(work=None,dense=False):
    files=manifest('SHA256SUMS')
    deps=manifest('INPUTS.sha256')
    obs=get('BOUNDS.json')
    r=get('RETENTION.json')
    total=obs['old_bound']
    assert sum(total[z] for z in ('empty_plan','planned_but_unsolvable','address_cost_right'))+\
           total['optimal']['best_right']['right']==4797
    assert obs['exact_pair']['protected_old_right']==1159
    assert obs['panels']['SV']['lost_old']==1
    for source,record in r['reused_panels'].items():
        assert record['baseline_stream']==record['arms']['role']['stream']
        assert record['baseline']==obs['panels'][source]['readouts']['joint']
    assert get('PHYSICAL.json')['flips']==1 and get('COMBINED.json')['joint_dense']['decoded']==r['model']
    assert get('INDEPENDENT.json')['oracle']==total['oracle_right_and_net']
    generated=r['manufactured']
    assert generated['original']['scores']['role']['right']==1
    assert generated['original']['scores']['never']['wrong']==1
    assert [sum(t['scores']['role'][q] for k,t in generated.items() if k!='original')
            for q in ('right','wrong','silent')]==[60,80,20]
    if work:
        if dense:
            reproduce('physical.py',work/'confluence','PHYSICAL.json')
            reproduce('splice.py',work/'confluence','COMBINED.json')
        reproduce('analysis.py',work,'BOUNDS.json')
        reproduce('crosscheck.py',work,'INDEPENDENT.json')
        reproduce('role_check.py',work,'RETENTION.json')
    return dict(files=files,dependencies=deps,panels=bool(work),dense=dense,old=total['n'],
                components=total['distinct_components'],physical_images=2)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('requires assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('work',type=Path,nargs='?')
    parser.add_argument('--dense',action='store_true')
    opts=parser.parse_args()
    if opts.dense and not opts.work:parser.error('need work folder for dense replay')
    print(json.dumps(check(opts.work,opts.dense),sort_keys=True))

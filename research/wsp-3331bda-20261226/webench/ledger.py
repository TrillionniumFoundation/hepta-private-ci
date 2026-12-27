from pathlib import Path
import csv,json,io,sys,statistics
from hashlib import sha256
from collections import Counter,defaultdict
from fractions import Fraction as F
from twins import compile_inputs
PIN='93c7c9ec800ac1bccdef7553af533ec3d713a519'
HERE=Path(__file__).resolve().parent
CSV='f616bac36ab013ef8947988f4980265bf4f0fdbb00a6842146d737170f980e86'
FAMILY='rebuild-overwritten-units-from-twins'
SUFFIX='environment/webench/public.npz'
def sha(x):return sha256(x).hexdigest()
def pack(x):return (json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
def entries(folder):
    src=(folder/'results.csv').read_bytes()
    assert sha(src)==CSV
    r=list(csv.DictReader(io.StringIO(src.decode())))
    assert len(r)==2118 and len({z['folder'] for z in r})==2118
    return r
def counted(q):return q['counted_as'] in ['pass','failure']
def task(q):return q['category'],q['task_group_folder'],q['version']
def tests(root):
    for q in entries(root):
        if q['task_group_folder']!=FAMILY:continue
        parent='terminal_bench/'+q['folder']
        assert parent.startswith('terminal_bench/tasks/repair/'+FAMILY+'/') and '..' not in parent
        yield root/parent,q
def rates(rows):
    p=[q for q in rows if counted(q)]
    assert p
    def collect(key):
        d=defaultdict(list)
        for q in p:d[key(q)].append(q['counted_as']=='pass')
        return dict(n=len(d),rate=float(sum(F(sum(v),len(v)) for v in d.values())/len(d)),
                    majority_failed=sum(2*sum(v)<len(v) for v in d.values()))
    def success(v):return [sum(t['counted_as']=='pass' for t in v),len(v)]
    zero=success([v for v in p if int(v['test_runs_used'])==0])
    yes=success([v for v in p if int(v['test_runs_used'])>0])
    source={s:success([q for q in p if q['network_weights']==s]) for s in sorted({v['network_weights'] for v in p})}
    omitted=[q for q in rows if not counted(q)]
    unknown=sum(q['why_not_counted']=='no solution shown for this case' for q in omitted)
    return dict(counted=success(p),task=collect(task),family=collect(lambda q:task(q)[:2]),
                tested=yes,no_run=zero,weights=source,excluded=len(omitted),no_evidence=unknown,
                with_unknown_rate=success(p)[0]/(len(p)+unknown),
                unfiltered_hidden=[sum(q['hidden_test']=='passed' for q in rows),len(rows)])
def ledger(root):
    all_rows=entries(root)
    s=[r for r in all_rows if r['in_benchmark']=='yes']
    assert all(not counted(r) or r['in_benchmark']=='yes' for r in all_rows)
    groups={k:rates([r for r in s if r['answer_depends_on']==k]) for k in sorted(set(r['answer_depends_on'] for r in s))}
    overall=rates(s)
    assert overall['counted']==[1218,1461] and overall['task']['n']==210 and overall['family']['n']==56
    assert overall['task']['majority_failed']==30 and overall['no_run'][1]-overall['no_run'][0]==163
    return dict(total=len(all_rows),overall=overall,by_information=groups,
              exclusions=Counter(v['why_not_counted'] for v in s if not counted(v)))
def compile_all(root):
    records=[]
    for path,q in tests(root):
        raw=(path/SUFFIX).read_bytes()
        m,_=compile_inputs(raw)
        row=dict(sha=sha(raw),version=int(q['version'][:2]),case=int(q['case'][-2:]),counted=counted(q),**m)
        records.append(row)
    assert len(records)==43
    return records
def seal(root):
    records=compile_all(root)
    files={f:sha((HERE/f).read_bytes()) for f in ['PROTOCOL.md','ledger.py','twins.py']}
    return dict(original=PIN,csv=CSV,programs=files,n=len(records),unique=len({v['inputs'] for v in records}),
       programs_and_answers=sha(pack(records)),ledger=ledger(root),
       solved=sum(v['signature']['unique'] for v in records),
       unscaled=sum('unscaled' in v['answer'] for v in records),graded=False)
if __name__=='__main__':
    assert __debug__
    seal_data=pack(seal(Path(sys.argv[1])))
    file=HERE/'sealed.json'
    if file.exists():assert file.read_bytes()==seal_data
    else:
        with file.open('xb') as f:f.write(seal_data)
    print(sha(seal_data))

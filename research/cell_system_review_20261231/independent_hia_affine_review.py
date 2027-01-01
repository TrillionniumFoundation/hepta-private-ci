from pathlib import Path
import importlib.util, json, hashlib, random
base=Path(__file__).resolve().parents[2]
p=base/'tools/hcsn/cell_morphology_20261231/build_hia_migration_bound.py'
s=importlib.util.spec_from_file_location('reviewed_builder',p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
program=m.core_program(); ops=program['functions'][0]['blocks'][0]['ops']; mask=(1<<64)-1
class Trap(Exception): pass
def run(words):
    v=dict(zip(m.PARAMETERS, words))
    try:
        for ins in ops:
            a=[v[k] for k in ins['args']]; op=ins['op']
            if op=='const': z=ins['attrs']['value']
            elif op=='int.sub.checked':
                if a[0]<a[1]: raise Trap()
                z=a[0]-a[1]
            elif op=='int.mul.wrap': z=a[0]*a[1]&mask
            elif op=='int.add.wrap': z=(a[0]+a[1])&mask
            elif op=='compare.ne': z=a[0]!=a[1]
            elif op=='select': z=a[1] if a[0] else a[2]
            else: raise AssertionError(op)
            v[ins['out'][0]['name']]=z
        return {'status':'returned','values':[v['answer']]}
    except Trap:
        return {'status':'trapped'}
rows=[c['arguments'] for c in m.workload()['cases']]
rng=random.Random(2026123102)
for i in range(4096):
    A=rng.randrange(m.GAIN_MAX+1); x=rng.randrange(m.STATE_MAX+1); q=A*x//m.SCALE; b=rng.randrange(m.STATE_MAX+1)
    for w in ([A,x,q,b],[A,x,q+1,b],[A,x,q+(1<<48),b]): rows.append(w)
    if q: rows.append([A,x,q-1,b])
for A in [0,1,m.GAIN_MAX]:
    for x in [0,1,m.STATE_MAX]:
        for q in [0,1,m.QUOTIENT_MAX-1,m.QUOTIENT_MAX,m.QUOTIENT_MAX+1,(1<<48),(1<<48)+1,mask]:
            for b in [0,1,m.STATE_MAX]: rows.append([A,x,q,b])
for w in rows:
    actual=run(w); expected=m.reference(w)
    if actual!=expected: raise AssertionError((w,actual,expected))
maxrow=[m.GAIN_MAX,m.STATE_MAX,m.GAIN_MAX*m.STATE_MAX//m.SCALE,m.STATE_MAX]
assert run(maxrow)=={'status':'returned','values':[17*m.STATE_MAX]}
report={'schema':'hepta.cell.hia-affine-independent-review.v1','builder_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'operation_count':len(ops),'checked_cases':len(rows),'mismatch_count':0,'maximum_product':m.GAIN_MAX*m.STATE_MAX,'maximum_guarded_quotient_product':m.QUOTIENT_MAX*m.SCALE,'maximum_valid_quotient':m.GAIN_MAX*m.STATE_MAX//m.SCALE,'maximum_answer':17*m.STATE_MAX,'scope':'Python-independent u64 operation interpreter and exact Fraction comparison; not native HIA admission/execution, no speedup/RSI/adoption claim'}
out=base/'research/cell_system_review_20261231/HIA_AFFINE_INDEPENDENT_REVIEW.json';out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))


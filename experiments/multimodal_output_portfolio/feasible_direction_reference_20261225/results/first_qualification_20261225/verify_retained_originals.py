from pathlib import Path
from fractions import Fraction as Q
from collections import Counter
import json,hashlib,zipfile
root=Path('/tmp/hepta_exact_direction_first_execution_29c21622cfa1')
archive=Path('/tmp/Hepta_NDU_Exact_Direction_First_20261225.zip')
def ident(data):return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def decode(x):
    if isinstance(x,dict):
        if set(x)=={'fraction'}:return Q(x['fraction'])
        return {k:decode(v) for k,v in x.items()}
    if isinstance(x,list):return [decode(v) for v in x]
    return x
manifest=json.loads((root/'ORIGINAL_MANIFEST.json').read_text())
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    assert set(z.namelist())==set(manifest['files'])|{'ORIGINAL_MANIFEST.json'}
    for name,row in manifest['files'].items():
        data=z.read(name);assert ident(data)==row and data==(root/name).read_bytes()
    assert z.read('ORIGINAL_MANIFEST.json')==(root/'ORIGINAL_MANIFEST.json').read_bytes()
result=json.loads((root/'output/RESULT.json').read_text())
rows=[decode(json.loads(line)) for line in (root/'output/journal.jsonl').read_text().splitlines()]
counts=Counter(r['phase'] for r in rows)
assert len(rows)==612 and counts['solve_returned']==12 and counts['before_strictify']==12
assert counts['invalid_refused']==7 and counts['before_oracle_face']==228
assert counts['oracle_face_returned']==182 and counts['oracle_empty_affine_face']==46
assert counts['polynomial_trial_returned']==5 and counts['kkt_before_assertion']==23
inputs={r['case']:r['inputs'] for r in rows if r['phase']=='before_solve'}
solutions={r['case']:r['result'] for r in rows if r['phase']=='solve_returned'}
strict={r['case']:r['result'] for r in rows if r['phase']=='strictify_returned_before_assertion'}
oracles={r['case']:r for r in rows if r['phase']=='oracle_returned_before_assertion'}
coordinate_checks=0;case_reviews=[]
for saved in result['cases']:
    name=saved['case'];p=inputs[name];v=solutions[name];d=v['direction'];g=p['gradient'];a=p['constraint_gradient'];w=p['metric'];lam=v['multiplier']
    slack=p['slack']+sum(x*y for x,y in zip(a,d));gain=sum(x*y for x,y in zip(g,d));norm=sum(x*y*y for x,y in zip(w,d))
    assert lam>=0 and slack>=0 and lam*slack==0 and gain>=norm
    assert slack==v['linear_slack'] and gain==v['directional_gain'] and norm==v['metric_norm_squared']
    assert d==[Q(x) for x in saved['direction']]==oracles[name]['direction']
    assert gain-norm/2==Q(saved['objective'])
    for gi,ai,wi,di,lo,hi in zip(g,a,w,d,p['lower'],p['upper']):
        normal=gi+lam*ai-wi*di;assert lo<=di<=hi
        if lo<hi:
            assert normal==0 if lo<di<hi else normal<=0 if di==lo else normal>=0
        coordinate_checks+=1
    q=strict[name]
    if q['direction'] is not None:
        sd=q['direction'];sg=sum(x*y for x,y in zip(g,sd));sa=sum(x*y for x,y in zip(a,sd))
        assert sg==q['gradient_gain'] and sa==q['constraint_gain']
        assert all(lo<=x<=hi for x,lo,hi in zip(sd,p['lower'],p['upper']))
        if q['status']=='strict_mixed_direction':assert sg>=gain/2>0 and sa>0
        for trial in saved.get('fixed_polynomial_backtracking',[]):
            step=Q(trial['step']);x,y=[step*z for z in sd];margin=y-x*x;actual=g[0]*x+g[1]*y
            assert margin==Q(trial['actual_polynomial_margin']) and actual==Q(trial['actual_linear_gain'])
            assert trial['accepted']==(margin>=0 and actual>=Q(1,10000)*step*sg)
    case_reviews.append({'case':name,'primal_dual_kkt':True,'saved_oracle_winner_equal':True,'status':q['status']})
assert coordinate_checks==23
assert result['exact_solver_invocations_for_valid_cases']==24 and result['total_solver_invocations_including_invalid']==31
assert result['exact_multiplier_evaluations']==2*sum(len(v['evaluated_multipliers']) for v in solutions.values())==64
assert result['source_model_calls']==0 and rows[-1]['phase']=='qualification_completed'
receipt=json.loads((root/'EXECUTION_RECEIPT.json').read_text());assert receipt['exit_code']==0 and not receipt['timeout'] and receipt['automatic_retries']==0
report={'schema':'hepta.exact-direction.retained-original-readback.v1','status':'passed','archive':ident(archive.read_bytes()),'verified_payload_members':len(manifest['files']),'journal_rows':len(rows),'phase_counts':dict(counts),'coordinate_kkt_checks':coordinate_checks,'cases':case_reviews,'solve_invocations':31,'multiplier_evaluations':64,'scope':'Only retained originals and exact arithmetic identities; no solver/oracle rerun, model import, training or F64 update.'}
out=Path(__file__).parent/'ROOT_READBACK.json';out.write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'status':'passed','verified_payload_members':len(manifest['files']),'journal_rows':len(rows),'coordinate_kkt_checks':coordinate_checks,'solver_reruns':0,'model_calls':0}))

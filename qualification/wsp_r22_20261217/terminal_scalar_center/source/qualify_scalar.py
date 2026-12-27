"""Constructed scalar geometry plus unchanged full original physical/root qualification."""
from pathlib import Path
from fractions import Fraction as F
import hashlib,json,math,struct,sys,time,traceback
if sys.flags.optimize:raise RuntimeError('scalar qualification rejects Python -O')
import realize_core as core
import scalar_center as center
import qualify as base
import run_realize as runner
HERE=Path(__file__).resolve().parent
def need(ok,message):
    if not ok:raise AssertionError(message)
def main():
    start=time.monotonic();checks=[]
    def record(name,**detail):checks.append({'name':name,'passed':True,**detail})
    def problem(L,U,b=0.0,w=16.0):
        return core.prepare([base.h(float(-F(L)/F(w))),base.h(float(-F(U)/F(w)))],[5,4],[float(w)]+[0.0]*47+[float(b)])
    def run(L,U,b=0.0,w=16.0):return center.propose(core,problem(L,U,b,w))
    r=run(-1,3)
    need(r['candidate'][-1]==1.0 and F(r['maximum_real_minimum_signed_margin_in_radius'])==2,'unconstrained center')
    record('inactive_radius_original_interval_center')
    for L,U,best in [(3,10,4.0),(-10,-3,-4.0)]:
        r=run(L,U)
        need(r['candidate'][-1]==best and F(r['maximum_real_minimum_signed_margin_in_radius'])==1,'active radius projection')
        wrong=(max(F(L),F(-4))+min(F(U),F(4)))/2
        need(min(wrong-F(L),F(U)-wrong)<1,'counterexample to truncating before midpoint')
    record('both_active_radius_faces_and_wrong_truncated_midpoint_counterexample')
    r=run(-core.MARGIN,core.MARGIN,w=1.0)
    need(r['candidate'][-1]==0.0 and r['exact_admission']['accepted'],'equality at required margin')
    record('required_margin_equality_accepted')
    for L,U in [(-core.MARGIN/2,core.MARGIN/2),(0,0),(1,-1),(8,12)]:
        r=run(L,U)
        need(r['candidate'] is None and r['status']=='EXACT_REAL_CENTER_INSUFFICIENT_MARGIN','insufficient best real margin')
    record('narrow_collapsed_crossed_and_radius_excluded_intervals')
    z=[0.0]*49
    for target in [4,5]:
        base.raises(lambda:center.propose(core,core.prepare([base.h()],[target],z)))
    record('both_target_labels_required')
    r=run(1,3,b=2.0)
    need(r['candidate'][-1]==2.0 and F(r['exact_admission']['exact_squared_distance'])==0,'existing center unchanged')
    record('already_centered_source_preserved')
    w=float(1<<54);b=math.nextafter(w,-math.inf)
    pr=core.prepare([base.h(-math.nextafter(1.0,0.0)),base.h(-1.0)],[5,4],[w]+[0.0]*47+[b])
    r=center.propose(core,pr)
    need(F(r['maximum_real_minimum_signed_margin_in_radius'])==1 and r['candidate'] is None
         and r['status']=='SINGLE_F64_CENTER_FAILED_EXACT_ADMISSION'
         and not r['all_physical_F64_infeasibility_claimed'],'single RNE failure retained without retry')
    record('single_RNE_rounding_failure_no_retry_or_false_infeasibility')
    raw=base.real_payload();candidate=[0.0]*48+[1.0]
    image=core.serialize(raw,candidate,bias_only=True)
    mask=core.verify_image(raw,image,bias_only=True)
    need(raw[:4323*8]==image[:4323*8] and image[4323*8:]==struct.pack('<d',1.0),'only one final word changes')
    bad=list(candidate);bad[0]=1.0
    base.raises(lambda:core.serialize(raw,bad,bias_only=True))
    record('single_word_serialization_and_offmask_refusal',protected_words=4323)
    # The existing constructed15066-row/64-root tests exercise the exact reused
    # physical adapter and rollback module; no scientific inputs are opened.
    base.main()
    previous=json.loads((HERE/'QUALIFICATION_ATTEMPT_1.json').read_text())
    expected={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in runner.CODE_BINDINGS}
    need(previous['source_sha256']==expected and previous['status']=='PASS','base qualification pins complete new package')
    report={**previous,'schema':'hepta.wsp.r22.terminal-scalar-center.constructed-qualification.v1',
            'checks':previous['checks']+checks,'cases':previous['cases']+len(checks),
            'original_physical_and_root_groups':previous['cases'],'new_scalar_groups':len(checks),
            'source_sha256':expected,'seconds':time.monotonic()-start,
            'actual_scalar_candidate_generated':False,'base_qualification_sha256':hashlib.sha256((HERE/'QUALIFICATION_ATTEMPT_1.json').read_bytes()).hexdigest()}
    raw=(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with (HERE/'QUALIFICATION.json').open('xb') as f:f.write(raw)
    print(json.dumps({'status':'PASS','groups':report['cases'],'scalar_groups':len(checks),
                      'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'seconds':report['seconds']}),flush=True)
if __name__=='__main__':main()

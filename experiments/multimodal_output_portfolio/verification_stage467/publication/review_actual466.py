"""Close saved actual execution evidence, without experiment replay."""
from pathlib import Path
import hashlib
import json
import math

B = Path(__file__).resolve().parent
def load(p): return json.loads(Path(p).read_bytes())
def tool(p):
    r=load(p); assert r.get('isError') is not True
    return r.get('structuredContent') or json.loads(r['content'][0]['text'])
def pin(p):
    b=Path(p).read_bytes();return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def save(p,v):
    with Path(p).open('x') as f:f.write(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def normal(root,job,size,status='STATUS_1.tool.json'):
    start,s,logs=(tool(root/n) for n in ('START.tool.json',status,'READ.tool.json'))
    req=load(root/'NORMAL_REQUEST.actual.json')
    assert start['job']['id']==s['job_id']==logs['job_id']==job
    assert all(req[k]==start['job'][k] for k in ('args','cwd','executable','host','idempotency_key'))
    assert s['state']=='succeeded' and s['exit_code']==0 and s['output_complete'] and s['output_durable']
    assert not s['timed_out'] and not s['cancelled']
    for name,count in (('stdout',size),('stderr',0)):
        r=logs[name];assert r['offset']==0 and r['next_offset']==r['size']==count and r['eof']
        assert len(bytes.fromhex(r['bytes_hex']))==count and s['log_bytes'][name]=={'seen':count,'stored':count}
        assert s['log_synced'][name] and not s['log_truncated'][name]
    return {'job_id':job,'request_digest':start['job']['request_digest'],'complete_logs':[size,0],'passed':True},bytes.fromhex(logs['stdout']['bytes_hex'])
def main():
    p,n,r=(B/x for x in ('root_mm4_pure8_actual_v1','root_ndu_multinoise_numeric_actual_v2','root_actual_readback466_v1'))
    pn,po=normal(p,'1a2b6c7483f-d253-3c515',169)
    nn,no=normal(n,'1a2b6c75b61-d253-3c517',824)
    rn,ro=normal(r,'1a2b6ccbf7a-d253-3c5dd',189,'STATUS.tool.json')
    pr,nr,rr=load(p/'QUALIFICATION_RESULT.original.json'),load(n/'RESULT.json'),load(r/'RESULT.json')
    outer,receipt=load(p/'OUTER_RESULT.json'),load(p/'first_pure8_v1.RECEIPT.json')
    assert all(x['passed'] for x in (pr,nr,rr,outer,receipt,json.loads(po)))
    assert json.loads(ro)['result']==pin(r/'RESULT.json') and rr['normal_job_id']==rn['job_id']
    assert rr['source']==pin(B/'validate_actual_pure_numeric466.py')
    assert rr['candidate_imports']==rr['new_fixtures']==rr['new_model_solver_target_encoder_native_calls']==0
    assert rr['pure_outer_archive']['archive']==receipt['archive']['archive_record']
    assert rr['pure_inner_archive']['archive']==outer['qualification_archive']['archive_record']
    assert (rr['pure_cases'],rr['pure_checks'],rr['pure_original_returns'])==(8,40,99)
    info=tool(p/'FILE_INFO_3.tool.json');assert {'bytes':info['size'],'sha256':info['sha256']}==receipt['archive']['archive_record']
    events=[json.loads(line) for line in no.splitlines()]
    assert len(events)==9 and events[-1]['complete'] and events[-1]['passed'] and events[-1]['rows']==8
    assert len(nr['global'])==len(rr['numeric_matrices'])==8 and len(nr['checks'])==6 and all(c['passed'] for c in nr['checks'])
    for a,b,e in zip(nr['global'],rr['numeric_matrices'],events):
        assert (a['kind'],a['n'])==(b['kind'],b['n'])==tuple(e['completed'])
        assert a['linf_error']==b['linf_recomputed']==e['linf'] and a['rms_error']==b['rms_recomputed']
        assert {k:a['saved_arrays'][k] for k in ('bytes','sha256')}==b['arrays'] and b['reference_difference']==0.0
    assert rr['numeric_saved_F64_words']==349120
    assert load(n/'PLAN.json')['source_file']==pin(B/'runtime_hia_multinoise_numeric_review_v1/candidate/numerical_study.py')
    summary=[]
    for k in ('component','radial'):
        rows=[a for a in nr['global'] if a['kind']==k];factor=rows[0]['linf_error']/rows[-1]['linf_error']
        summary.append({'kind':k,'coarse_Linf':rows[0]['linf_error'],'finest_Linf':rows[-1]['linf_error'],'global_reduction':factor,
                        'endpoint_log_rate':math.log(factor)/math.log(8),'last_local_ratio':nr['local'][k][-1]['coarse_fine_ratio']})
    save(p/'ROOT_ACTUAL_REVIEW.json',{'schema':'ndu.modal4.pure8-root-actual-review.v1','passed':True,'normal':pn,
        'source_commit':outer['commit'],'source_manifest_sha256':pr['source_manifest_sha256'],'result':pin(p/'QUALIFICATION_RESULT.original.json'),
        'independent_reader':rn,'independent_result':pin(r/'RESULT.json'),'cases':8,'checks':40,'registry_classes':27,'large_graph_nodes':250003,
        'original_returns':99,'archive_members':[174,137],'new_scientific_calls':0,'Q06_scope':rr['Q06_scope'],
        'scope':'Synthetic storage qualification; does not validate real owners or execute A/R/B.'})
    save(n/'ROOT_ACTUAL_REVIEW.json',{'schema':'ndu.multinoise.numeric-root-actual-review.v2','passed':True,'normal':nn,
        'result':pin(n/'RESULT.json'),'independent_reader':rn,'independent_result':pin(r/'RESULT.json'),'grid_runs':8,'predeclared_checks':6,
        'fully_read_saved_F64_words':349120,'summary':summary,'outside_CFL':nr['outside_CFL'],'work_wall_seconds':nr['wall_seconds'],
        'peak_rss_KiB':nr['peak_rss_KiB'],'new_model_target_encoder_native_calls':0,'experiment_runs':1,'automatic_retries':0,
        'limits':['Separate manufactured problems with known optimal action; no learned policy or model quality superiority.',
                  'Joint space/time refinement; finite ratios do not prove asymptotic rate.',
                  'F64 residual is not a directed real bound; internal residuals remain original producer summaries.',
                  'Python/NumPy numerical study, not a native multidimensional HIA implementation.']})
    save(r/'ROOT_CLOSED_REVIEW.json',{'passed':True,'normal':rn,'result':pin(r/'RESULT.json'),'pure_archive_members':311,
        'numeric_saved_F64_words':349120,'new_science_runs':0})
    print(json.dumps({'pure8_passed':True,'numeric_passed':True,'summary':summary},ensure_ascii=False))
if __name__=='__main__': main()

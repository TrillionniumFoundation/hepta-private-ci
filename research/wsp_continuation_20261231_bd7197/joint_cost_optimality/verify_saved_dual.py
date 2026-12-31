from pathlib import Path
from fractions import Fraction as F
import argparse,ast,gzip,hashlib,io,json,math,os,resource,struct,time,zipfile
def sha(b): return hashlib.sha256(b).hexdigest()
def matrix(raw,key):
    with zipfile.ZipFile(io.BytesIO(raw)) as z: b=z.read(key+'.npy')
    assert b[:6]==b'\x93NUMPY'
    o=10 if b[6:8]==b'\x01\x00' else 12
    n=struct.unpack('<H' if o==10 else '<I',b[8:o])[0]
    h=ast.literal_eval(b[o:o+n].decode('latin1')); assert not h['fortran_order'] and len(h['shape'])==2
    nr,nc=h['shape']; v=struct.unpack('<'+str(nr*nc)+{'<f4':'f','<f8':'d'}[h['descr']],b[o+n:])
    assert all(math.isfinite(t) for t in v)
    return [list(v[i*nc:(i+1)*nc]) for i in range(nr)]
def out(v,d):
    x=float(v)
    if (d<0 and F(x)>v) or (d>0 and F(x)<v): x=math.nextafter(x,-math.inf if d<0 else math.inf)
    return x
def main():
    ap=argparse.ArgumentParser()
    for n in ['joint-root','full-evidence-zip','output','source-freeze-sha256']: ap.add_argument('--'+n,required=True)
    a=ap.parse_args(); start=time.monotonic(); here=Path(__file__).resolve().parent
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456)); resource.setrlimit(resource.RLIMIT_CPU,(45,45))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    frozen=(here/'SOURCE_FREEZE.json').read_bytes(); assert sha(frozen)==a.source_freeze_sha256
    for n,digest in json.loads(frozen)['source_sha256'].items(): assert sha((here/n).read_bytes())==digest
    r=Path(a.joint_root); dest=Path(a.output); assert not dest.exists()
    bundle=Path(a.full_evidence_zip).read_bytes(); assert sha(bundle)=='904d930f494f11ee570491cf90a4630dc9ee7fc85c67a90efc52fa669e5920c3'
    outer=zipfile.ZipFile(io.BytesIO(bundle)); archives={}
    for n,digest in json.loads((r/'CONTRACT_INPUTS.json').read_bytes())['original_archive_sha256'].items():
        b=outer.read('inputs/'+n); assert sha(b)==digest; archives[n]=zipfile.ZipFile(io.BytesIO(b))
    def get(n,p,digest=None):
        b=archives[n].read(p)
        if digest: assert sha(b)==digest
        return b
    rows=[json.loads(x) for x in gzip.decompress(get('TASK_EDIT_RESULTS.zip','results/TRAIN_EPISODES.jsonl.gz','4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea')).splitlines()]
    old=json.loads(get('REACHABILITY_V1.zip','results/RESULTS.json','9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4'))
    fit=json.loads(get('POSTERIOR_REACHABILITY_V1.zip','results/science/RESULTS.json','2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718'))
    q=matrix(get('POSTERIOR_REACHABILITY_V1.zip','results/science/POSTERIOR.npz','de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e'),'joint')
    base=get('TASK_EDIT_RESULTS.zip','results/FIELDS.npz')
    hb=(r/'science/RESULT.json').read_bytes(); assert sha(hb)=='8b8f70257b239a9d1622873a4f6ad23b81eb4961ee08f07e936cd6fb2c7b504d'
    ob=(r/'recovery_v1/actual_once/CONTINUATION_RESULT.json').read_bytes(); assert sha(ob)=='aea97c41cb8f4b85c9e19b280f388a50490b6d80c5684e795d9230ade20a5cbe'
    eb=(r/'recovery_v1/actual_once/ewma_solver/RAW_RESULT.json').read_bytes(); assert sha(eb)=='c9ae42d0b24c100f2f96e0225f8d73e1feb1fe68dadd002d2680f58abc6709b8'
    owner=json.loads(ob)
    report={'schema':'hepta.joint-readout.exact-cost-lower-bound.bd7197.v1','source_freeze_sha256':a.source_freeze_sha256,
      'original_full_evidence_sha256':sha(bundle),'original_failed_result_sha256':sha(hb),'continuation_result_sha256':sha(ob),
      'new_lp_calls':0,'new_model_calls':0,'new_candidate_fields':0,'new_samples':0,'new_backward_passes':0,'production_adoptions':0,
      'existing_own_scientific_lp_total':6,'concurrent_upstream_unknown_lp_count':None,'original_mu_not_buffered_optimality':True,
      'exact_optimum_attainment_claimed':False,'ndu_global_optimality_claimed':False,'new_data_quality_claimed':False,'cases':{}}
    for name in ['hcsn','ewma']:
        raw=json.loads(hb)['probes']['hcsn']['raw_solver_result'] if name=='hcsn' else json.loads(eb)['raw_solver_result']
        assert raw['status']==0 and raw['success'] is True
        plan=old['probes'][name]; ids,signs,mu=(plan[k] for k in ['constraint_row_indices','constraint_signs','required_margins'])
        assert len(ids)==len(set(ids))==len(signs)==len(mu)==354
        assert plan['constraint_row_ids']==[rows[i]['row_id'] for i in ids]
        prior=matrix(base,name+'_prior'); assert all(prior[0][j]==-prior[1][j] for j in range(24))
        rms=plan['rms']+fit['probes'][name]['rms'][24:]; assert len(rms)==48
        co=[F(v) for v in rms[:24]]; cq=[F(rms[24+2*j])+F(rms[25+2*j]) for j in range(12)]
        c=co+co+cq; assert len(c)==60 and min(c)>0
        w=[F(prior[1][j])-F(prior[0][j]) for j in range(24)]; A=[]; b=[]
        for i,s,m in zip(ids,signs,mu):
            assert s in (-1,1)
            h=[F(v) for v in rows[i]['features'][name]]; assert len(h)==24
            ho=[int(s)*v for v in h]; mq=[int(s)*(F(q[i][2*j])-F(q[i][2*j+1])) for j in range(12)]
            A.append(ho+[-v for v in ho]+[-v for v in mq]); b.append(int(s)*sum(v*t for v,t in zip(h,w))-F(m))
        marginals=raw['ineqlin']['marginals']; assert len(marginals)==354 and all(math.isfinite(v) for v in marginals)
        clipped=[min(F(v),F(0)) for v in marginals]
        aty=[sum(A[i][j]*clipped[i] for i in range(354)) for j in range(60)]
        alpha=min([F(1)]+[c[j]/aty[j] for j in range(60) if aty[j]>c[j]]); assert 0<alpha<=1
        y=[alpha*v for v in clipped]; ds=[c[j]-alpha*aty[j] for j in range(60)]
        assert max(y)<=0 and min(ds)>=0
        lower=max(F(0),sum(v*t for v,t in zip(b,y)))
        path=r/'recovery_v1/actual_once'/(name+'_consumer')
        qb=(path/'QUALIFICATION.json').read_bytes(); assert sha(qb)==owner['candidates'][name]['qualification_sha256']
        qual=json.loads(qb); assert qual['original_guard_check']['accepted'] is True
        fields=(path/'FIELDS.npz').read_bytes(); assert sha(fields)==owner['candidates'][name]['fields_archive_sha256']
        stored=matrix(fields,name+'_joint_candidate'); payload=struct.pack('<96f',*(v for row in stored for v in row))
        assert sha(payload)==owner['candidates'][name]['candidate_array_sha256'] and payload==(path/'CANDIDATE.f32').read_bytes()
        assert all(stored[0][j]==-stored[1][j] for j in range(48))
        delta=[2*(F(stored[0][j])-F(prior[0][j])) for j in range(24)]
        qa=[F(stored[1][24+2*j])-F(stored[0][24+2*j]) for j in range(12)]; assert min(qa)>=0
        assert all(F(stored[1][25+2*j])-F(stored[0][25+2*j])==-qa[j] for j in range(12))
        x=[max(v,F(0)) for v in delta]+[max(-v,F(0)) for v in delta]+qa
        ps=[bound-sum(v*t for v,t in zip(row,x)) for row,bound in zip(A,b)]; assert min(ps)>=0
        cost=sum(v*t for v,t in zip(c,x))
        actual=sum(F(rms[j])*sum(abs(F(stored[k][j])-(F(prior[k][j]) if j<24 else 0)) for k in [0,1]) for j in range(48))
        assert cost==actual==F(qual['stored_check']['actual_two_output_absolute_cost_exact']) and lower<=cost<=4
        gap=cost-lower
        report['cases'][name]={'candidate_field_sha256':sha(payload),'constraint_rows':354,
          'positive_original_marginals_clipped':sum(v>0 for v in marginals),'nonzero_saved_marginals':sum(v!=0 for v in marginals),
          'initial_exact_dual_violations':sum(v>lim for v,lim in zip(aty,c)),
          'dual_scale_exact':str(alpha),'dual_scale_lower':out(alpha,-1),'dual_y_exact':[str(v) for v in y],
          'minimum_exact_dual_slack':str(min(ds)),'minimum_exact_stored_primal_slack':str(min(ps)),
          'original_mu_lower_bound_exact':str(lower),'original_mu_lower_bound_lower':out(lower,-1),
          'stored_candidate_cost_exact':str(cost),'stored_candidate_cost_upper':out(cost,1),
          'absolute_cost_gap_exact':str(gap),'absolute_cost_gap_upper':out(gap,1),
          'relative_gap_to_lower_upper':out(gap/lower,1) if lower>0 else None,
          'all_60_exact_dual_constraints_pass':True,'all_354_exact_original_mu_primal_constraints_pass':True,
          'stored_f32_candidate_is_original_guard_admitted':True}
    report['elapsed_seconds']=time.monotonic()-start; report['status']='EXACT_WEAK_DUAL_AND_STORED_PRIMAL_VERIFIED'
    with dest.open('x',encoding='utf-8') as stream: json.dump(report,stream,ensure_ascii=False,indent=2); stream.write('\n')
    keys=['original_mu_lower_bound_lower','stored_candidate_cost_upper','absolute_cost_gap_upper','relative_gap_to_lower_upper','dual_scale_lower','initial_exact_dual_violations']
    print(json.dumps({'status':report['status'],'cases':{n:{k:v for k,v in z.items() if k in keys} for n,z in report['cases'].items()},'elapsed_seconds':report['elapsed_seconds']}))
if __name__=='__main__': main()

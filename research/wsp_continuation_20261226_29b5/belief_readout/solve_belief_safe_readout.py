"""TRAIN-only 49-coordinate Belief repair with protected stopping decisions.

Numerical LP proposals require separate complete-Actor and PMF validation.
"""
import argparse,gzip,hashlib,importlib.util,json,math,time
from fractions import Fraction as F
from pathlib import Path
import numpy as np
from scipy.optimize import linprog

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def save(path,obj):path.write_text(json.dumps(obj,indent=2,sort_keys=True,allow_nan=False)+'\n')
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','rows','original','bank_loader','outdir'):p.add_argument('--'+k.replace('_','-'),type=Path,required=True)
    a=p.parse_args();a.outdir.mkdir(parents=True,exist_ok=False);cpu=time.process_time();wall=time.perf_counter()
    rr=a.rows.read_bytes();pr=a.original.read_bytes()
    assert pin(rr)['sha256']=='c616a4779b2334b133529c3acd64d3d71f86a75a85e72e10c04fea3d7aeabadd'
    assert pin(pr)['sha256']=='da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'
    rows=json.loads(gzip.decompress(rr));parent=json.loads(gzip.decompress(pr))
    spec=importlib.util.spec_from_file_location('belief_bank_loader',a.bank_loader);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    bank,_,ap=m.load(a.archive);records={r['feature_ref']:r for r in rows};assert len(records)==len(bank)==1386
    keys=sorted(bank);H=np.array([[float(v) for v in bank[k]['h']] for k in keys])
    old=np.r_[parent['network']['w2'][3],parent['network']['b2'][3]];assert H.shape==(1386,49) and old.shape==(49,)
    base=H@old;margin=2.**-24;A=[];b=[];meta=[];desired={}
    for i,key in enumerate(keys):
        r=records[key];s=bank[key];assert r['parent_action']==s['original']
        q=max([0.]+[float(s['scores'][j]) for j in (1,2,3) if j in s['legal']])
        if r['parent_action'] in (1,2,3):
            desired[key]=r['parent_action']
            if q>=1:continue
            assert 0<q<1
            limit=math.log1p(q)-math.log1p(-q)-margin;assert limit>0
            for sign in (-1,1):
                A.append(sign*H[i]);b.append(limit-sign*base[i]);meta.append({'key':key,'kind':'preserve_continuation','sign':sign,'bound':limit})
        else:
            assert r['parent_action'] in (4,5) and q<1
            target=5 if F(r['saved_law_p'])>F(1,2) else 4;desired[key]=target;sign=1 if target==5 else -1
            limit=math.log1p(q)-math.log1p(-q)+margin
            A.append(-sign*H[i]);b.append(sign*base[i]-limit);meta.append({'key':key,'kind':'correct_terminal','sign':sign,'bound':limit})
    A=np.asarray(A);b=np.asarray(b)
    protocol={'schema':'hepta.wsp.belief49-safe-readout-protocol.v1','source':pin(Path(__file__).read_bytes()),'parent':pin(pr),'rows':pin(rr),'archive':ap,
              'editable_coordinates':49,'frozen':'encoder, three continuation heads, physical law and terminal decoder',
              'objective':'minimum L1 change, all 500 Bayes terminal sides and 886 original continuation actions',
              'admission_stored_L2_budget':1.0,'logit_margin':margin,'constraint_count':len(b),'gradient_steps':0,'heldout_reads':0,
              'required_next_step':'complete pinned Actor and exact PMF validation; LP status is insufficient'}
    save(a.outdir/'PROTOCOL.public.json',protocol)
    full=np.vstack([np.c_[A,np.zeros_like(A)],np.c_[np.eye(49),-np.eye(49)],np.c_[-np.eye(49),-np.eye(49)]])
    start=time.process_time();sol=linprog(np.r_[np.zeros(49),np.ones(49)],A_ub=full,b_ub=np.r_[b,np.zeros(98)],bounds=[(None,None)]*49+[(0,None)]*49,method='highs');solve_cpu=time.process_time()-start
    result={'schema':'hepta.wsp.belief49-safe-readout-result.v1','protocol_sha256':pin((a.outdir/'PROTOCOL.public.json').read_bytes())['sha256'],
            'LP_calls':1,'gradient_steps':0,'status':int(sol.status),'message':sol.message,'solver_CPU_seconds':solve_cpu,
            'complete_Actor_validated':False,'production_eligible':False,'candidate_written':False}
    if sol.success:
        child=json.loads(gzip.decompress(pr));new=old+sol.x[:49]
        child['network']['w2'][3]=new[:48].tolist();child['network']['b2'][3]=float(new[48]);delta=new-old
        failed=[];changed=[];minimum=float('inf')
        for i,key in enumerate(keys):
            s=bank[key];z=float(np.dot(new[:48],H[i,:48])+new[48]);prob=float(1/(1+np.exp(-np.clip(z,-700,700))))
            q=[float(v) for v in s['scores']];q[4:6]=[1-2*prob,2*prob-1];target=desired[key]
            actual=min(s['legal'],key=lambda j:(-q[j],j))
            if actual!=target:failed.append(key)
            if actual!=s['original']:changed.append({'key':key,'parent':s['original'],'target':target,'cached_action':actual})
            minimum=min(minimum,min(q[target]-q[j] for j in s['legal'] if j!=target))
        raw=(json.dumps(child,sort_keys=True,separators=(',',':'))+'\n').encode();packed=gzip.compress(raw,mtime=0)
        (a.outdir/'CANDIDATE.private.json.gz').write_bytes(packed)
        save(a.outdir/'PROPOSAL.private.json',{'constraints':meta,'desired_actions':desired,'changed_states':changed,'old_f64_hex':old.astype('<f8').tobytes().hex(),'new_f64_hex':new.astype('<f8').tobytes().hex(),'cached_action_failures':failed})
        l2=float(np.linalg.norm(delta))
        result.update(candidate_written=True,candidate_checkpoint=pin(packed),candidate_canonical_json_sha256=hashlib.sha256(raw).hexdigest(),eligible_coordinates=49,
                      changed_f64_words=sum(x.tobytes()!=y.tobytes() for x,y in zip(old,new)),stored_L2=l2,stored_L1=float(np.abs(delta).sum()),
                      within_stored_L2_budget=l2<=1,cached_changed_states=len(changed),cached_action_failures=len(failed),minimum_cached_winning_margin=minimum,
                      maximum_numeric_constraint_residual=float(np.max(A@delta-b)),provisionally_admitted_for_full_forward=l2<=1 and not failed)
    result.update(internal_CPU_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-wall)
    save(a.outdir/'RESULT.public.json',result);print(json.dumps(result),flush=True)
if __name__=='__main__':main()

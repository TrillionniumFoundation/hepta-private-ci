"""Independent exact support-certificate audit; no producer imports or optimization."""
from pathlib import Path
from fractions import Fraction as R
import hashlib,json,time

HERE=Path(__file__).resolve().parent
SOURCE=Path('/tmp/neuron_audit_joint_certificate_20261205_v1/EXACT_WITNESS.json')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def words(text,count):
    raw=bytes.fromhex(text);assert len(raw)==count*8
    out=[]
    for k in range(count):
        bits=int.from_bytes(raw[k*8:k*8+8],'little')
        sign=-1 if bits>>63 else 1;e=(bits>>52)&2047;m=bits&((1<<52)-1)
        assert e!=2047
        if e:
            m|=1<<52;exponent=e-1023-52
        else:exponent=-1074
        out.append(sign*R(m)*(R(2)**exponent))
    return out
def main():
    start=time.monotonic();cpu=time.process_time();checks=0
    def ck(condition):
        nonlocal checks
        checks+=1;assert condition,checks
    planraw=(HERE/'PLAN.json').read_bytes();plan=json.loads(planraw)
    raw=SOURCE.read_bytes();ck(sha(raw)==plan['witness_sha256'])
    ck(sha(Path(__file__).read_bytes())==plan['source_sha256'])
    w=json.loads(raw);delta=R(1,2**20);eps=R(1,2**35)
    ck(R(w['delta'])==delta and R(w['epsilon'])==eps)
    lo=[R(x)for x in w['lower']];hi=[R(x)for x in w['upper']]
    ck(lo==[-R(16)]*147+[R(0)]*147 and hi==[R(16)]*294)
    theta=[words(h,49)for h in w['original_Q_rows_f64_le_hex']]
    ck(len(theta)==3 and w['candidate_created']is False and w['new_model_calls']==0)
    total=[R(0)]*294;rhs_total=R(0);weight_sum=R(0);seen=set();kinds={}
    for row in w['rows']:
        ck(row['index']not in seen);seen.add(row['index'])
        y=R(row['y']);ck(y>0);weight_sum+=y
        ctx=row['context'];desc=ctx['description'];kind=desc['kind']
        kinds[kind]=kinds.get(kind,0)+1
        winner=desc['winner'];opponent=desc['opponent']
        hidden=words(ctx['hidden_f64_le_hex'],48)+[R(1)]
        scores=words(ctx['scores_f64_le_hex'],6)
        legal=ctx['legal'];ck(len(legal)==6 and all(type(v)is bool for v in legal))
        ck(legal[winner]and legal[opponent]and winner!=opponent)
        baseline=max((a for a in range(6)if legal[a]),key=lambda a:(scores[a],-a))
        ck(baseline==ctx['baseline_action'])
        mask=ctx['safe_record'];ck(mask['baseline']==baseline and mask['legal']==legal)
        ck(mask['global_state_index']==desc['state']and mask['native_state_index']==ctx['native_state_index'])
        joint=[a for a in range(6)if legal[a]and(a==baseline or
             R(mask['advantages'][str(a)][0])>=0 and R(mask['ndu_actions'][str(a)]['minimum_lower'])>=0)]
        ck(joint==mask['safe_actions']==ctx['joint_safe_actions'])
        if kind=='preservation':
            ck(winner==baseline and opponent not in joint)
        else:
            ck(kind=='improvement'and desc['state']==w['target']['state']and
               ctx['ordinal']==w['target']['ordinal']and winner==w['target']['action'])
        a=[R(0)]*294
        score=lambda action:sum((h*t for h,t in zip(hidden,theta[action-1])),R(0)) if action in (1,2,3) else scores[action]
        nq=0
        for action,sign in ((opponent,1),(winner,-1)):
            if action in (1,2,3):
                nq+=1
                for j,h in enumerate(hidden):a[(action-1)*49+j]+=sign*h
        b=score(winner)-score(opponent)-delta-nq*eps
        provided={int(k):R(v)for k,v in row['coefficients'].items()}
        ck(provided=={j:v for j,v in enumerate(a)if v})
        ck(b==R(row['rhs']))
        for j in provided:total[j]+=y*a[j]
        rhs_total+=y*b
    ck(len(seen)==99 and kinds=={'preservation':98,'improvement':1})
    ck(weight_sum==R(w['sum_y']))
    ck(total==[R(x)for x in w['s']]and rhs_total==R(w['weighted_rhs']))
    # Independent shifted-box form, rather than per-coordinate endpoint selection.
    minimum=sum((l*s for l,s in zip(lo,total)),R(0))+sum(((u-l)*min(s,R(0))for l,u,s in zip(lo,hi,total)),R(0))
    contradiction=minimum-rhs_total
    ck(minimum==R(w['minimum_on_box'])and contradiction==R(w['contradiction'])and contradiction>0)
    ck(SOURCE.read_bytes()==raw and sha(Path(__file__).read_bytes())==plan['source_sha256'])
    result={'schema':'hepta.independent-joint-target-support-certificate.v1','status':'PASS','checks':checks,
      'witness_sha256':sha(raw),'source_sha256':sha(Path(__file__).read_bytes()),'plan_sha256':sha(planraw),
      'support_rows':99,'preservation_rows':98,'target_rows':1,'auxiliary_rows':0,
      'target':w['target'],'original_delta':str(delta),'epsilon':str(eps),
      'minimum_box_exact':str(minimum),'weighted_rhs_exact':str(rhs_total),
      'contradiction_exact':str(contradiction),'contradiction_display':float(contradiction),
      'new_model_calls':0,'optimizer_calls':0,'producer_modules_imported':False,
      'native_graph_and_probability_dp_recomputed':False,
      'scope':'fixed target and sufficient original-margin safe halfspaces on bounded Q displacement; prior graph and safe-mask authenticity remain pinned prerequisites',
      'inputs_unchanged':True,'wall_seconds':time.monotonic()-start,'cpu_seconds':time.process_time()-cpu}
    b=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    with (HERE/'RESULT.json').open('xb')as f:f.write(b)
    print(json.dumps({'status':'PASS','checks':checks,'result_sha256':sha(b),'contradiction':float(contradiction),'wall_seconds':result['wall_seconds']}))
if __name__=='__main__':main()

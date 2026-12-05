"""Independent bit-decoded Fraction readback of a fixed retained-dual support certificate."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import struct
import sys
import time
import traceback


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dyadic(raw):
    assert len(raw)==8
    bits=int.from_bytes(raw,'little')
    exponent=(bits>>52)&2047
    fraction=bits&((1<<52)-1)
    assert exponent!=2047
    numerator=fraction if exponent==0 else (1<<52)+fraction
    power=-1074 if exponent==0 else exponent-1023-52
    if bits>>63:numerator=-numerator
    return F(numerator<<power) if power>=0 else F(numerator,1<<(-power))


def vector(hexadecimal,n):
    raw=bytes.fromhex(hexadecimal);assert len(raw)==8*n
    return [dyadic(raw[i:i+8]) for i in range(0,len(raw),8)]


def main():
    os.umask(0o077)
    here=Path(__file__).resolve().parent
    source=Path(__file__).read_bytes();plan_raw=(here/'PLAN.json').read_bytes()
    assert len(sys.argv)==2 and sha(plan_raw)==sys.argv[1]
    plan=json.loads(plan_raw);assert sha(source)==plan['source_sha256']
    resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(30,40))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('audit wall')))
    signal.alarm(60)
    start=time.perf_counter();cpu=time.process_time();checks=0;originals={}
    output={'status':'RUNNING','new_optimizer_calls':0,'new_model_calls':0,'new_draws':0,
            'producer_imports':0,'full_zero_dual_primal_rows_replayed':False,
            'primal_feasibility_scope':'Supported rows are checked independently. Full 34878-row candidate feasibility remains the separately qualified primary input contract. Both actual original/candidate files and all protected words are independently reloaded.'}
    def ck(value,name):
        nonlocal checks
        checks+=1
        assert value,(checks,name)
    try:
        for item in plan['inputs']:
            p=Path(item['path']);raw=p.read_bytes()
            ck(len(raw)==item['bytes'] and sha(raw)==item['sha256'],'input_identity')
            originals[item['role']]=(p,raw)
        cert=json.loads(originals['certificate'][1]);report=json.loads(originals['producer_result'][1])
        marginal_raw=originals['marginals'][1]
        ck(report['status']=='EXACT_RETAINED_DUAL_BOUND' and report['certificate_qualified'] is True,'producer_scope')
        ck(report['all_sources_and_inputs_unchanged'] is True,'primary_final_identity')
        ck(cert['plan_sha256']==sha(originals['producer_plan'][1])==report['plan_sha256'],'producer_plan_binding')
        ck(cert['candidate']['sha256']=='b30172388ef98765eb05e4859b71cb851086a91ded18acaacc225280c1f8f921','fixed_candidate')
        ck(cert['original']['sha256']=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937','true_trained_original')
        ck(cert['target']['index']==2 and cert['target']['target']['state']==19506
           and cert['target']['target']['ordinal']==43 and cert['target']['target']['action']==5,'fixed_target')
        ck(cert['preservation_count']==34876 and cert['action_count']==34878 and cert['auxiliary_count']==295
           and cert['complete_inequality_count']==35173 and cert['complete_constant_count']==38214,'system_dimensions')
        ck(cert['removed_original_target_rows']==[]
           and cert['inserted_selected_target_rows']==[34876,34877]
           and cert['selected_auxiliary_rows_begin']==34878 and cert['separate_auxiliary_rows_begin']==0,'row_translation')
        delta=F(1,2**20);eps=F(1,2**35)
        ck(F(cert['original_delta'])==delta and F(cert['roundoff_per_q'])==eps,'final_original_margin')
        old=vector(cert['old_q_f64le'],147);new=vector(cert['candidate_q_f64le'],147)
        original_model=json.loads(originals['original_model'][1]);candidate_model=json.loads(originals['candidate_model'][1])
        ck(sha(originals['original_model'][1])==cert['original']['sha256'] and sha(originals['candidate_model'][1])==cert['candidate']['sha256'],'actual_model_identity')
        ck({k:v for k,v in original_model.items() if k!='network'}=={k:v for k,v in candidate_model.items() if k!='network'},'nonnetwork_identity')
        def q_words(model):
            n=model['network']
            return b''.join(struct.pack('<d',float(v)) for a in range(3) for v in n['w2'][a]+[n['b2'][a]])
        ck(q_words(original_model).hex()==cert['old_q_f64le'] and q_words(candidate_model).hex()==cert['candidate_q_f64le'],'actual147_word_binding')
        def all_words(model):
            n=model['network'];return [struct.pack('<d',float(v)) for v in sum(n['w1'],[])+n['b1']+sum(n['w2'],[])+n['b2']]
        ow,nw=all_words(original_model),all_words(candidate_model)
        allow=set(range(4128,4272))|{4320,4321,4322}
        ck(len(ow)==len(nw)==4324 and all(ow[i]==nw[i] for i in range(4324) if i not in allow),'all4177_protected_words')
        ck(sum(a!=b for a,b in zip(ow,nw))==61,'actual61_changed_words')
        increments=[b-a for a,b in zip(old,new)]
        upper=sum(map(abs,increments),F())
        ck(upper==F(4740044764078019705,4611686018427387904),'serialized_upper')
        ck(upper<=128 and max(map(abs,increments))<=16 and sum(v!=0 for v in increments)==61,'actual_candidate_domain')
        ck(all(abs(v)<=1_000_000 for v in old+new),'absolute_native_domain')
        ck(len(marginal_raw)==8*35173 and sha(marginal_raw)==cert['retained_marginal_words']['sha256'],'full_marginal_stream')
        marginals=[dyadic(marginal_raw[i:i+8]) for i in range(0,len(marginal_raw),8)]
        y=[min(v,F()) for v in marginals]
        ck(sum(v>0 for v in marginals)==cert['positive_marginals_clamped']==0,'fixed_clipping_rule')
        rows=cert['support_rows'];indices=[r['index'] for r in rows]
        ck(len(indices)==len(set(indices))==224 and set(indices)=={i for i,v in enumerate(y) if v!=0},'complete_nonzero_support')
        contexts={}
        for sid,context in cert['contexts'].items():
            h=vector(context['hidden_f64le'],48);scores=vector(context['native_scores_f64le'],6)
            ck(all(abs(v)<=1 for v in h),'hidden_bound')
            legal=context['legal'];safe=context['terminal_safe_actions'];baseline=context['baseline']
            ck(len(legal)==6 and all(type(x) is bool for x in legal),'legal_schema')
            ck(baseline==max((a for a in range(6) if legal[a]),key=lambda a:(scores[a],-a)),'baseline_word_argmax')
            ck(baseline in safe and all(legal[a] for a in safe) and set(safe)-{baseline} <= {4,5},'terminal_safe_membership')
            phi=h+[F(1)]
            old_exact=[sum((phi[j]*old[(a-1)*49+j] for j in range(49)),F()) if a in (1,2,3) else scores[a] for a in range(6)]
            for a in (1,2,3):ck(abs(old_exact[a]-scores[a])<=eps,'actual_old_affine_roundoff_on_support')
            contexts[int(sid)]=(context,phi,old_exact)
        ck(len(contexts)==61,'support_context_count')
        aty=[F() for _ in range(294)];yb=F();supported_slacks=[]
        for row in rows:
            i=row['index'];yi=F(row['dual'])
            ck(yi==y[i]<0 and bytes.fromhex(row['marginal_f64le'])==marginal_raw[8*i:8*i+8],'individual_retained_dual_word')
            descr=row['description'];coefficient={}
            if i<34878:
                sid,winner,opponent=(descr[k] for k in ('state','winner','opponent'))
                context,phi,old_score=contexts[sid]
                ck(context['legal'][winner] and context['legal'][opponent] and winner!=opponent,'supported_actions_legal')
                if i<34876:
                    ck(descr['kind']=='preservation' and winner==context['baseline']
                       and opponent not in context['terminal_safe_actions'],'preservation_row_semantics')
                else:
                    ck(descr['kind']=='improvement' and sid==19506 and winner==5,'target_row_semantics')
                for action,sign in [(opponent,1),(winner,-1)]:
                    if action in (1,2,3):
                        for j,value in enumerate(phi):
                            if value:coefficient[49*(action-1)+j]=sign*value
                bound=old_score[winner]-old_score[opponent]-delta-eps*(int(winner in (1,2,3))+int(opponent in (1,2,3)))
                primal=increments+[abs(v) for v in increments]
            else:
                auxiliary=i-34878
                ck(descr=={'kind':'auxiliary','auxiliary_index':auxiliary},'auxiliary_index')
                if auxiliary<294:
                    j=auxiliary//2;coefficient={j:F(1 if auxiliary%2==0 else -1),147+j:F(-1)};bound=F()
                else:
                    ck(auxiliary==294,'budget_row_index');coefficient={j:F(1) for j in range(147,294)};bound=F(128)
                primal=increments+[abs(v) for v in increments]
            literal=row['coefficients_f64le']
            ck(len(literal)==len({entry[0] for entry in literal}) and [entry[0] for entry in literal]==sorted(coefficient),'exact_sparse_columns')
            ck({j:dyadic(bytes.fromhex(bits)) for j,bits in literal}==coefficient,'reconstructed_coefficients')
            ck(F(row['original_rhs'])==bound,'reconstructed_original_delta_rhs')
            slack=bound-sum((value*primal[j] for j,value in coefficient.items()),F())
            ck(slack>=0,'supported_serialized_candidate_primal_feasibility');supported_slacks.append(slack)
            yb+=yi*bound
            for j,value in coefficient.items():aty[j]+=yi*value
        residual=[F(0 if j<147 else 1)-aty[j] for j in range(294)]
        box=-16*sum(map(abs,residual[:147]),F())
        simplex=128*min(F(),min(residual[147:]))
        raw_lower=yb+box+simplex;lower=max(F(),raw_lower);gap=upper-lower
        ck(lower<=upper,'weak_duality_against_accepted_upper')
        ck(list(map(F,cert['transpose_times_dual']))==aty,'all_transpose_coordinates')
        ck(list(map(F,cert['residual']))==residual,'all_residual_coordinates')
        fields={'rhs_term':yb,'increment_box_correction':box,'auxiliary_simplex_correction':simplex,
                'raw_lower':raw_lower,'nonnegative_lower':lower,'upper':upper,'gap':gap,'relative_gap':gap/upper}
        for key,value in fields.items():
            ck(F(cert['bound'][key])==value and F(report['bound'][key])==value,'independent_exact_bound_'+key)
        ck(report['original_margin_certificate'] is True and report['internal_double_margin_used_for_lower_bound'] is False,'scope_flags')
        output.update(status='PASS',support_rows=224,support_states=61,full_marginal_words=35173,
                      exact={k:str(v) for k,v in fields.items()},display={k:float(v) for k,v in fields.items()},
                      all_supported_candidate_slacks_nonnegative=True,
                      scope='Fixed selected T target and TRAIN terminal-preserving sufficient affine action class; no value, L0, across-target or global-network optimum claim.')
    except BaseException as error:
        output.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
    finally:
        try:
            for _,(p,raw) in originals.items():ck(p.read_bytes()==raw,'final_original_bytes')
            ck(Path(__file__).read_bytes()==source and (here/'PLAN.json').read_bytes()==plan_raw,'final_checker_and_plan')
            output['inputs_unchanged']=True
        except BaseException as error:
            output.update(status='FAIL_FINAL_IDENTITY',inputs_unchanged=False,error=repr(error))
        signal.alarm(0)
        output.update(checks=checks,wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
                      source_sha256=sha(source),plan_sha256=sha(plan_raw))
        raw=(json.dumps(output,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
        with (here/'RESULT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        print(json.dumps({'status':output['status'],'checks':checks,'wall_seconds':output['wall_seconds'],
                          'result_sha256':sha(raw),'result_bytes':len(raw),'display':output.get('display'),'error':output.get('error')},sort_keys=True))
    return 0 if output['status']=='PASS' else 1


if __name__=='__main__':
    raise SystemExit(main())

"""Recovery of exact saved soft-loss bounds after local executor loss.

This repeats previously completed exact arithmetic and counts its CPU. It never
executes an Actor, PMF, optimizer, world generator or candidate modification.
"""
from fractions import Fraction as F
import argparse,gzip,hashlib,io,json,math,struct,time,zipfile
from pathlib import Path


def words(h,n):
    raw=bytes.fromhex(h);assert len(raw)==8*n
    v=struct.unpack('<'+'d'*n,raw);assert all(math.isfinite(x) for x in v)
    return tuple(F(x) for x in v)


def pin(p):
    raw=p.read_bytes();return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def dot(a,b):return sum((x*y for x,y in zip(a,b)),F())


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--solve-directory',type=Path,required=True)
    parser.add_argument('--feature-archive',type=Path,required=True)
    parser.add_argument('--parent-checkpoint',type=Path,required=True)
    parser.add_argument('--output-directory',type=Path,required=True)
    args=parser.parse_args()
    t=time.process_time();solve=args.solve_directory;archive=args.feature_archive
    assert pin(archive)=={'bytes':1080062,'sha256':'c8a335587e30959f6bd02e75f6bc98d91c7a28500131e03c27b82fd65fed2c65'}
    dp=solve/'OBJECTIVE_DEFINITION.private.json';rp=solve/'RESULT.public.json'
    definition=json.loads(dp.read_bytes());report=json.loads(rp.read_bytes())
    assert pin(dp)==report['objective_definition']
    parent_path=args.parent_checkpoint
    assert pin(parent_path)=={'bytes':172222,'sha256':'da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d'}
    parent=json.loads(gzip.decompress(parent_path.read_bytes()))
    bank={}
    with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as z:
        for name in sorted(z.namelist()):
            if '/data_q1/private_feature_bank/' in '/'+name and name.endswith('.jsonl.gz'):
                for line in gzip.decompress(z.read(name)).splitlines():
                    r=json.loads(line);k=r['feature_ref'];assert k not in bank
                    h=r['hidden49_f64le_hex'];bank[k]=(bytes.fromhex(h),words(h,49))
    order=definition['ordered_feature_refs']
    assert len(bank)==len(order)==len(set(order))==1386 and set(order)==set(bank)
    assert hashlib.sha256(b''.join(bank[k][0] for k in order)).hexdigest()==definition['H_f64_bytes_sha256']
    targets=definition['target_feature_refs'];assert len(targets)==len(set(targets))==7
    target=dict(zip(targets,words(definition['target_residuals_f64_hex'],7)))
    rho=F(1,1<<20);results={};gradients={};checkpoint_pins={}
    pack=lambda v:struct.pack('<'+'d'*len(v),*v)
    for method,name in [('direct_ball','DIRECT_BALL_DETAILS.private.json'),('projected_adam_1024','PROJECTED_ADAM_1024_DETAILS.private.json')]:
        p=solve/name;assert pin(p)==report['methods'][method]['private_details']
        d=json.loads(p.read_bytes());old,new=words(d['old_f64le_hex'],49),words(d['new_f64le_hex'],49)
        assert old==words(definition['parent_readout_f64_hex'],49)
        candidate_path=solve/report['methods'][method]['candidate_file']
        assert pin(candidate_path)==report['methods'][method]['candidate_checkpoint']
        actual=json.loads(gzip.decompress(candidate_path.read_bytes()))
        pn,cn=parent['network'],actual['network']
        assert pack(pn['w2'][3]+[pn['b2'][3]])==bytes.fromhex(d['old_f64le_hex'])
        assert pack(cn['w2'][3]+[cn['b2'][3]])==bytes.fromhex(d['new_f64le_hex'])
        for k in ('w1','b1'):
            pv=[x for row in pn[k] for x in row] if k=='w1' else pn[k]
            cv=[x for row in cn[k] for x in row] if k=='w1' else cn[k]
            assert pack(pv)==pack(cv)
        assert all(pack(pn['w2'][j])==pack(cn['w2'][j]) for j in range(3))
        assert pack(pn['b2'][:3])==pack(cn['b2'][:3])
        assert {k:v for k,v in parent.items() if k!='network'}=={k:v for k,v in actual.items() if k!='network'}
        checkpoint_pins[method]=pin(candidate_path)
        delta=tuple(b-a for a,b in zip(old,new));norm2=dot(delta,delta)
        assert norm2<=1 and norm2==F(report['methods'][method]['stored_delta_norm_squared_exact'])
        mt=mp=F();half=[rho*x for x in delta]
        for k in order:
            h=bank[k][1];w=F(1,7) if k in target else F(1,1379)
            e=dot(h,delta)-target.get(k,F())
            if k in target:mt+=w*e*e
            else:mp+=w*e*e
            for j,x in enumerate(h):half[j]+=w*e*x
        obj=mt+mp+rho*norm2
        results[method]={'objective_exact':str(obj),'objective_display':float(obj),
            'norm_squared_exact':str(norm2),'target_MSE_exact':str(mt),'protection_MSE_exact':str(mp),
            'stored_unit_ball_admitted':True,'reported_objective_absolute_difference':abs(float(obj)-report['methods'][method]['stored_delta_objective']['total'])}
        gradients[method]={'half_gradient_exact':list(map(str,half))}
        if method=='direct_ball':
            lam=F(report['methods'][method]['direct_KKT_multiplier']);assert lam>=0
            residual=[g+lam*x for g,x in zip(half,delta)];residual2=dot(residual,residual)
            gap=lam*(1-norm2)+residual2/(rho+lam)
            assert 0<=gap<F(1,10**12) and float(gap)==5.511746784866808e-16
            results[method].update(nonnegative_multiplier_exact=str(lam),stationarity_squared_exact=str(residual2),
                stationarity_L2_display=math.sqrt(float(residual2)),global_unit_ball_primal_upper_exact=str(obj),
                global_unit_ball_dual_lower_exact=str(obj-gap),global_suboptimality_upper_exact=str(gap),
                global_suboptimality_upper_display=float(gap),PSD_lower_bound_used_exact=str(rho),exact_zero_gap_claimed=False)
    diff=F(results['projected_adam_1024']['objective_exact'])-F(results['direct_ball']['objective_exact'])
    assert diff>0 and float(diff)==7.981535164447379e-05
    result={'schema':'hepta.wsp.exact-belief49-soft-objective-recovery.v2','methods':results,
        'target_states':7,'protection_states':1379,'eligible_parameters':49,
        'scope':'Exact-rational frozen binary64 feature/residual soft quadratic on the stored L2<=1 ball',
        'Adam_minus_Direct_objective_exact':str(diff),'Adam_minus_Direct_objective_display':float(diff),
        'actual_checkpoint_head_word_bindings_passed':2,'encoder_Q_and_all_nonneural_fields_unchanged':True,
        'checkpoint_pins':checkpoint_pins,'parent':pin(parent_path),
        'quality_implication':'Soft-loss near-optimality is not action protection, NDU optimality or population quality',
        'reported_direct_protected_action_failures':17,'new_Actor_calls':0,'new_PMFs':0,'new_worlds':0,
        'new_optimization_solves':0,'new_candidate_files':0,'repeated_exact_arithmetic_due_executor_loss':True,
        'prior_observed_CPU_seconds':[1.890677137,0.040393871000000005],
        'prior_result_sha256':'5e92d1821de3140b35e5ed7ab8f0856d944fe3953cceedc778d91003b9f282d9',
        'prior_checkpoint_attestation_sha256':'6374a758fbb567cc96a107bbfc1e5587041d2bb52a890c7ce0875d3e7e7c2067',
        'prior_local_files_lost_and_not_claimed_restored_bytewise':True,
        'repeat_internal_CPU_seconds':time.process_time()-t,'process_CPU_seconds_observed':time.process_time(),
        'source':pin(Path(__file__)),'input_pins':{p.name:pin(p) for p in (archive,dp,rp,solve/'DIRECT_BALL_DETAILS.private.json',solve/'PROJECTED_ADAM_1024_DETAILS.private.json')}}
    output=args.output_directory;output.mkdir(exist_ok=False)
    (output/'RESULT.public.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    (output/'EXACT_GRADIENTS.private.json').write_text(json.dumps(gradients,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'path':str(output),'result':pin(output/'RESULT.public.json'),
        'repeat_internal_CPU_seconds':result['repeat_internal_CPU_seconds'],'process_CPU_seconds_observed':result['process_CPU_seconds_observed'],
        'gap_upper':results['direct_ball']['global_suboptimality_upper_display'],'checkpoint_bindings_passed':2,
        'new_Actor_calls':0,'new_worlds':0,'new_optimization_solves':0}))


if __name__=='__main__':main()

"""Freeze all101 target-witness affine systems before any numerical fit."""
import time
START=time.monotonic()
import argparse,hashlib,json,resource,signal,traceback
from fractions import Fraction as F
from pathlib import Path
import qp_common_v1 as c
import qp_dual_v1 as dual

def main():
    ap=argparse.ArgumentParser();ap.add_argument('protocol');ap.add_argument('sha256');args=ap.parse_args()
    c.limits(45,60);p,np=c.protocol(args.protocol,args.sha256)
    root=Path(p['constraint_freeze_root']);root.mkdir(mode=0o700,exist_ok=False)
    result=dict(completed=False,protocol_sha256=args.sha256,real_weight_updates=0,
        new_worlds=0,confirmation_worlds_read=0,model_forwards=0)
    try:
        dr,d,a=c.dataset(p,np)
        epsilon=F(p['epsilon_exact']);tie=F(p['tie_margin_exact'])
        radius=F(p['radius_exact']);assert radius==F(float(d['radius']))
        assert str(radius*radius)==p['radius_squared_exact']
        digest=hashlib.sha256();count=0
        rows,bads=np.nonzero(a['union'])
        for i,bad in zip(rows,bads):
            spec=('safety',int(i),int(a['actions'][i]),int(bad))
            rhs=dual.rhs_exact(spec,a['scores'],epsilon,tie)
            digest.update(c.encoded([*spec,str(rhs)]));count+=1
        base=dict(schema='hepta-QP-parent-witness-base-v1',rows=count,
            row_order='state ascending, bad action ascending',
            row_digest=digest.hexdigest(),union_bad=c.pin(a['union'].astype('u1').tobytes()),
            dataset=p['dataset'],radius_exact=str(radius),epsilon_exact=str(epsilon),
            tie_margin_exact=str(tie),editable_action_blocks={'1':[0,49],'2':[49,98],'3':[98,147]},
            rhs='margin - (F64(z0_good) - F64(z0_bad)); all arithmetic exact rational',
            safety_margin='0 if bad>parent else min(2^-30,exact original gap/2)',
            interpretation='All base rows retained except target root, replaced by all legal root rivals')
        c.save(root,'BASE_SYSTEM.json',base)
        targets=[];constant=0
        for ordinal,target in enumerate(d['targets']):
            i,t=int(target['root_index']),int(target['target'])
            assert all(F(target['exact_advantages'][law])>0 for law in ('learned','independent'))
            assert a['masks'][i,t] and not a['union'][i,t]
            specs=[('root',i,t,int(bad)) for bad in np.flatnonzero(a['masks'][i]) if bad!=t]
            root_rows=[dict(spec=list(spec),rhs_exact=str(dual.rhs_exact(spec,a['scores'],epsilon,tie))) for spec in specs]
            system=dict(base=base,exclude_base_state=i,root_rows=root_rows,
                target_witness=t,all_state_actual_BAD_gate_exempts_no_state=True)
            identity=c.pin(c.encoded(system))
            certificates=[]
            for spec in specs:
                if spec[2] not in (1,2,3) and spec[3] not in (1,2,3):
                    cert=dual.from_specs([spec],None,a['scores'],[F(1)],radius,epsilon,tie)
                    if cert['verified_exclusion']:certificates.append(cert)
            rejected=bool(certificates);constant+=int(rejected)
            targets.append(dict(ordinal=ordinal,id='target_%03d'%ordinal,**target,
                constraint_system=identity,root_rows=root_rows,
                excluded_parent_witness_rows=int(a['union'][i].sum()),
                reason='exact zero coefficient root conflict' if rejected else 'pending bounded numerical search',
                constant_certificates=certificates))
        frozen=dict(schema='hepta-QP-root-witness-targets-v2',base=base,targets=targets,
            target_count=101,exact_constant_rejections=constant,numerical_targets=101-constant,
            old_44_resource_count_is_superseded=True,all_state_BAD_gate_exempts_no_state=True)
        entry=c.save(root,'TARGETS_V2.json',frozen)
        c.save(root,'DUAL_TOY_QUALIFICATION.json',dual.qualify())
        result.update(completed=True,targets=entry,base_system_digest=base['row_digest'],
            exact_constant_rejections=constant,numerical_targets=101-constant,
            root_witness='forced positive-advantage target',other_state_witness='E6 parent',
            full_safety_rows=count,all101_constraint_hashes=[x['constraint_system'] for x in targets])
    except BaseException as error:result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        result.update(CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,'RESULT.json',result);print(json.dumps(result,sort_keys=True),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())


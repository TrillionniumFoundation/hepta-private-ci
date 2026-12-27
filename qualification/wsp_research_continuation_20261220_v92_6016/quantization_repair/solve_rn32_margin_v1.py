"""One fixed Q147 target with a predeclared storage-quantization guard."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[key] = '1'
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import time
import traceback
from collections import Counter
from fractions import Fraction as F

CPU,WALL = time.process_time(),time.monotonic()
assert len(sys.argv) == 3
cfgraw = Path(sys.argv[1]).read_bytes()
assert len(cfgraw) < 1048576 and hashlib.sha256(cfgraw).hexdigest() == sys.argv[2]
cfg = json.loads(cfgraw)
assert cfg['schema'] == 'wsp-rn32-margin-single-target-v1'
source_root = Path(__file__).resolve().parent
for name,identity in cfg['code_files'].items():
    q = source_root/name
    assert not q.is_symlink() and q.stat().st_nlink == 1
    raw = q.read_bytes()
    assert len(raw) == identity['bytes'] and hashlib.sha256(raw).hexdigest() == identity['sha256']
sys.path.insert(0,str(source_root))
import repair_common_v1 as c
import frozen_precision_v91 as p
import exact_f32_round as rnd
from guard_derivation_v1 import derive


def main():
    np = c.initialize(cfg,'solve',20,30)
    counts = Counter()
    result = {'schema':cfg['schema'],'completed':False,'eligible':False,'classification':'UNRESOLVED',
              'configuration_sha256':sys.argv[2],'target':'target_012','new_worlds':0,
              'confirmation_worlds_read':0,'neural_gradient_steps':0,'production_writes':0,
              'parent_center':'original E6 Q147','storage':'RN32 read by unchanged F64 Actor'}
    history,specs = [],[]
    x,last,scan_passed = None,None,False
    try:
        p.save('CONFIGURATION.json',cfgraw,True)
        for name,identity in cfg['code_files'].items():
            p.save('source/'+name,p.read(source_root/name,identity),True)
        proof = derive()
        p.save('GUARD_EXACT_DERIVATION.json',proof)
        p.need(cfg['guard_exact'] == proof['guard_exact'] == str(F(1,2**18)), 'fixed guard')
        from scipy.optimize import minimize,LinearConstraint
        d,a = c.dataset(cfg,np)
        parent,raw_parent,manifest = c.parent(cfg,np)
        parent_net = {k:np.asarray(v,dtype='<f8') for k,v in parent['network'].items()}
        p.need(np.column_stack((parent_net['w2'][:3],parent_net['b2'][:3])).tobytes() == a['theta0'].tobytes(), 'original parent coordinate order')
        frozen = p.load(Path(cfg['constraint_freeze_root'])/cfg['constraint_freeze']['file'],cfg['constraint_freeze'])
        target = frozen['targets'][12]
        p.need(target['ordinal'] == 12 and target['name'] == 'development_030' and target['root_index'] == 12195
               and target['target'] == 5 and not target['constant_certificates'], 'fixed original target')
        H,z0 = a['H'],a['scores']
        root,target_action = 12195,5
        epsilon,tie,guard,radius = map(F,(cfg['epsilon_exact'],cfg['tie_margin_exact'],cfg['guard_exact'],cfg['radius_exact']))
        p.need(radius == F(708199901541993,1125899906842624) and radius < 1, 'original radius')
        p.need(epsilon == F(1,2**20) and tie == F(1,2**30), 'original margins')
        def margin(spec):
            kind,i,g,b = spec
            gap = F(float(z0[i,g]))-F(float(z0[i,b]))
            base = epsilon if kind == 'root' else (min(tie,gap/2) if b < g else F(0))
            return base+(guard if g in (1,2,3) or b in (1,2,3) else F(0)),gap
        def linear(spec):
            kind,i,g,b = spec
            row = np.zeros(147)
            for action,sign in ((g,1),(b,-1)):
                if action in (1,2,3):
                    row[49*(action-1):49*action] += sign*H[i]
            m,gap = margin(spec)
            return row,float(m-gap)
        root_specs = [('root',root,target_action,int(b)) for b in np.flatnonzero(a['masks'][root]) if b != target_action]
        for spec in root_specs:
            row,rhs = linear(spec)
            if np.any(row):
                specs.append(spec)
            else:
                p.need(rhs <= 0,'constant root comparison')
        active = set(specs)
        ri,ba = np.nonzero(a['union'])
        keep = ri != root
        ri,ba = ri[keep],ba[keep]
        good = a['actions'][ri]
        gaps = z0[ri,good]-z0[ri,ba]
        margins = np.where(ba < good,np.minimum(float(tie),gaps/2),0.)
        p.need(np.all(gaps >= margins) and np.all(margins[ba < good] > 0),'original safety tie margins')
        editable = np.isin(good,(1,2,3)) | np.isin(ba,(1,2,3))
        margins += np.where(editable,float(guard),0.)
        cfgs = cfg['solver']
        p.need(cfgs == {'rounds':32,'cuts_per_round':32,'max_active_rows':1024,'iterations':100,'ftol':1e-12,'scan_tolerance_exact':str(F(1,2**40))},'fixed solver budget')
        tolerance = float(F(cfgs['scan_tolerance_exact']))
        x = np.zeros(147)
        reason = 'round_budget'
        solver_cpu,solver_wall = time.process_time(),time.monotonic()
        for round_index in range(32):
            if time.monotonic()-WALL >= 25 or time.process_time()-CPU >= 16:
                reason = 'reserved_finalization_budget'
                break
            rows = [linear(s) for s in specs]
            A = np.stack([r[0] for r in rows]); b = np.asarray([r[1] for r in rows])
            scale = np.linalg.norm(A,axis=1)
            p.need(np.all(scale > 0),'nonzero active rows')
            last = minimize(lambda v:.5*float(v@v),x,jac=lambda v:v,method='SLSQP',
                            constraints=[LinearConstraint(A/scale[:,None],b/scale,np.inf)],
                            options={'ftol':1e-12,'maxiter':100,'disp':False})
            counts['SLSQP_calls'] += 1
            counts['SLSQP_iterations'] += int(last.nit)
            x = np.asarray(last.x,dtype='<f8')
            entry = {'round':round_index,'active_rows':len(specs),'solver_success':bool(last.success),
                     'status':int(last.status),'message':str(last.message),'iterations':int(last.nit),
                     'raw_delta':p.save('iterates/round_%03d.f64le'%round_index,x.tobytes(),True)}
            history.append(entry)
            if x.shape != (147,) or not np.isfinite(x).all():
                reason = 'nonfinite_or_wrong_shape_solver_endpoint'
                break
            norm = float(np.linalg.norm(x))
            entry['raw_delta_norm'] = norm
            z = z0.copy(); z[:,1:4] += H@x.reshape(3,49).T
            counts['affine_screen_rows'] += 76984
            violations = margins-(z[ri,good]-z[ri,ba])
            rv = max(float(margin(s)[0])-(z[root,s[2]]-z[root,s[3]]) for s in root_specs)
            violated = np.flatnonzero(violations > tolerance)
            entry.update(root_max_violation=float(rv),safety_max_violation=float(np.max(violations)),
                         violated_safety_rows=len(violated),active_min_residual=float(np.min(A@x-b)))
            if norm > float(radius)+tolerance:
                reason = 'raw_endpoint_outside_radius_no_exclusion_claim'
                break
            if rv <= tolerance and not len(violated):
                scan_passed = True
                reason = 'complete_guarded_affine_screen_passed'
                break
            ordered = violated[np.lexsort((ba[violated],ri[violated],-violations[violated]))]
            additions = []
            for k in ordered:
                spec = ('safety',int(ri[k]),int(good[k]),int(ba[k]))
                if spec not in active:
                    additions.append(spec); active.add(spec)
                    if len(additions) == 32:
                        break
            if not additions:
                reason = 'no_new_violated_cut_or_root_numerics'
                break
            if len(specs)+len(additions) > 1024:
                reason = 'active_cut_budget'
                break
            specs.extend(additions)
            counts['new_safety_cuts'] += len(additions)
        result.update(termination_reason=reason,guarded_scan_passed=scan_passed,
                      safety_comparisons=len(ri),constant_safety_comparisons=int((~editable).sum()),
                      solver_CPU_seconds=time.process_time()-solver_cpu,solver_wall_seconds=time.monotonic()-solver_wall,
                      minimum_norm_optimality_proved=False)
        if x is not None and x.shape == (147,) and np.isfinite(x).all():
            raw_norm2 = sum((F(float(v))**2 for v in x),F(0))
            theta64 = a['theta0']+x.reshape(3,49)
            theta32,word_records = [],[]
            for i,value in enumerate(theta64.flat):
                before = rnd.float64_word(float(value))
                word = rnd.round_f64_word_to_f32(before)
                rnd.verify_nearest_even(before,word)
                lifted = rnd.lift_f32_word_to_f64(word)
                p.need(struct.pack('<f',float(value)) == struct.pack('<I',word),'independent integer RN32 matches host conversion')
                theta32.append(rnd.word_float64(lifted))
                word_records.append({'coordinate':i,'parent_f64_le':struct.pack('<d',float(a['theta0'].flat[i])).hex(),
                                     'raw_f64_le':struct.pack('<Q',before).hex(),'RN32_le':struct.pack('<I',word).hex(),
                                     'lifted_f64_le':struct.pack('<Q',lifted).hex()})
            counts['integer_nearest_even_checks'] = 147
            theta32 = np.asarray(theta32,dtype='<f8').reshape(3,49)
            norm2 = sum(((F(float(v))-F(float(u)))**2 for v,u in zip(theta32.flat,a['theta0'].flat)),F(0))
            candidate = copy.deepcopy(parent)
            raw_candidate = copy.deepcopy(parent)
            for model,theta in ((candidate,theta32),(raw_candidate,theta64)):
                model['network']['w2'][:3] = theta[:,:48].tolist()
                model['network']['b2'][:3] = theta[:,48].tolist()
                restored = copy.deepcopy(model)
                restored['network']['w2'][:3] = parent['network']['w2'][:3]
                restored['network']['b2'][:3] = parent['network']['b2'][:3]
                p.need(p.encoded(restored) == p.encoded(parent),'whole canonical inverse and exact protected fields')
            net = {k:np.asarray(v,dtype='<f8') for k,v in candidate['network'].items()}
            out = np.asarray([net['w2']@h[:48]+net['b2'] for h in H])
            counts['cached_F64_head_rows'] = 76984
            p.need(np.array_equal(out[:,3].view('u8'),a['out'][:,3].view('u8')),'all cached Belief words unchanged')
            z = c.scores(out,np)
            actions = np.argmax(np.where(a['masks'],z,-np.inf),axis=1).astype('u1')
            bad = {law:int(mask[np.arange(76984),actions].sum()) for law,mask in a['bad'].items()}
            counts['cached_BAD_classifications'] = 153968
            root_margin = min(float(z[root,target_action]-z[root,j]) for j in np.flatnonzero(a['masks'][root]) if j != target_action)
            eligible = bool(scan_passed and raw_norm2 <= 1 and norm2 <= radius*radius and int(actions[root]) == target_action
                            and root_margin >= float(epsilon) and not any(bad.values()))
            result['endpoint'] = {
                'parent_original':p.save('checkpoints/E6.original.json.gz',raw_parent,True),
                'raw_F64_model':p.save('checkpoints/raw_F64_model.json.gz',raw_candidate),
                'RN32_read_F64_model':p.save('checkpoints/RN32_read_F64_model.json.gz',candidate),
                'word_records':p.save('RN32_WORDS.json',word_records),
                'Q147_F32':p.save('checkpoints/Q147.f32le',b''.join(bytes.fromhex(w['RN32_le']) for w in word_records),True),
                'Q147_lifted_F64':p.save('checkpoints/Q147.f64le',theta32.tobytes(),True),
                'cached_actions':p.save('CACHED_ACTIONS.u8',actions.tobytes(),True),
                'cached_scores':p.save('CACHED_SCORES.f64le',z.astype('<f8').tobytes(),True),
                'raw_delta_norm_squared_exact':str(raw_norm2),'actual_parent_center_norm_squared_exact':str(norm2),
                'radius_squared_exact':str(radius*radius),'root_action':int(actions[root]),
                'root_margin':root_margin,'BAD_counts':bad,'protected_fields_unchanged':True,
                'full_canonical_inverse_equals_parent':True,
            }
            result.update(eligible=eligible,classification='PENDING_ACTUAL_ACTOR_PMF' if eligible else 'CACHED_OR_AFFINE_GATE_FAILED')
        result['completed'] = True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc(),eligible=False)
    finally:
        result.update(history=history,active_specs=[list(s) for s in specs],constraints_never_deleted=True)
        c.finalize(result,counts,CPU,WALL)
    return 0 if result['completed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())

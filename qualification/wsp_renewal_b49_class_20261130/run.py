"""One B49 proposal per original parent, with complete cached baseline authority."""
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import signal
import sys
import time
import traceback
import zipfile


def main():
    started = time.monotonic(); protocol_path, protocol_sha, inputs, output = sys.argv[1:]
    source = Path(protocol_path).parent; output = Path(output); output.mkdir(exist_ok=False)
    result = dict(schema='hepta-b49-fixed-policy-class-actual-v1', status='FAILED', fits={}, error=None,
        family='B49', original_Q147_protected=True, new_worlds=0, entropy=0, hidden_calls=0,
        baseline_forward_replays=0, exact_minimum_norm_proved=False, infeasibility_proved=False)
    work = {}; vg = None; prior_zip = None
    def budget():
        if time.process_time() > 110 or time.monotonic() - started > 130:
            raise TimeoutError('fixed whole-science cooperative budget')
    def alarm(_sig, _frame): raise TimeoutError('fixed whole-science wall alarm')
    signal.signal(signal.SIGALRM, alarm); signal.alarm(135)
    try:
        raw = Path(protocol_path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != protocol_sha: raise ValueError('protocol identity')
        p = json.loads(raw)
        if p['status'] != 'FROZEN_FOR_ONE_LOCAL_STUDY': raise ValueError('unfrozen protocol')
        for name, pin in p['source_files'].items():
            file = source / name
            if file.is_symlink() or not file.is_file(): raise ValueError('regular fixed source')
            body = file.read_bytes()
            if len(body) != pin['bytes'] or hashlib.sha256(body).hexdigest() != pin['sha256']:
                raise ValueError('source closure changed: ' + name)
        sys.path.insert(0, str(source / 'reference')); sys.path.insert(0, str(source))
        import numpy as np
        import prior_factorial as F
        import data_contract as dc
        import value_graph as vg
        import fresh_io
        import active_projection as solver
        import belief_cell as core
        import baseline
        import candidate
        for m in (F, dc, vg, fresh_io, solver):
            if Path(m.__file__).resolve().parent != (source / 'reference').resolve():
                raise ValueError('unexpected dependency import')
        for m in (core, baseline, candidate):
            if Path(m.__file__).resolve().parent != source.resolve():
                raise ValueError('unexpected local import')
        if np.__version__ != '2.3.5' or sys.version_info[:2] != (3, 12) or sys.byteorder != 'little':
            raise ValueError('original local numerical family')
        if len(os.sched_getaffinity(0)) != 1 or any(os.environ.get(k) != '1' for k in p['threadpool_variables']):
            raise ValueError('single CPU and four threadpool limits')
        config_raw = F.checked(Path(inputs).parent, dict(path=Path(inputs).name, **p['execution_input_manifest']))
        config = json.loads(config_raw)
        if set(config) != {'original_root', 'prior_root'}: raise ValueError('private input locator schema')
        original_root = Path(config['original_root']); prior_root = Path(config['prior_root'])
        def read(pin):
            budget(); body = F.checked(original_root, pin)
            core.charge(work, 'original_complete_file_reads'); core.charge(work, 'original_complete_bytes_read', len(body))
            return body
        original = json.loads(read(dict(path='ORIGINAL_PROTOCOL.json', **p['original_protocol'])))
        original_pins = F.members(original)
        for pin in original_pins: read(pin)
        reader = original_root / 'numerical/mxcsr.so'
        numeric = fresh_io.runtime_record(reader, p['numeric_reader_sha256'])
        if len(list(Path('/proc/self/task').iterdir())) != 1:
            raise ValueError('scientific process spawned unexpected threads')
        F.save(output / 'NUMERIC_BEFORE.json', numeric)
        if {k:v for k,v in numeric.items() if k != 'mxcsr_hex'} != p['expected_numeric_capsule']:
            raise ValueError('prior numerical capsule differs')
        prior_zip, prior_result = baseline.open_prior(prior_root, p, F, work, budget)
        if prior_result['work']['exact_graph_validation_calls_completed'] != 160:
            raise ValueError('complete prior graph validation authority')
        cache = {}; source_rows = 0
        for fit in F.FITS:
            spec = original['fits'][str(fit)]; base = F.decode(read(spec['model']), dc); head = dc.head(base)
            core.finite(head, (4, 49)); raw_h = read(spec['hidden'])
            with zipfile.ZipFile(io.BytesIO(raw_h)) as z:
                if z.namelist() != ['H.npy'] or z.getinfo('H.npy').file_size > 32 << 20 or z.testzip() is not None:
                    raise ValueError('original complete single-H archive')
            with np.load(io.BytesIO(raw_h), allow_pickle=False) as z: hidden = z['H']
            graphs = []
            for ordinal, item in enumerate(spec['graphs']):
                graph = F.decode(read(item['graph']), dc); keys = [dc.canonical(s) for s in graph['states']]
                if (graph['keys'] != keys or dc.digest(dc.canonical(keys).encode()) != item['state_order_sha256']
                        or graph['state_order_sha256'] != item['state_order_sha256']):
                    raise ValueError('full original state ordering')
                h = hidden[item['row_start']:item['row_end']]; core.finite(h, (len(keys), 49))
                if np.any(abs(h) > 1) or not np.all(h[:, 48] == 1): raise ValueError('original tanh49 contract')
                old = baseline.world(prior_zip, prior_result, fit, ordinal, item, spec['model'], head, h, graph, F, work)
                graphs.append(dict(graph=graph, hidden=h, old=old)); source_rows += len(h)
            cache[fit] = dict(base=base, head=head, graphs=graphs, spec=spec)
        if work['prior_worlds_authenticated'] != 160 or source_rows != 72374:
            raise ValueError('all160 original cache authentication must precede any optimizer')
        F.save(output / 'PREFLIGHT.json', dict(qualified=True, work=work.copy(),
            worlds=160, rows=source_rows, original_protocol=p['original_protocol'],
            prior=p['prior'], new_forward_calls=0, new_DP_calls=0, numerical_capsule=numeric))

        for fit in F.FITS:
            if 110 - time.process_time() < 25 or 130 - (time.monotonic() - started) < 29:
                result['fits'][str(fit)] = dict(status='NOT_RUN_BUDGET_BEFORE_START', solver_attempted=False,
                    accepted=False, selected='KEEP', candidate_calls=0, continuation_authorized=False)
                continue
            budget(); parent_start = time.process_time(); parent_wall = time.monotonic()
            def parent_budget():
                budget()
                if time.process_time() - parent_start > 20 or time.monotonic() - parent_wall > 24:
                    raise TimeoutError('fixed parent20CPU/24wall budget')
            row = dict(status='STARTED', selected='KEEP', accepted=False, work={}, worlds=[], error=None)
            result['fits'][str(fit)] = row; current = cache[fit]; base, head = current['base'], current['head']
            directory = output / str(fit); directory.mkdir(); blocks=[]; rhs=[]; ids=[]; vectors={}
            F.save(directory / 'STARTED.json', dict(fit=fit, before_work=work.copy(), solver_limit=1,
                parent_cpu_seconds=20, parent_wall_seconds=24))
            try:
                for ordinal, item in enumerate(current['graphs']):
                    parent_budget(); g=item['graph']; h=item['hidden']; old=item['old']
                    a,b,identities=core.build_world(h,head,old['detail']['scores'],np.asarray(g['masks'],bool),
                        np.asarray(g['terminal'],dtype='<f8'),row['work'],parent_budget)
                    blocks.append(a);rhs.append(b);ids.extend(dict(ordinal=ordinal,**v) for v in identities)
                    if len(ids)>core.MAX_ROWS:raise ValueError('complete parent affine row cap')
                matrix=np.concatenate(blocks,axis=0);bounds=np.concatenate(rhs);vectors['rhs']=bounds
                F.save(directory/'SYSTEM.json',dict(fit=fit,rows=len(bounds),columns=49,
                    matrix_sha256=F.sha(matrix.tobytes()),rhs_sha256=F.sha(bounds.tobytes()),
                    identities=ids,exact_radius_source='original Q147',margin=core.MARGIN,
                    affine_proxy_is_not_F64_certificate=True))
                rows,proposal=core.propose(matrix,bounds,head,solver,row['work'],parent_budget)
                vectors.update(delta=proposal.pop('delta'),multipliers=proposal.pop('multipliers'),head=rows)
                row['proposal']=proposal;row['changed_B_words']=int(np.count_nonzero(rows[3].view('u8')!=head[3].view('u8')))
                if rows.tobytes()==head.tobytes():
                    for ordinal,item in enumerate(current['graphs']):
                        parent_budget();old=item['old'];g=item['graph']
                        gate=core.policy_gate(old['detail']['scores'],old['detail']['scores'],np.asarray(g['masks'],bool),np.asarray(g['terminal'],dtype='<f8'))
                        row['worlds'].append(dict(ordinal=ordinal,qualified=gate['passed'],policy_gate=gate,
                            cached_unchanged_model=True,utility_difference=0.,report=old['report'],KEEP_report=old['report']))
                    parent_budget()
                    row.update(status='UNCHANGED_KEEP',accepted=all(x['qualified'] for x in row['worlds']),candidate_replays=0)
                else:
                    actual,gate=candidate.serialized(base,rows,directory,dc,F);row['model_gate']=gate
                    if actual is None:row['status']='REJECTED_EXACT_BALL'
                    else:
                        for ordinal,item in enumerate(current['graphs']):
                            parent_budget();prefix={};observed=None
                            try:
                                observed=candidate.evaluate(item['graph'],item['hidden'],actual,item['old'],vg,core,row['work'],prefix,parent_budget)
                                observed.update(ordinal=ordinal,identity=item['old']['identity']);row['worlds'].append(observed)
                            finally:candidate.persist(directory/f'WORLD_{ordinal:02d}.npz',prefix,observed,F)
                        parent_budget()
                        accepted=all(x['qualified'] for x in row['worlds']) and len(row['worlds'])==32
                        row.update(status='ACCEPTED_B49' if accepted else 'REJECTED_ACTUAL_GATES',accepted=accepted,
                            selected='B49' if accepted else 'KEEP')
            except solver.SolverAbstained as e:
                row.update(status='SOLVER_ABSTAINED',error={'type':type(e).__name__,'message':str(e)})
            except TimeoutError as e:
                row.update(status='BUDGET_EXHAUSTED',error={'type':type(e).__name__,'message':str(e)})
            except BaseException:
                row.update(status='FAILED',error={'traceback':traceback.format_exc()})
                raise
            finally:
                if vectors:
                    with (directory/'VECTORS.npz').open('xb') as f:np.savez_compressed(f,**vectors);f.flush();os.fsync(f.fileno())
                row.update(process_cpu_seconds=time.process_time()-parent_start,wall_seconds=time.monotonic()-parent_wall,
                    tail='parent RESULT fsync additionally counted by whole-process wait4',infeasibility_proved=False)
                F.save(directory/'RESULT.json',row)
        after=fresh_io.runtime_record(reader,p['numeric_reader_sha256']);F.save(output/'NUMERIC_AFTER.json',after)
        if {k:v for k,v in after.items() if k!='mxcsr_hex'} != {k:v for k,v in numeric.items() if k!='mxcsr_hex'}:
            raise ArithmeticError('numeric capsule changed')
        for pin in original_pins:read(pin)
        if any(vg.WORK[k] for k in ('hidden_forward_calls','own_graphs','semantic_physical_calls','own_optimal_DPs')):
            raise ArithmeticError('unexpected hidden/semantic/graph/teacher work')
        result['status']='COMPLETE'
    except BaseException:
        result['error']=traceback.format_exc()
    finally:
        signal.alarm(0)
        if prior_zip is not None:prior_zip.close()
        result.update(work=work,source_work=dict(vg.WORK) if vg is not None else None,
            process_cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-started,
            cost_scope='same fresh process imports/authentication/allattempts/saves; final RESULT and owner packaging additionally accounted by actual wait4')
        raw=(json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
        with (output/'RESULT.json').open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return 0 if result['status']=='COMPLETE' else 1


if __name__=='__main__':raise SystemExit(main())

import ast
import dataclasses
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback

for key in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'

import numpy as np
from hepta_cells.improvement_program import Program, apply_program, mutations, panel, predicted
from hepta_cells.retention import MacBudget
from hepta_cells.subspace_retention import learned_prior

ROOT = Path(__file__).resolve().parent
PLAN = json.loads((ROOT / 'FINITE_IMPROVEMENT_PLAN.json').read_bytes())
sha = lambda b: hashlib.sha256(b).hexdigest()

def original_select():
    source = (ROOT / 'original_improvement_study.py').read_text()
    module = ast.parse(source)
    body = [n for n in module.body if isinstance(n, ast.FunctionDef) and n.name == 'select']
    if len(body) != 1:
        raise ValueError('original selection definition count')
    namespace = {'np': np}
    exec(compile(ast.Module(body=body, type_ignores=[]), 'pinned-source-select.py', 'exec'), namespace)
    return namespace['select']

def ordinary_children(parent, stage):
    edits = {
        1: [('residual_threshold', value) for value in (0.01, 0.05, 0.2, 0.8)],
        2: [('shared_rows', 8), ('shared_rows', 12), ('private_rows', 8),
            ('private_rows', 12), ('development_rows', 16),
            ('development_rows', 32), ('private_scale', 0.75)],
    }
    return [dataclasses.replace(parent, **{field: value}) for field, value in edits[stage]]

def ordinary_select(records):
    reference = np.asarray([r['loss']['B'] for r in records[0]['observations']], dtype=np.float64)
    eligible = []
    for index, record in enumerate(records):
        scores = np.asarray([r['loss']['B'] for r in record['observations']], dtype=np.float64)
        if not np.isfinite(scores).all():
            raise ValueError('nonfinite per-case observations')
        if np.any(scores > reference + PLAN['case_noninferiority']):
            continue
        mean_loss = float(np.mean(scores))
        if mean_loss <= float(np.mean(reference)) + PLAN['mean_noninferiority']:
            eligible.append((record['adaptation_macs'], mean_loss, record['digest'], index))
    return records[min(eligible)[-1]]

def select_current(records, arm, select):
    if arm == 'ordinary':
        return ordinary_select(records)
    normalized = [dict(program_digest=r['digest'], adaptation_dense_mac=r['adaptation_macs'],
                    cases=[dict(metrics={'B': {'observed_mse': point['loss']['B']}}) for point in r['observations']]) for r in records]
    winner, _ = select(normalized, normalized[0], PLAN)
    return records[next(i for i,r in enumerate(normalized) if r is winner)]

def panel_set(role_name, seed, residual):
    opts = {k: PLAN[k] for k in ['width','old_rows','new_rows','development_rows','fitness_rows','noise']}
    return {part: panel(seed, 'gaussian', residual, part, partition=role_name, **opts)
            for part in ('train', 'development', 'fitness')}

def corpus(part, result):
    cases = []
    for seed in PLAN[part + '_seeds']:
        for residual in PLAN['meta_residuals']:
            data = panel_set(part, seed, residual)
            ib = MacBudget(PLAN['inner_mac_cap'])
            initial, _ = learned_prior({t:(data['train'][t]['features'],data['train'][t]['targets'])
                                          for t in ('A0','A1')}, seed, ib)
            identity = dict(seed=seed,residual=residual,partition=part,
                            initial=initial.digest, initialization_macs=ib.used)
            result['initials'].append(identity)
            cases.append((initial, data, identity))
    return cases

def evaluate(program, cases, label, result):
    record = {'program':dataclasses.asdict(program),'digest':program.digest,'adaptation_macs':0,
              'outer_macs':0,'label':label,'observations':[]}
    result['candidates'].append(record)
    for initial,data,identity in cases:
        budget = MacBudget(PLAN['inner_mac_cap'])
        model, proposals, receipt = apply_program(initial,
          (data['train']['B']['features'], data['train']['B']['targets']),
          (data['development']['B']['features'], data['development']['B']['targets']),
          program, budget, parameter_price=PLAN['parameter_price'])
        if any(m.parameters > 3*PLAN['width']+8 for _,m in proposals):
            raise ValueError('parameter cap')
        outer = MacBudget(10**9)
        losses, clean, digests = {}, {}, {}
        for task, row in data['fitness'].items():
            pred = predicted(model, task, row['features'], outer, kind='validation')
            if task in initial.tasks and not np.array_equal(predicted(initial,task,row['features'],outer,kind='validation'),pred):
                raise ValueError('old route changed')
            losses[task] = float(np.mean((pred-row['targets'])**2))
            clean[task] = float(np.mean((pred-row['clean_targets'])**2))
            digests[task] = sha(np.ascontiguousarray(pred.astype('<f8')).tobytes())
        record['observations'].append(dict(seed=identity['seed'],residual=identity['residual'],
           initial=initial.digest, fitted=model.digest, loss=losses, clean=clean, predictions=digests,
           charged=budget.used, evaluated=outer.used, proposals=[[name, value.digest] for name,value in proposals],
           shortcut=receipt['shared_shortcut'],selected=receipt['selected_organization'],
           train_residual=receipt['train_residual_mse'],extra_scalar_multiplies=receipt['scalar_multiplies_outside_dense_mac']))
        record['adaptation_macs'] += budget.used
        record['outer_macs'] += outer.used
    return record

def run(arm):
    if arm not in ('ordinary','repository'):
        raise ValueError('arm identity')
    start, cpu = time.monotonic_ns(),time.process_time_ns()
    result = dict(schema='hepta.independent.two_round_control.v1',arm=arm,
                  numpy=np.__version__,python=sys.version,source_commit='ba31fbf3e0e0f63bb123a686159cf2077d76e068',
                  initials=[],candidates=[],lineage=[],promoted=None,passed=False)
    try:
        selector = original_select() if arm=='repository' else None
        training = corpus('meta_training',result)
        baseline = evaluate(Program(),training,'train-0',result)
        history, lineage = [baseline],[baseline]
        for stage in (1,2):
            parent=Program(**lineage[-1]['program'])
            descendants = ordinary_children(parent,stage) if arm=='ordinary' else mutations(parent,stage)
            for candidate in descendants:
                history.append(evaluate(candidate,training,'train-'+str(len(history)),result))
            lineage.append(select_current(history,arm,selector))
        result['lineage'] = [r['digest'] for r in lineage]
        if len(history)!=12 or len({r['digest'] for r in history})!=12:
            raise ValueError('candidate identities')
        validation = corpus('meta_validation',result)
        valrows = [evaluate(Program(**row['program']),validation,'valid-'+str(i),result) for i,row in enumerate(lineage)]
        result['promoted'] = select_current(valrows,arm,selector)['digest']
        if len(result['initials'])!=32 or len(result['candidates'])!=15 or sum(len(r['observations']) for r in result['candidates'])!=240:
            raise ValueError('incomplete fitted cases')
        result['passed'] = True
    except BaseException:
        result['failure'] = traceback.format_exc(limit=12)
    result.update(wall_ns=time.monotonic_ns()-start,cpu_ns=time.process_time_ns()-cpu,
        maxrss_kib_linux=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    raw=json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    packed=gzip.compress(raw,compresslevel=9,mtime=0)
    if len(packed)>122880:
        raise ValueError('raw science artifact exceeds frozen collection budget')
    with (Path.cwd()/('finite-'+arm+'.json.gz')).open('xb') as stream:
        stream.write(packed)
    print(json.dumps(dict(arm=arm,passed=result['passed'],raw=len(raw),compressed=len(packed),digest=sha(packed)),sort_keys=True),flush=True)
    return 0 if result['passed'] else 2

if __name__=='__main__':
    sys.exit(run(sys.argv[1]))

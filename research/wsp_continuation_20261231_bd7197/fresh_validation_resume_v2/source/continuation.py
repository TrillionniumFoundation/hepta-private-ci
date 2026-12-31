"""Append only the admitted 64 missing rows, using all original scientific operators."""
import argparse
import copy
from datetime import datetime, timezone
import gzip
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from common import check_freeze, digest, durable_json, environment, EXECUTION_ID, ORIGINAL_FREEZE, MODULE, read_json


def main(freeze_path, freeze_sha, output):
    entered = time.monotonic()
    if sys.flags.optimize:
        raise RuntimeError('Assertions must remain enabled')
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (1006632960, 1006632960))
    for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        os.environ[k] = '1'
    f = check_freeze(freeze_path, freeze_sha)
    root, output = Path(f['original_root']), Path(output)
    output.mkdir(exist_ok=True)
    R = importlib.import_module(MODULE + '.run')
    A, C, tasks, model = R.A, R.C, R.tasks, R.model
    R.environment_gate(); R.check_deadline()
    source_identity = A.verify_source_freeze(ORIGINAL_FREEZE, root/'inputs/ADMISSION.json')
    source_fingerprint = C.fingerprint()
    fields = C.load_fields(root/'inputs/ADMISSION.json')
    schedules = C.load_schedule()
    if list(tasks.HELDOUT_SCENARIOS) != [tasks.Scenario(*x) for x in C.SCENARIOS]:
        raise ValueError('Original scenarios changed')
    prefix = (root/'inputs/PREFIX_1472.jsonl').read_bytes()
    if hashlib.sha256(prefix).hexdigest() != 'a8295272853f7eb65e5e97c36f4485f9e4d6a09279ccd8c0321a2da7bcbc2cfd':
        raise ValueError('Prefix bytes changed')
    rows = [json.loads(line) for line in prefix.splitlines()]
    if len(rows) != 1472:
        raise ValueError('Exactly 1472 retained rows required')
    for index, row in enumerate(rows):
        g, j = divmod(index, 256); pair, m = j//2, (1 if j%2==0 else -1)
        seed = schedules[g][pair]
        if (row['scenario'],row['scenario_index'],row['pair'],row['seed'],row['mirror'],row['row_id']) != (C.SCENARIOS[g][0],g,pair,seed,m,2*seed+int(m==-1)):
            raise ValueError('Retained original row identity changed')
    cells = model.CLOCK.load_cells()
    old = read_json(root/'inputs/FROZEN_RESULTS.json')
    bindings = {k:dict(model_id=v.identity,core_id=v.core_id,runtime=v.runtime) for k,v in cells.items()}
    if bindings != old['core_binding'] or source_fingerprint != old['source_sha256']:
        raise ValueError('Core or source identity changed')
    panel = output/'unique_panel'; panel.mkdir(exist_ok=False)
    admitted, admission_identity = A.snapshot_admission(root/'inputs/ADMISSION.json', panel/'inputs')
    (panel/'SOURCE_FREEZE.json').write_bytes((A.HERE/'SOURCE_FREEZE.json').read_bytes())
    (panel/'COLD_INPUTS.npy').write_bytes((root/'inputs/COLD_INPUTS.npy').read_bytes())
    meter = R.ledger()
    physical = dict(schema='hepta.fresh-continuation-main-actual.bd7197.v2', execution_id=EXECUTION_ID,
        status='running', utc=datetime.now(timezone.utc).isoformat(), adapter_freeze_sha256=freeze_sha,
        original_source_freeze_sha256=ORIGINAL_FREEZE, source_identity=source_identity, source_sha256=source_fingerprint,
        admission_identity=admission_identity, core_binding=bindings, environment=environment(),
        reused_rows=1472,completed_histories=0,input_generation_attempts=0,inputs_generated=0,
        scheduled_pair_batches=0,outside_frozen_schedule_seed_identities=0,ledger=meter,
        main_source_entrypoint='original run.predict; original tasks.episode; original contract.summarize',
        original_failed_execution_preserved=True,field_selection=False,new_candidate_materializations=0,
        optimizer_calls=0,lp_calls=0,calibration_calls=0,production_writes=0,
        entry_monotonic=entered,deadline_monotonic=float(os.environ['HCSN_OUTER_DEADLINE_MONOTONIC']))
    durable_json(output/'MAIN_ACTUAL.json', physical)
    try:
        scenario = tasks.Scenario(*C.SCENARIOS[5])
        with (output/'SUFFIX_64.jsonl').open('xb') as suffix, gzip.open(panel/'EPISODES.jsonl.gz','xb') as stream, (output/'SUFFIX_EVENTS.jsonl').open('x') as events:
            stream.write(prefix)  # No decoding/re-encoding of any original prefix line.
            for pair in range(96,128):
                physical['scheduled_pair_batches'] += 1
                seed = schedules[5][pair]
                for mirror in (1,-1):
                    R.check_deadline()
                    physical['active_row'] = dict(scenario=scenario.name,scenario_index=5,pair=pair,seed=seed,mirror=mirror)
                    physical['input_generation_attempts'] += 1
                    inputs, truth = tasks.episode(scenario,seed,mirror)
                    physical['inputs_generated'] += 1
                    events.write(json.dumps(dict(event='history_started',**physical['active_row'],input_sha256=tasks.input_hash(inputs)),separators=(',',':'))+'\n')
                    events.flush(); os.fsync(events.fileno())
                    predicted = R.predict(inputs,cells,fields,meter,True)
                    predicted['scores']['known_process_bayes'] = tasks.known_process_score(inputs[:,0],scenario)
                    record = dict(scenario=scenario.name,scenario_index=5,pair=pair,seed=seed,
                        mirror=mirror,row_id=2*seed+int(mirror==-1),label=int(truth[-1]),
                        observations=''.join('+' if x>0 else '-' for x in inputs[:,0]),
                        latent_evaluation_path=''.join('+' if x>0 else '-' for x in truth),
                        observation_input_f64le_sha256=tasks.input_hash(inputs),
                        distractor_f64le_sha256=tasks.input_hash(inputs[:,1:]),**predicted)
                    line = (json.dumps(record,separators=(',',':'),allow_nan=False)+'\n').encode()
                    suffix.write(line); stream.write(line); rows.append(record)
                    physical['completed_histories'] += 1; physical['active_row'] = None
                suffix.flush(); os.fsync(suffix.fileno()); stream.flush()
                durable_json(output/'MAIN_ACTUAL.json', physical)
        assert physical['completed_histories'] == physical['input_generation_attempts'] == physical['inputs_generated'] == 64
        assert meter['core_call_attempts'] == meter['core_calls_completed'] == 12544
        assert meter['bayes_forecast_attempts'] == meter['bayes_update_attempts'] == meter['bayes_updates_completed'] == 6144
        assert meter['hypothesis_updates_completed'] == 73728
        assert len(rows) == 1536
        with gzip.open(panel/'EPISODES.jsonl.gz','rb') as stream:
            if stream.read(len(prefix)) != prefix:
                raise ValueError('Final decompressed prefix changed')
            rest = stream.read()
        if rest != (output/'SUFFIX_64.jsonl').read_bytes() or len(rest.splitlines()) != 64:
            raise ValueError('Final suffix bytes changed')
        # The first five complete family summaries were already written by the original run.
        projection = copy.deepcopy(old)
        if set(projection['summaries']) != {s[0] for s in C.SCENARIOS[:5]}:
            raise ValueError('Original first-five-family summary inventory changed')
        projection['summaries'][scenario.name] = C.summarize(rows[1280:],5)
        projection['task_admission'] = {}
        for r in ('hcsn','ewma'):
            key = C.PRIMARY[r]+'__vs__'+C.PARENTS[r]
            changes = {name:s['comparisons'][key]['mean_accuracy_change'] for name,s in projection['summaries'].items()}
            gates = {name:C.gate_pass(name,s['comparisons'][key]) for name,s in projection['summaries'].items()}
            projection['task_admission'][r] = dict(changes=changes,gates=gates,finite_panel_budget_pass=all(gates.values()),
                equal_family_weighted_change=sum(changes.values())/6,deployment_adopted=False,population_noninferiority_claimed=False)
        logical_ledger = {k:(None if k.endswith('_seconds') else v) for k,v in R.ledger().items()}
        logical_ledger.update(core_call_attempts=251904,core_calls_completed=251904,bayes_forecast_attempts=122880,
            bayes_update_attempts=122880,bayes_updates_completed=122880,hypothesis_updates_completed=1474560)
        projection.update(execution_id=EXECUTION_ID+'-logical-unique-panel',status='completed',completed_episodes=1536,
            seed_pairs_started=768,input_generation_attempts=1536,inputs_generated=1536,ledger=logical_ledger,active_row=None,
            source_unchanged=C.fingerprint()==source_fingerprint,
            field_unchanged=A.load_admission(admitted)[2]==admission_identity,
            freeze_unchanged=digest(A.HERE/'SOURCE_FREEZE.json')==ORIGINAL_FREEZE,
            record_kind='LOGICAL_UNIQUE_PANEL_PROJECTION_NOT_PHYSICAL_EXECUTION_RECEIPT',
            projection_schema='hepta.logical-unique-panel.bd7197.v2',physical_execution_id=EXECUTION_ID,
            original_failed_science_execution_id=old['execution_id'],
            original_failed_result_sha256=digest(root/'inputs/FROZEN_RESULTS.json'),
            original_failed_execution_sha256=digest(root/'inputs/FROZEN_EXECUTION_IDENTITY.json'),
            prefix_sha256=digest(root/'inputs/PREFIX_1472.jsonl'),suffix_sha256=digest(output/'SUFFIX_64.jsonl'),
            adapter_freeze_sha256=freeze_sha,elapsed_seconds=None,maximum_rss_bytes=None,
            ledger_semantics='Unique panel counts only; null timing fields are not physical measurements.',
            legacy_cold_stage_pending_semantics='Original checker compatibility field; physical cold status is recorded only by the continuation owner.')
        projection['scenarios'].append(dict(name=scenario.name,seed_start=C.SEED_BASE+500000,pairs=C.PAIRS,
            length=scenario.length,reliability=scenario.reliability,hazard=scenario.hazard,switches=list(scenario.switches),weight=1/6))
        assert projection['source_unchanged'] and projection['field_unchanged'] and projection['freeze_unchanged']
        first = rows[0]
        expected_cold = {k:first[k] for k in ('features','joint')}
        expected_cold['scores'] = {k:v for k,v in first['scores'].items() if k in C.cold_score_names()}
        expected_cold['core_calls'] = 130
        durable_json(panel/'COLD_EXPECTED.json',expected_cold,exclusive=True)
        durable_json(panel/'RESULTS.json',projection,exclusive=True)
        physical.update(status='completed',prefix_sha256=digest(root/'inputs/PREFIX_1472.jsonl'),suffix_sha256=digest(output/'SUFFIX_64.jsonl'),
            unique_panel_result_sha256=digest(panel/'RESULTS.json'),unique_panel_episodes_sha256=digest(panel/'EPISODES.jsonl.gz'),
            additional_bootstrap_invocations=1,first_five_summaries_reused_exactly=True,
            source_unchanged=C.fingerprint()==source_fingerprint)
    except BaseException as error:
        physical.update(status='failed',error=type(error).__name__+': '+str(error))
        raise
    finally:
        physical['elapsed_since_leaf_entry_seconds'] = time.monotonic()-entered
        physical['maximum_rss_bytes'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        durable_json(output/'MAIN_ACTUAL.json',physical)
        print(json.dumps(dict(status=physical['status'],completed_histories=physical['completed_histories'],actual_core_calls=physical['ledger']['core_calls_completed'])),flush=True)


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    for name in ('freeze','freeze-sha256','output'): ap.add_argument('--'+name,required=True)
    a=ap.parse_args(); main(a.freeze,a.freeze_sha256,a.output)

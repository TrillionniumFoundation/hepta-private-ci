"""Measure the already-frozen experiment; reject any changed candidate identity."""
from pathlib import Path
import contextlib
import datetime
import hashlib
import io
import json
import shutil
import time

import pen_edit_experiment as experiment


def main():
    original = experiment.ROOT
    replay = original/'timing_replay'
    replay.mkdir(exist_ok=True)
    for name in ('EXPERIMENT_PLAN.md','features.npz'):
        shutil.copyfile(original/name,replay/name)
    previous = json.loads((original/'candidate_seal.json').read_text())
    expected = {x['name']:x['sha256'] for x in previous['candidates']}
    calls = []

    def measured(name, function):
        def call(*args, **kwargs):
            start=time.perf_counter()
            result=function(*args, **kwargs)
            record={'function':name,'elapsed_seconds':time.perf_counter()-start}
            if name in ('ridge','gradient'):
                record['training_rows']=len(args[0]);record['alpha']=float(args[2])
                if name=='gradient':record['objective']=args[3]
            elif name in ('metrics','paired','forward'):
                record['rows']=len(args[0])
            calls.append(record)
            return result
        return call

    for name in ('ridge','gradient','metrics','paired','forward','data'):
        setattr(experiment,name,measured(name,getattr(experiment,name)))
    experiment.ROOT=replay
    wall_started=datetime.datetime.now(datetime.timezone.utc).isoformat()
    start=time.perf_counter()
    with contextlib.redirect_stdout(io.StringIO()) as log:
        experiment.main()
    total=time.perf_counter()-start
    (replay/'stdout.txt').write_text(log.getvalue())
    actual_seal=json.loads((replay/'candidate_seal.json').read_text())
    actual={x['name']:x['sha256'] for x in actual_seal['candidates']}
    assert actual==expected, 'Fixed-candidate replay changed identity; timing is not comparable.'
    phases={name:sum(x['elapsed_seconds'] for x in calls if x['function']==name)
            for name in ('data','ridge','gradient','forward','metrics','paired')}
    result={'kind':'unchanged_fixed_candidate_timing_replay',
            'started_utc':wall_started,'ended_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'plan_sha256':hashlib.sha256((original/'EXPERIMENT_PLAN.md').read_bytes()).hexdigest(),
            'original_plan_mtime_ns':(original/'EXPERIMENT_PLAN.md').stat().st_mtime_ns,
            'original_candidate_seal_sha256':hashlib.sha256((original/'candidate_seal.json').read_bytes()).hexdigest(),
            'same_all_candidate_sha256':True,'full_experiment_seconds':total,
            'phases_seconds':phases,'calls':calls,
            'original_physical_feature_and_packet_seconds':json.loads((original/'probe_result.json').read_text())['feature_seconds'],
            'external_download_or_human_reasoning_time_included':False,
            'semantics':'One complete replay includes all fixed HPO, fitting, candidate serialization, full test forward, metrics and paired bootstrap. No candidate or hyperparameter changes.'}
    (original/'timing_results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='calls'},indent=2))


if __name__=='__main__':main()

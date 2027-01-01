"""Dedicated public transport for one frozen exact-Fraction qualification.

Only this fresh OS driver sets resource limits or becomes a subreaper. All
scientific artifact reads wait for the unchanged helper's ECHILD stop proof.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import zipfile

FREEZE = '62b08e951819497f1cfbd408e394323223f7f83e15bdc0179d3326a8d5a52895'
SUPERVISOR = 'ff8dcce924dcb68d73e586d6c1f66b09059407e494f6e37f8f8a95b8fb81d403'
PUBLIC_RESULTS = ('QUALIFICATION.json','CASES.partial.jsonl','FAILED.json')

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw),sha256=digest(raw))

def write_json(path, value):
    with Path(path).open('x',encoding='utf-8') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False)
        stream.write('\n')

def archive(path, members):
    with zipfile.ZipFile(path,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as bundle:
        for source,name in sorted(members,key=lambda item:item[1]):
            if source.is_symlink() or not source.is_file():
                raise ValueError('archive member must be an owned regular file')
            bundle.write(source,name)
    with zipfile.ZipFile(path) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('public archive CRC failure')
    if path.stat().st_size > 4*1024*1024:
        raise ValueError('public artifact exceeds 4 MiB; original retained without rerun')
    return identity(path)

def run(packet_path, output_root):
    began = time.perf_counter()
    os.umask(0o077)
    if output_root.resolve(strict=True) != Path.cwd().resolve():
        raise ValueError('driver must start in the declared unique output directory')
    if packet_path.is_symlink() or packet_path.stat().st_size > 1048576:
        raise ValueError('bounded regular transport packet required')
    packet_raw = packet_path.read_bytes()
    packet = json.loads(packet_raw)
    if packet['schema'] != 'hepta.progress-tail-public-transport.v1':
        raise ValueError('public transport schema')
    work = output_root/'progress_tail_ca8ebade3ce1_work_v1'
    work.mkdir(exist_ok=False)
    source,logs = work/'source',work/'logs'
    source.mkdir();logs.mkdir()
    before = {}
    for item in packet['files']:
        rel = Path(item['path'])
        if rel.is_absolute() or '..' in rel.parts or str(rel) in before:
            raise ValueError('public source path')
        raw = item['text'].encode()
        expected = dict(bytes=item['bytes'],sha256=item['sha256'])
        if dict(bytes=len(raw),sha256=digest(raw)) != expected:
            raise ValueError('public source bytes differ from packet')
        path = source/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
        before[str(rel)] = expected
    if before['SOURCE_FREEZE.json']['sha256'] != FREEZE:
        raise ValueError('reviewed scientific freeze differs')
    frozen = json.loads((source/'SOURCE_FREEZE.json').read_bytes())
    if (frozen['schema'] != 'hepta.progress-tail-source-freeze.v1' or
            len(frozen['files']) != 8 or frozen['expected_cases'] != 51 or
            frozen['scientific_module'] != 'qualify_reduction' or
            {name:before[name] for name in frozen['files']} != frozen['files']):
        raise ValueError('fixed eight-source, fifty-one-case declaration')
    if before['SUPERVISOR.py']['sha256'] != SUPERVISOR:
        raise ValueError('qualified supervisor differs')
    if len(before) != 11 or before['RUN_FREEZE.json'] != packet['run_freeze_identity']:
        raise ValueError('exact scientific/transport input set')
    run_frozen = json.loads((source/'RUN_FREEZE.json').read_bytes())
    if (run_frozen['schema'] != 'hepta.progress-tail-run-freeze.v1' or
            run_frozen['inputs'] != {k:v for k,v in before.items() if k!='RUN_FREEZE.json'} or
            run_frozen['transport_driver'] != identity(Path(__file__)) or
            run_frozen['public_result_paths'] != list(PUBLIC_RESULTS) or
            run_frozen['external_tree_seconds'] != 25 or run_frozen['per_process_as_bytes'] != 134217728 or
            run_frozen['internal_seconds'] != 15 or run_frozen['maximum_affinity_cpus'] != 1):
        raise ValueError('frozen invocation or resource declaration differs')
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
    public = work/'public'
    bootstrap = ("import runpy,sys;sys.path.insert(0,sys.argv.pop(1));"
                 "runpy.run_module('qualify_reduction',run_name='__main__')")
    argv = [sys.executable,'-I','-S','-B','-c',bootstrap,str(source),'--output',str(public)]
    command = dict(schema='hepta.completion-supervisor-command.v1',argv=argv,deadline_seconds=25,
                   stdout=str(logs/'science.stdout.log'),stderr=str(logs/'science.stderr.log'))
    write_json(work/'SUPERVISOR_COMMAND.json',command)
    spec = importlib.util.spec_from_file_location('qualified_subreaper',source/'SUPERVISOR.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    supervision = helper.supervise(command)
    write_json(work/'SUPERVISOR_RECEIPT.json',supervision)
    if not supervision['complete_tree_quiescent']:
        print(json.dumps(dict(passed=False,complete_tree_quiescent=False,
                              artifact_collection_attempted=False)),flush=True)
        return 2
    for signum in (signal.SIGTERM,signal.SIGINT):
        signal.signal(signum,signal.SIG_DFL)
    after = {name:identity(source/name) for name in before}
    unchanged = before == after
    report,report_error,partial,partial_error = None,None,[],None
    report_path,partial_path = public/'QUALIFICATION.json',public/'CASES.partial.jsonl'
    if report_path.is_file():
        try:
            if report_path.stat().st_size > 4*1024*1024:
                raise ValueError('bounded public qualification report')
            report = json.loads(report_path.read_bytes())
            if not isinstance(report,dict):
                raise ValueError('qualification report must be an object')
        except (OSError,UnicodeError,ValueError) as error:
            report = None
            report_error = dict(type=type(error).__name__,message=str(error)[:1024])
    if partial_path.is_file():
        try:
            if partial_path.stat().st_size > 4*1024*1024:
                raise ValueError('bounded public partial report')
            partial = [json.loads(line) for line in partial_path.read_text().splitlines()]
        except (OSError,UnicodeError,ValueError) as error:
            partial_error = dict(type=type(error).__name__,message=str(error)[:1024])
    qualification_passed = bool(report and report.get('passed') is True and
        report.get('expected_cases') == 51 and len(report.get('cases',[])) == 51 and
        report.get('exact_positive_comparisons') == 48 and partial == report['cases'] and
        partial_error is None and all(row['passed'] for row in report['cases']))
    passed = supervision['passed'] and qualification_passed and unchanged
    receipt = dict(schema='hepta.progress-tail-public-execution.v1',passed=passed,
        source_before=before,source_after=after,source_unchanged=unchanged,
        source_freeze_sha256=FREEZE,run_freeze_identity=packet['run_freeze_identity'],
        packet_sha256=digest(packet_raw),transport_driver=identity(Path(__file__)),scientific_argv=argv,
        scientific_exit_code=supervision['scientific_exit_code'],scientific_timeout=supervision['scientific_timeout'],
        complete_tree_quiescent=True,qualification_passed=qualification_passed,
        qualification_read_error=report_error,partial_read_error=partial_error,partial_record_count=len(partial),
        partial_equals_final=bool(report and partial==report.get('cases')),scientific_seconds=supervision['scientific_seconds'],
        elapsed_before_archives_seconds=time.perf_counter()-began,affinity=sorted(os.sched_getaffinity(0)),
        per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
        transport_driver_max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        whole_tree_memory_enforcement='not claimed by this transport',python=sys.version,
        model_calls=0,native_calls=0,training_updates=0,scientific_reexecution=False,
        artifacts_collected_after_confirmed_process_tree_quiescence=True)
    write_json(work/'RUN_RECEIPT.json',receipt)
    members = [(source/name,'sources/'+name) for name in before]
    members += [(work/name,name) for name in ('RUN_RECEIPT.json','SUPERVISOR_COMMAND.json','SUPERVISOR_RECEIPT.json')]
    members.append((Path(__file__),'transport/TRANSPORT_DRIVER.py'))
    for name in PUBLIC_RESULTS:
        path = public/name
        if path.exists():
            members.append((path,'results/'+name))
    for name in ('science.stdout.log','science.stderr.log'):
        path = logs/name
        if path.exists():
            members.append((path,'logs/'+name))
    target = output_root/'progress_tail_public_results.zip'
    artifacts = {target.name:dict(archive(target,members),is_private=False)}
    bundle = dict(schema='hepta.progress-tail-public-artifacts.v1',scientific_passed=bool(passed),
        artifacts=artifacts,complete_tree_quiescent=True,private_inputs=False,private_fixtures=False,
        public_source_only=True,scientific_reexecution=False,
        elapsed_until_final_receipt_seconds=time.perf_counter()-began)
    write_json(output_root/'bundle_receipt.json',bundle)
    print(json.dumps(dict(passed=bool(passed),records=len(partial),complete_tree_quiescent=True,
                          artifacts=artifacts)),flush=True)
    return 0 if passed else 1

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--packet',required=True)
    parser.add_argument('--output-root',required=True)
    args=parser.parse_args()
    raise SystemExit(run(Path(args.packet),Path(args.output_root)))

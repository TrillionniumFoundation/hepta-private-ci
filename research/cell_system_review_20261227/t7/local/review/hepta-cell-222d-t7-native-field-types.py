#!/usr/bin/env python3
"""Supplemental read-only native journal type check; no model or native calls."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import signal
import tarfile
import time


def strict_integer(value):
    return type(value) is int and -(1<<63)<=value<(1<<63)


def timeout(signum,frame):
    raise RuntimeError('Supplemental type-check time limit')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    if args.output.exists() or args.output.is_symlink():
        raise ValueError('Refuse to overwrite a previous report')
    start_cpu=time.process_time();start_wall=time.monotonic()
    record={'schema':'hepta.t7.native-journal-strict-types.v1','status':'incomplete',
            'limits':{'cpu_seconds':5,'wall_seconds':10,'maximum_events':13824},
            'scientific_model_evaluations':0,'new_worlds':0,'native_calls':0,
            'checker_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'scope':'Types of saved native journal fields; costs separate from original study and main verifier.'}
    anomalies=[];fields=0
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(10)
    resource.setrlimit(resource.RLIMIT_CPU,(4,5))
    try:
        assert strict_integer(1) and strict_integer(-1) and strict_integer(0)
        assert not any(strict_integer(value) for value in [True,False,1.0,'1',None,1<<63,-(1<<63)-1])
        record['fixed_bool_and_range_negative_checks']=True
        if args.artifact.stat().st_size>67108864:raise ValueError('Artifact size cap')
        before=hashlib.sha256(args.artifact.read_bytes()).hexdigest();record['artifact_sha256']=before
        with tarfile.open(args.artifact,mode='r:gz') as archive:
            members=archive.getmembers()
            if len(members)>64 or sum(member.size for member in members)>134217728:
                raise ValueError('Archive cap')
            matches=[member for member in members if member.name=='results/NATIVE_CALLS.jsonl']
            if len(matches)!=1 or not matches[0].isfile() or matches[0].size>33554432:
                raise ValueError('Unique regular bounded native journal required')
            journal=archive.extractfile(matches[0]).read()
        events=journal.splitlines()
        if len(events)>13824:raise ValueError('Native event cap')
        for index,line in enumerate(events):
            event=json.loads(line)
            names=['sequence','monotonic_ns']
            if event.get('phase')=='intent':names.append('expected')
            elif event.get('phase')=='returned':names.append('value')
            else:raise ValueError('Unknown native event phase')
            for name in names:
                fields+=1
                if not strict_integer(event.get(name)):
                    anomalies.append({'event_index':index,'field':name,'actual_type':type(event.get(name)).__name__})
            if event['phase']=='intent':
                arguments=event.get('arguments')
                if not isinstance(arguments,list) or len(arguments)!=6:raise ValueError('Six integer native arguments required')
                for coordinate,value in enumerate(arguments):
                    fields+=1
                    if not strict_integer(value):
                        anomalies.append({'event_index':index,'field':'arguments/'+str(coordinate),'actual_type':type(value).__name__})
        if hashlib.sha256(args.artifact.read_bytes()).hexdigest()!=before:raise ValueError('Artifact changed during type check')
        record.update({'status':'passed' if not anomalies else 'failed','events':len(events),
                       'strict_integer_fields':fields,'journal_sha256':hashlib.sha256(journal).hexdigest(),
                       'original_artifact_unchanged':True})
    except BaseException as exc:
        record.update({'status':'failed','failure':{'type':type(exc).__name__,'message':str(exc)}})
    finally:
        signal.alarm(0)
        record.update({'anomalies':anomalies,'cpu_seconds':time.process_time()-start_cpu,
                       'wall_seconds':time.monotonic()-start_wall})
        with args.output.open('x') as stream:
            json.dump(record,stream,sort_keys=True,indent=2,allow_nan=False);stream.write('\n')
        print(json.dumps(record,sort_keys=True))
    return 0 if record['status']=='passed' else 2


if __name__=='__main__':
    raise SystemExit(main())

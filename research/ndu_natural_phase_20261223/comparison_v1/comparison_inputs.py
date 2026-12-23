"""Immutable comparison inputs and prospective request identities; stdlib only."""
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat

ARMS = ('plain','phase_fixed','phase_trainable')
READER_SHA = 'b86afcde5c42a76e519301ecbeb2fc80dcb0b43551a4390d65de9bd967e75665'
CORE_SHA = 'cae065951c9e915448a5077bee0fd6491c6d45ccbf73d6da6e1ddb9327d55a64'
BANK_SHA = 'c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc'
BANK_IDENTITY = 'ae5eff9d3f0be8ec807b51943249938aaedfa6fce66a9c6dd457efb808bfdc3b'
SOURCES = {'comparison_inputs.py','comparison_artifacts.py','compare.py','PROTOCOL.json'}
REQUEST_FIELDS = {'request_id','job_id'}
DISPATCH_MAPPING = {'record':'terminal_record','pointer':'/dispatched_at',
                    'encoding':'unix-seconds-json-number'}
TERMINAL_FIELDS = {'job_id','payload_sha256','endpoint','kernel_id','session_id','state',
                   'exit_code','execution_stopped','process_group_alive'}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode('utf-8')


def parse(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,'Duplicate original JSON field')
            result[key]=value
        return result
    def number(token):
        value=float(token)
        need(math.isfinite(value),'Finite original JSON number')
        return value
    def invalid(_token):
        raise ValueError('Nonfinite original JSON constant')
    return json.loads(raw,object_pairs_hook=pairs,parse_float=number,parse_constant=invalid)


def stamp(info):
    return tuple(getattr(info,key) for key in ('st_dev','st_ino','st_mode','st_nlink','st_size','st_mtime_ns','st_ctime_ns'))


class Inputs:
    def __init__(self):
        self.files={}

    def descriptor(self, path, expected_sha256, cap):
        path=Path(path).absolute()
        need(path.resolve()==path and digest(expected_sha256),'Canonical immutable input path and fixed SHA256')
        info=path.lstat()
        need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and 0<info.st_size<=cap,
             'Bounded regular single-link original input')
        item=dict(path=str(path),bytes=info.st_size,sha256=expected_sha256)
        prior=self.files.setdefault(str(path),dict(item=item,stamp=stamp(info),hash_checked=False))
        need(prior['item']==item and prior['stamp']==stamp(info),'Stable identity for every reused input')
        return item

    def path(self, item, cap):
        need(type(item) is dict and set(item)=={'path','bytes','sha256'}
             and type(item['bytes']) is int,'Exact externally fixed original-file descriptor')
        actual=self.descriptor(item['path'],item['sha256'],cap)
        need(actual==item,'Original file byte length matches the external receipt')
        return Path(actual['path'])

    def read(self, item, cap):
        path=self.path(item,cap)
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,'rb') as stream:
            before=stamp(os.fstat(stream.fileno()))
            need(before==self.files[str(path)]['stamp'],'Opened input is the bound original')
            raw=stream.read(cap+1)
            need(len(raw)==item['bytes'] and sha(raw)==item['sha256']
                 and stamp(os.fstat(stream.fileno()))==before,'Complete immutable input words')
        need(stamp(path.lstat())==before,'Original input path unchanged during read')
        self.files[str(path)]['hash_checked']=True
        return raw

    def json(self, item, cap):
        return parse(self.read(item,cap))

    def mark_archive_checked(self, item):
        row=self.files[item['path']]
        need(row['item']==item,'Closed archive identity belongs to the same input')
        row['hash_checked']=True

    def postcheck(self):
        for name,row in self.files.items():
            need(row['hash_checked'] and stamp(Path(name).lstat())==row['stamp'],
                 'Every input was fully hashed and remains unchanged after comparison')


def utc(value):
    need(type(value) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z',value)
         is not None,'Recorded UTC timestamp')
    result=datetime.fromisoformat(value[:-1]+'+00:00')
    need(result.tzinfo==timezone.utc,'Explicit recorded UTC offset')
    return result


def utc_seconds(value):
    elapsed=utc(value)-datetime(1970,1,1,tzinfo=timezone.utc)
    return Fraction(elapsed.days*86400+elapsed.seconds)+Fraction(elapsed.microseconds,1000000)


def dispatch_seconds(value):
    need(type(value) in (int,float) and (type(value) is int or math.isfinite(value)),
         'Original dispatch is a finite JSON numeric Unix-seconds value, not a bool or string')
    return Fraction(value)


def fraction_words(value):
    return [str(value.numerator),str(value.denominator)]


def pointer(value, address):
    need(type(address) is str and address.startswith('/') and len(address)<=512,
         'Prospectively frozen bounded JSON pointer')
    for token in address[1:].split('/'):
        need(re.fullmatch(r'(?:[^~]|~[01])*',token) is not None,'Canonical JSON pointer escape')
        token=token.replace('~1','/').replace('~0','~')
        if type(value) is dict:
            value=value[token]
        elif type(value) is list:
            need(re.fullmatch('0|[1-9][0-9]*',token) is not None,'Exact original JSON list index')
            value=value[int(token)]
        else:
            raise ValueError('Frozen JSON pointer does not reach an original record field')
    return value


def validate_freeze(value, protocol_sha):
    fields={'schema','status','protocol_sha256','reader_manifest_sha256','core_snapshot_sha256',
        'bank_manifest_sha256','whole_bank_identity_sha256','declaration','pilot','arms'}
    need(type(value) is dict and set(value)==fields
         and value['schema']=='natural-phase-three-arm-request-freeze-v2'
         and value['status']=='frozen-before-three-training-dispatches'
         and value['protocol_sha256']==protocol_sha and value['reader_manifest_sha256']==READER_SHA
         and value['core_snapshot_sha256']==CORE_SHA and value['bank_manifest_sha256']==BANK_SHA
         and value['whole_bank_identity_sha256']==BANK_IDENTITY,'Exact prospective comparison/source/data contract')
    declaration=value['declaration']
    need(set(declaration)=={'recorded_utc','all_three_requests_unexecuted','natural_evaluation_results_unseen',
         'no_result_based_request_adaptation'} and declaration['all_three_requests_unexecuted'] is True
         and declaration['natural_evaluation_results_unseen'] is True
         and declaration['no_result_based_request_adaptation'] is True,'Prospective pre-dispatch declaration')
    utc(declaration['recorded_utc'])
    pilot=value['pilot']
    need(set(pilot)=={'audit_sha256','artifact_sha256','initial_base_sha256','initial_phase_sha256'}
         and all(digest(v) for v in pilot.values()),'Frozen passed-pilot evidence and initialization seals')
    need(set(value['arms'])==set(ARMS),'All three exact requests present before any dispatch')
    seen=set()
    expected={'request_id','config_sha256','build_receipt_sha256','entry_sha256','core_manifest_sha256',
        'private_input_manifest_sha256','bank_transport_sha256','qualified_environment_sha256',
        'expected_initial_sha256','expected_base_sha256','runtime_pointer_maps'}
    for arm in ARMS:
        plan=value['arms'][arm]
        need(type(plan) is dict and set(plan)==expected and type(plan['request_id']) is str
             and re.fullmatch(r'[A-Za-z0-9_.:-]{1,192}',plan['request_id']) is not None
             and plan['request_id'] not in seen,'Unique fixed request and complete prospective bindings')
        seen.add(plan['request_id'])
        need(all(digest(plan[key]) for key in expected-{'request_id','runtime_pointer_maps'}),
             'All source/config/input identities fixed before dispatch')
        initial=pilot['initial_base_sha256'] if arm=='plain' else pilot['initial_phase_sha256']
        need(plan['expected_initial_sha256']==initial
             and plan['expected_base_sha256']==pilot['initial_base_sha256'],'All requests use the same pilot-sealed initialization')
        maps=plan['runtime_pointer_maps']
        need(set(maps)=={'request','dispatch','terminal'} and set(maps['request'])==REQUEST_FIELDS
             and set(maps['terminal'])==TERMINAL_FIELDS and maps['dispatch']==DISPATCH_MAPPING,
             'Frozen request/terminal pointers and explicit native Unix dispatch mapping')
        need(all(type(p) is str and p.startswith('/') and len(p)<=512
                 for name in ('request','terminal') for p in maps[name].values()),
             'Bounded predeclared runtime field pointers')
    for key in ('core_manifest_sha256','bank_transport_sha256','qualified_environment_sha256'):
        need(len({value['arms'][arm][key] for arm in ARMS})==1,'Identical scientific environment and original bank across arms')
    return value


def validate_results(value, freeze_sha):
    need(type(value) is dict and set(value)=={'schema','request_freeze_sha256','pilot_audit','arms'}
         and value['schema']=='natural-phase-three-arm-completed-inputs-v1'
         and value['request_freeze_sha256']==freeze_sha and set(value['arms'])==set(ARMS),
         'Complete externally fixed three-arm result receipt')
    required={'audit','archive','config','build_receipt','request_record','terminal_record'}
    need(all(type(row) is dict and set(row)==required for row in value['arms'].values()),
         'Original audit/archive/config/build/request/terminal records for every arm')
    need(len({value['arms'][arm]['archive']['sha256'] for arm in ARMS})==3
         and len({value['arms'][arm]['audit']['sha256'] for arm in ARMS})==3,
         'No duplicated arm archive or independent audit is substituted for another arm')
    return value


def runtime_binding(inputs, original, plan, freeze_time, identity):
    need(type(identity) is dict and set(identity)=={'job_id','payload_sha256','endpoint','kernel_id','session_id'}
         and all(type(v) is str and 0<len(v)<=256 for v in identity.values())
         and digest(identity['payload_sha256']),'Exact recorded native runtime identity')
    request=inputs.json(original['request_record'],2*1024**2)
    terminal=inputs.json(original['terminal_record'],2*1024**2)
    maps=plan['runtime_pointer_maps']
    need(maps['dispatch']==DISPATCH_MAPPING,'Dispatch comes directly from the original native status')
    req={key:pointer(request,path) for key,path in maps['request'].items()}
    end={key:pointer(terminal,path) for key,path in maps['terminal'].items()}
    recorded_dispatch=pointer(terminal,maps['dispatch']['pointer'])
    dispatched=dispatch_seconds(recorded_dispatch)
    frozen=utc_seconds(freeze_time)
    need(req['request_id']==plan['request_id'] and req['job_id']==identity['job_id']
         and dispatched>=frozen,'Frozen request binds the recorded native job after the freeze')
    need({key:end[key] for key in identity}==identity and end['state']=='succeeded'
         and type(end['exit_code']) is int and end['exit_code']==0
         and end['execution_stopped'] is True and end['process_group_alive'] is False,
         'Complete stopped successful native job matches the original scientific record')
    return dict(request_id=plan['request_id'],native_identity=identity,
        recorded_dispatch_unix_seconds=recorded_dispatch,
        recorded_dispatch_seconds_exact_ratio=fraction_words(dispatched),
        recorded_freeze_seconds_exact_ratio=fraction_words(frozen),
        dispatch_mapping=dict(DISPATCH_MAPPING),
        dispatch_number_scope='Exact Fraction of the parsed finite JSON int or binary64 float; no derived UTC string or additional rounding.',
        request_record_sha256=original['request_record']['sha256'],terminal_record_sha256=original['terminal_record']['sha256'],
        absence_of_unrecorded_earlier_evaluation_independently_proven=False)

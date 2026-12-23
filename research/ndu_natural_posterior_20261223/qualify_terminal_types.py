"""Focused deep-immutable terminal checks; no posterior/codec/ML rerun."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import io
import json
from pathlib import Path
import platform
import sys
import time
import zipfile

from qualification_io import Output
from posterior_sources import typed,read,core_postcheck,CORE_ROOT,CORE_IDENTITIES
from posterior_types import ProjectedTerminal

ROOT=Path(__file__).resolve().parent
PRIOR_SOURCE='3be34934c5aa1a481b2e26a075fad91c24fd6a8e001407808a244beadaef9128'
PRIOR_ARCHIVE='5db8ea06373c6994a9ab60a34a8bbef4a73371bc10b1da546e0046cf7e6a3b4f'


def rejected(function):
    try:
        function()
    except ValueError:
        return
    raise AssertionError('Malformed immutable terminal must fail the explicit value guard')


def checks(output,archive,rows):
    def passed(name):
        rows.append(dict(case=name,passed=True))
    raw=read(archive,1<<20)
    typed.need(typed.sha(raw)==PRIOR_ARCHIVE,'Exact preserved first synthetic originals, not natural outputs')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        typed.need(z.testzip() is None,'Original synthetic ZIP CRC')
        q=json.loads(z.read('artifacts/QUALIFICATION.json'))
        typed.need(q['passed'] is True and q['checks_completed']==15
                   and q['source_manifest_sha256']==PRIOR_SOURCE,'First qualification identity and scope')
        body=z.read('artifacts/posterior/PRIVATE_MODEL_RECORD.json')
        terms=json.loads(body)['model']['fixed_actor_projection']['terminals']
    rebuilt=[]
    for term in terms:
        value=dict(term)
        for key in ('model_mass','net_reward_exact'):
            value[key]=F(*map(int,value[key]))
        for key in ('original_path','output_payload_ids'):
            value[key]=tuple(value[key])
        rebuilt.append(ProjectedTerminal(**value))
    typed.need(len(rebuilt)==584 and sum(v.model_mass for v in rebuilt)==1
               and sum(v.mass_units_8192 for v in rebuilt)==8192,'All original synthetic terminal projections still accepted')
    typed.need([typed.record(v) for v in rebuilt]==terms,'No value changed by stronger inner-type checks')
    output.json('REPLAYED_ORIGINAL_TERMINALS.json',terms)
    passed('all_584_original_synthetic_terminal_values_accepted_unchanged_without_rebuilding_posterior')
    examples={n:next(v for v in rebuilt if v.remaining_refines==n) for n in (0,1,2)}
    rejected(lambda:replace(examples[1],original_path=([],1,'STOP')))
    rejected(lambda:replace(examples[0],original_path=(0,-1,{},1)))
    rejected(lambda:replace(examples[2],original_path=([],)))
    rejected(lambda:replace(examples[2],output_payload_ids=([],0,1,2)))
    rejected(lambda:replace(examples[2],output_payload_ids=(0,1,2,{})))
    passed('nested_mutable_path_and_payload_elements_are_rejected')
    for budget in (0,1,2):
        for path in ((),('STOP','STOP'),(0,-1),(0,-1,'stop'),(0,-1,1,1,'STOP')):
            rejected(lambda budget=budget,path=path:replace(examples[budget],original_path=path))
    rejected(lambda:replace(examples[2],original_path=(0,)))
    rejected(lambda:replace(examples[1],original_path=(0,1,0)))
    passed('exact_path_length_STOP_position_and_remaining_budget_agree')
    for action in (True,False,-1,4,0.0,'0',None):
        rejected(lambda action=action:replace(examples[1],original_path=(action,-1,'STOP')))
        rejected(lambda action=action:replace(examples[0],original_path=(0,1,action,-1)))
    passed('actions_are_exact_integers_zero_to_three_not_bool_float_or_labels')
    for sign in (True,False,0,2,-2,1.0,'1',None):
        rejected(lambda sign=sign:replace(examples[1],original_path=(0,sign,'STOP')))
        rejected(lambda sign=sign:replace(examples[0],original_path=(0,-1,1,sign)))
    passed('hidden_provenance_signs_are_exact_negative_or_positive_one_integers')
    for payload in (True,False,-1,76,0.0,'0',None):
        rejected(lambda payload=payload:replace(examples[2],output_payload_ids=(0,payload,2,3)))
    for payloads in ((0,1,2),(0,1,2,3,4),[0,1,2,3]):
        rejected(lambda payloads=payloads:replace(examples[2],output_payload_ids=payloads))
    typed.need(replace(examples[2],output_payload_ids=(0,1,74,75)).output_payload_ids==(0,1,74,75),
               'Exact valid payload endpoints remain accepted')
    passed('four_payload_slots_are_exact_integers_zero_to_seventy_five')
    typed.need(not any(n.split('.')[0] in {'numpy','torch','scipy','mpmath','transformers'} for n in sys.modules),
               'Standard library only')
    core_postcheck()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior-originals',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();output=Output(args.output);started=time.monotonic();rows=[]
    manifest_raw=read(ROOT/'SOURCE_MANIFEST.json',65536);manifest=json.loads(manifest_raw)
    for name,item in manifest['files'].items():
        raw=read(ROOT/name);typed.need(item==dict(bytes=len(raw),sha256=typed.sha(raw)),'Frozen focused source identity')
        output.write('sources/posterior/'+name,raw)
    output.write('sources/posterior/SOURCE_MANIFEST.json',manifest_raw)
    for name,size,digest in CORE_IDENTITIES:
        raw=read(CORE_ROOT/name);typed.need(len(raw)==size and typed.sha(raw)==digest,'Core source unchanged')
        output.write('sources/core/'+name,raw)
    result=dict(schema='posterior-terminal-deep-types-focused-qualification-v1',tests_passed=False,
        source_manifest_sha256=typed.sha(manifest_raw),prior_source_manifest_sha256=PRIOR_SOURCE,
        prior_synthetic_archive_sha256=PRIOR_ARCHIVE,checks=rows,python=platform.python_version(),
        original_fifteen_checks_repeated=False,posterior_constructed=False,codec_or_ML_executed=False,
        real_natural_bank_or_outputs_read=False,authority='DENY_ALL')
    try:
        checks(output,args.prior_originals.absolute(),rows)
        typed.need(read(ROOT/'SOURCE_MANIFEST.json',65536)==manifest_raw,'Manifest remains frozen')
        typed.need(all(typed.sha(read(ROOT/name))==item['sha256'] for name,item in manifest['files'].items()),
                   'All focused sources remain frozen')
        result['tests_passed']=True
    except BaseException as error:
        result.update(error_type=type(error).__name__,error=str(error));output.failure(error)
    result.update(checks_completed=len(rows),wall_seconds=time.monotonic()-started)
    try:
        terminal=output.finish(result)
    except BaseException as error:
        output.finalization_failure(error);return 2
    print(json.dumps(dict(passed=terminal['passed'],checks_completed=len(rows),wall_seconds=result['wall_seconds']),sort_keys=True))
    return 0 if terminal['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())

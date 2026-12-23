"""Prospective three-arm exact-law comparison; standard library, no model execution."""
import argparse
import csv
from fractions import Fraction as F
import io
import json
import os
from pathlib import Path
import sys
import time
import traceback

from comparison_inputs import (ARMS, Inputs, READER_SHA, SOURCES, canonical, need,
                               parse, sha, validate_freeze, validate_results)

READER_MODULES = {'audit_bank','audit_batches','audit_bundle','audit_codec','audit_execution',
                  'audit_interval','audit_natural','audit_oracle','audit_schedule','audit_state','audit_tree'}


def admit_sources(inputs, root, expected_manifest):
    manifest_item=inputs.descriptor(root/'SOURCE_MANIFEST.json',expected_manifest,32768)
    manifest=inputs.json(manifest_item,32768)
    need(manifest['schema']=='natural-phase-three-arm-comparison-source-v1'
         and set(manifest['files'])==SOURCES,'Complete frozen comparison source closure')
    for name,item in manifest['files'].items():
        need(set(item)=={'bytes','sha256'},'Exact frozen comparison source descriptor')
        inputs.read(dict(path=str(root/name),**item),262144)
    reader=root.parent/'audit_v1'
    reader_item=inputs.descriptor(reader/'NATURAL_AUDIT_SOURCE_MANIFEST.json',READER_SHA,32768)
    original=inputs.json(reader_item,32768)
    need(set(original['files'])=={name+'.py' for name in READER_MODULES},
         'Exactly the original eleven independent reader modules')
    for name,item in original['files'].items():
        inputs.read(dict(path=str(reader/name),**item),262144)
        module=sys.modules.get(name[:-3])
        need(module is None or Path(module.__file__).resolve()==reader/name,
             'No preloaded different reader implementation')
    sys.path.insert(0,str(reader))
    protocol=parse(inputs.read(dict(path=str(root/'PROTOCOL.json'),**manifest['files']['PROTOCOL.json']),32768))
    need(protocol['arms']==list(ARMS) and len(protocol['fixed_comparisons'])==6
         and protocol['independent_reader_manifest_sha256']==READER_SHA,
         'Predeclared three-arm six-comparison protocol')
    return protocol,manifest,original['files']


def cross_arm_controls(arms, initial_words):
    from audit_state import compare_initial_checkpoints
    need(set(arms)==set(ARMS) and set(initial_words)==set(ARMS),'All three arms retained')
    words=compare_initial_checkpoints(initial_words)
    first=arms['plain']
    need(len({arms[arm]['request_binding']['native_identity']['job_id'] for arm in ARMS})==3,
         'Three distinct originally dispatched native jobs')
    for arm in ARMS:
        need(arms[arm]['qualified_environment']==first['qualified_environment'],
             'Same prospectively qualified execution environment across arms')
        for prefix,batch in arms[arm]['batches'].items():
            reference='eval_initial' if prefix.startswith('eval_') else 'train_initial'
            need(batch['cohort']==first['batches'][reference]['cohort']
                 and batch['context_indices']==first['batches'][reference]['context_indices'],
                 'Every original batch uses the same ordered contexts and target source identities')
    equal={prefix:arms['phase_fixed']['batches'][prefix]['tree_identities']
                  ==arms['phase_trainable']['batches'][prefix]['tree_identities']
           for prefix in ('train_initial','eval_initial')}
    return dict(initial_checkpoint_words=words,
        same_eight_ordered_evaluation_contexts_and_targets=True,
        same_eight_ordered_training_contexts_and_targets=True,
        initial_phase_tree_byte_equality=equal,
        controlled_initial_phase_law_qualification=all(equal.values()),
        plain_and_phase_initial_forward_laws_assumed_equal=False,
        initial_phase_law_mismatch_drops_or_reselects_an_arm=False,
        if_initial_phase_laws_differ='All fixed descriptive comparisons remain; attribution solely to phase-body training is not qualified.')


def difference(spec, arms, error):
    from comparison_artifacts import pair, rational
    left=arms[spec['left_arm']]['batches'][spec['left_batch']]
    right=arms[spec['right_arm']]['batches'][spec['right_batch']]
    lower=rational(left['original_CE']['lower'])-rational(right['original_CE']['upper'])-error
    upper=rational(left['original_CE']['upper'])-rational(right['original_CE']['lower'])+error
    need(lower<=upper,'Ordered two-policy unquantized CE difference enclosure')
    classify='strictly_positive' if lower>0 else 'strictly_negative' if upper<0 else 'zero_in_enclosure'
    metric={name:pair(rational(value)-rational(right['exact_expectations'][name]))
            for name,value in left['exact_expectations'].items()}
    need(rational(metric['G'])-rational(metric['fee'])==rational(metric['reward']),
         'Exact content-quality, original-fee and mean-reward differences remain separate')
    modal=[pair(rational(a)-rational(b)) for a,b in zip(left['exact_modal_quality'],right['exact_modal_quality'])]
    depth=[pair(rational(a)-rational(b)) for a,b in zip(left['terminal_depth_probabilities'],right['terminal_depth_probabilities'])]
    stop={name:pair(rational(left[name])-rational(right[name]))
          for name in ('root_STOP_probability','refine_then_STOP_probability','any_STOP_probability')}
    return dict(**spec,unquantized_CE_difference_interval=dict(lower=pair(lower),upper=pair(upper)),
        classification=classify,two_policy_Q32_error=pair(error),
        identical_original_interval_input_bytes=left['interval_input_sha256']==right['interval_input_sha256'],
        exact_expectation_differences=metric,exact_modal_quality_differences=modal,
        terminal_depth_probability_differences=depth,**stop,
        positive_CE_is_by_itself_content_quality_improvement=False,
        population_significance_or_global_optimality_claimed=False)


def run(args, progress):
    from comparison_artifacts import bind_pilot, collect_arm, rational
    root=Path(__file__).resolve().parent
    inputs=Inputs()
    progress['stage']='source-admission'
    protocol,source,reader_files=admit_sources(inputs,root,args.source_manifest_sha256)
    protocol_sha=source['files']['PROTOCOL.json']['sha256']
    freeze_item=inputs.descriptor(args.request_freeze,args.request_freeze_sha256,65536)
    results_item=inputs.descriptor(args.results,args.results_sha256,65536)
    freeze=validate_freeze(inputs.json(freeze_item,65536),protocol_sha)
    originals=validate_results(inputs.json(results_item,65536),args.request_freeze_sha256)
    progress['stage']='passed-train-only-pilot-binding'
    pilot=bind_pilot(inputs,originals['pilot_audit'],freeze,reader_files)
    arms,initial={},{}
    for arm in ARMS:
        progress['stage']='original-'+arm
        arms[arm],initial[arm]=collect_arm(inputs,originals['arms'][arm],freeze,reader_files,arm,
            protocol['fixed_secondary_reporting']['phase_forward_per_row'])
        progress['completed_arms']=list(arms)
    progress['stage']='cross-arm-initial-words-cohort-and-original-laws'
    controls=cross_arm_controls(arms,initial)
    error=rational(protocol['interval_rule']['two_policy_error'])
    need(error==F(1,1 << 32)
         and rational(protocol['interval_rule']['per_policy_Q32_CE_error'])==F(1,1 << 33),
         'Original two-policy nearest-even Q32 worst-case error')
    comparisons=[difference(spec,arms,error) for spec in protocol['fixed_comparisons']]
    progress['stage']='all-original-inputs-postcheck'
    inputs.postcheck()
    progress['stage']='complete'
    return dict(schema='natural-phase-three-arm-independent-comparison-v1',passed=True,
        source_manifest_sha256=args.source_manifest_sha256,protocol_sha256=protocol_sha,
        request_freeze_sha256=args.request_freeze_sha256,completed_inputs_sha256=args.results_sha256,
        independent_reader_manifest_sha256=READER_SHA,prospective_request_freeze=freeze,
        pilot_binding=pilot,cross_arm_controls=controls,arms=arms,comparisons=comparisons,
        all_six_comparisons_retained=True,private_originals_and_comparison=True,
        original_inputs_modified=False,neural_execution_or_gradient_replay=False,
        original_CE_interval_arithmetic_reexecuted=False,
        original_complete_reader_pass_bound_to_same_bytes=True,
        descriptive_fixed_cohort_size=8,independent_population_replicates_claimed=0,
        scope=[
            'The complete original archives are rehashed and rebound to their passed eleven-module audits; media decoding and interval transcendental arithmetic are not rerun here.',
            'Exact saved finite-law moments and six two-policy CE difference enclosures are recombined; no mean of per-context certainty equivalents is substituted.',
            'Stored initial words are compared directly. No seed replay, optimizer replay, hidden-state replay or absence of unrecorded evaluation is established.',
            'Original fees omit additional phase computation. Recorded wall/CPU/storage observations describe these runs and do not establish end-to-end training speed advantages.',
            'All eight evaluation contexts remain fixed. These are descriptive cohort results without population confidence intervals or global-optimality claims.'])


def csv_bytes(result):
    from comparison_artifacts import rational
    stream=io.StringIO(newline='')
    writer=csv.writer(stream)
    writer.writerow(['comparison','role','classification','CE_lower_num','CE_lower_den','CE_upper_num','CE_upper_den',
        'G_delta_num','G_delta_den','fee_delta_num','fee_delta_den','reward_delta_num','reward_delta_den',
        'text_quality_delta','image_quality_delta','audio_quality_delta','video_quality_delta',
        'depth0_delta','depth1_delta','depth2_delta'])
    for value in result['comparisons']:
        enclosed=value['unquantized_CE_difference_interval']; metric=value['exact_expectation_differences']
        writer.writerow([value['name'],value['role'],value['classification'],*enclosed['lower'],*enclosed['upper'],
            *metric['G'],*metric['fee'],*metric['reward'],
            *[str(rational(v)) for v in value['exact_modal_quality_differences']],
            *[str(rational(v)) for v in value['terminal_depth_probability_differences']]])
    return stream.getvalue().encode('utf-8')


def write_new(path, raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(raw)


def prepare_output(path):
    path=Path(path).absolute()
    need(path.resolve()==path and not path.exists(),'New canonical private output directory without symlink parents')
    path.mkdir(mode=0o700,parents=False)
    return path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('request-freeze','results','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    for name in ('request-freeze-sha256','results-sha256','source-manifest-sha256'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args()
    args.output=prepare_output(args.output)
    write_new(args.output/'REQUEST.private.json',canonical(dict(schema='natural-three-arm-comparison-request-v1',
        request_freeze_sha256=args.request_freeze_sha256,results_sha256=args.results_sha256,
        source_manifest_sha256=args.source_manifest_sha256,scientific_execution=False)))
    started,progress=time.monotonic(),{}
    try:
        result=run(args,progress)
        write_new(args.output/'FIXED_COMPARISONS.private.csv',csv_bytes(result))
    except BaseException as error:
        full=''.join(traceback.TracebackException.from_exception(error,capture_locals=False,
            max_group_width=sys.maxsize,max_group_depth=sys.maxsize).format())
        write_new(args.output/'FAILURE_TRACEBACK.private.txt',full.encode('utf-8'))
        result=dict(schema='natural-phase-three-arm-independent-comparison-v1',passed=False,
            source_manifest_sha256=args.source_manifest_sha256,request_freeze_sha256=args.request_freeze_sha256,
            completed_inputs_sha256=args.results_sha256,failure_type=type(error).__name__,failure=str(error),
            progress=progress,private_originals_and_comparison=True,scientific_execution=False)
    result['comparison_wall_seconds']=time.monotonic()-started
    write_new(args.output/'COMPARISON.private.json',canonical(result))
    print(json.dumps(dict(passed=result['passed'],stage=progress.get('stage'),
        comparison_wall_seconds=result['comparison_wall_seconds']),sort_keys=True))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())

"""Byte and actual-exit gates, independent of the original evaluation modules."""
from pathlib import Path
import sys
import numpy as np
from audit_common import PLAN, POLICIES, SEEDS, SOURCES, closed, identity, read, require

HERE = Path(__file__).resolve().parent
PUB = 'da3b608fc843cc2bcb74f05d6ee160fa3d2ba445'
FREEZE = '845474f834fad964890eabc6a6612fd05059705968cf28b732028fca8c4949e9'
EXEC_FREEZE = 'b599ffb7c092e43c88c9754383f4e088bc791984f4d0ca96e6deeb074766f621'
TARGET = 'dbcc2b795b939b1521b0dd7d5d2b6b4d796614d84129873fac6bdeb57fb49942'
H_TERMINALS = '20394456e1d514e296a67b0b5f065b59e71c2f8a1163416bbbb91146002e2dcd'
OLD_MANIFEST = 'f4bf6be91a52b22de9c535209795475d21dd586a66822357bc3d10e22e628a69'
OLD_RECEIPT = 'b83dc886008dd782d955e84ea7de2f43616b68597fdb7bffc936cd4f528d964c'
TRAIN_MANIFEST = '4706c5e0b98b8dfe499647db94bee5acdd2f9d8dc983b19ff1712b78fd7b1ba0'
TRAIN_RECEIPT = '71409a5f1b0cb53107f81f591ec95747eb227ba22683f2aa558ab33a96300623'
TRAIN_INNER = '773c26fc79ed129a7371c76bc76c985c329d442bae62d10f397c185e3eddd34c'
TRAIN_TERMINAL = '59c465a8aacd741fbc370736e1df1e76affb04d7f3510031030b740d42495e60'
STAGES = {
 'export': ('7021141ff838a2d6d7a1494208b207b1a441b3c931982bd436a24bb1c86d9f07',
  'dbd8213b00e4da0b00d5c4618cf666c91b7d4d6219416049fd62d670e56e01c9',
  'b6efa44281f82827e714126eabfdb613028ede2ba49d0ba0c344adfeea7c3d5e',
  '8e8f7417f4f2357e18f194164e732f1a0e39fe5fd8477094d58f35e63a36b453', '1a298e60978-d253-3cfe'),
 'score': ('efa89e867380460502556af738a9845564a5e6a6f9f9ace0ab8d3b327f6a9054',
  '05cd6bcb6892f371edcdf58e950f4b0ab4fe9b10c1ad2b3cb3ce9d74377e644e',
  '31a8fc9ba694df717dc9f76b58a4eb4e9fa0eec2d236a1d6bdbbda286f65d923',
  '191b41c97f8b1a97a7c6e7bcf3ec73b02f7b6e492fe0f5533cc5467de4006812', '1a298f5aa22-d253-3e52')}


def tool_terminal(raw, job):
    require(raw.get('isError') is False and len(raw['content']) == 1 and raw['content'][0]['type'] == 'text', 'Not an original H reply')
    import json
    status = json.loads(raw['content'][0]['text'])
    require(status['job_id'] == job and status['state'] == 'succeeded' and status['exit_code'] == 0
            and status['timed_out'] is False and status['cancelled'] is False
            and all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed')),
            'Original H collector did not succeed')
    return dict(job_id=job, state='succeeded', exit_code=0)


def sources(args):
    require(sys.implementation.name == 'cpython' and sys.version_info[:3] == (3, 14, 4)
            and np.__version__ == '2.3.5' and Path(np.__file__).resolve().is_relative_to(Path(sys.prefix).resolve()),
            'Fixed isolated CPU audit runtime required')
    require(identity(HERE/'SOURCE_FREEZE.json')['sha256'] == args.freeze_sha256, 'Audit freeze changed')
    frozen = read(HERE/'SOURCE_FREEZE.json')
    require(frozen['schema'] == 'hepta.selected-evaluation-saved-audit.freeze.v1'
            and frozen['plan'] == PLAN and set(frozen['sources']) == set(SOURCES), 'Different audit plan')
    own = {name: identity(HERE/name) for name in SOURCES}
    require(own == frozen['sources'], 'Audit source changed')
    require(identity(args.evaluation_source/'SOURCE_FREEZE.json')['sha256'] == FREEZE, 'Evaluation freeze changed')
    reference = read(args.evaluation_source/'SOURCE_FREEZE.json')
    evaluated = {name: identity(args.evaluation_source/name) for name in reference['sources']}
    require(len(evaluated) == 9 and evaluated == reference['sources'], 'Original source bytes changed')
    return dict(own_freeze=identity(HERE/'SOURCE_FREEZE.json'), own=own,
                evaluation_freeze=identity(args.evaluation_source/'SOURCE_FREEZE.json'), evaluation=evaluated)


def stage(root, name, terminals):
    top, inner, receipt_sha, result_sha, job = STAGES[name]
    files = closed(root, top)
    require(identity(root/'EXIT_RECEIPT.json')['sha256'] == receipt_sha, 'Actual exit receipt changed')
    receipt, wait = read(root/'EXIT_RECEIPT.json'), read(root/'DRIVER_WAIT.json')
    require(receipt['schema'] == 'hepta.selected-trajectory-evaluation.'+name+'-exit.v1'
        and receipt['source_publication'] == receipt['execution_publication'] == PUB
        and receipt['source_freeze_sha256'] == FREEZE and receipt['execution_freeze_sha256'] == EXEC_FREEZE
        and receipt['actual_exit_code'] == wait['actual_exit_code'] == 0 and receipt['terminal_state'] == 'succeeded'
        and receipt['timed_out'] is False and all(receipt[k] is True for k in ('exit_confirmed', 'output_complete', 'output_durable'))
        and receipt['actual_wait'] == identity(root/'DRIVER_WAIT.json')
        and receipt[name+'_manifest_sha256'] == inner and receipt[name+'_result_sha256'] == result_sha,
        'Two-layer actual-exit contract differs')
    require(identity(root/name/'MANIFEST.json')['sha256'] == inner
            and identity(root/name/'RESULT.json')['sha256'] == result_sha, 'Scientific closure changed')
    subset = {k[len(name)+1:]:v for k,v in files.items() if k.startswith(name+'/') and k != name+'/MANIFEST.json'}
    require(read(root/name/'MANIFEST.json') == subset, 'Inner inventory differs from closed outer inventory')
    result = read(root/name/'RESULT.json')
    require(result['passed'] is True and result['exit_code'] == 0 and result['publication'] == PUB
            and result['source_freeze_sha256'] == FREEZE, 'Scientific result failed')
    require(result['source_before'] == result['source_after'], 'Scientific source changed during original run')
    return dict(manifest=identity(root/'MANIFEST.json'), scientific_manifest=identity(root/name/'MANIFEST.json'),
                result=result, receipt=receipt, terminal=tool_terminal(terminals[name], job), members=subset)


def training_metadata(args):
    root = args.training
    require(identity(root/'MANIFEST.json')['sha256'] == TRAIN_MANIFEST
            and identity(root/'TRAINING_EXIT.json')['sha256'] == TRAIN_RECEIPT
            and identity(root/'stage/training/MANIFEST.json')['sha256'] == TRAIN_INNER
            and identity(args.training_terminal)['sha256'] == TRAIN_TERMINAL, 'Training metadata identity differs')
    manifest = read(root/'MANIFEST.json')
    names = ('RESULT.json', 'stage/RESULT.json', 'stage/training/RESULT.json', 'TRAINING_EXIT.json', 'stage/training/MANIFEST.json')
    actual = {name: identity(root/name) for name in names}
    require(all(actual[name] == manifest[name] for name in names), 'Training result metadata changed')
    outer, middle, result, receipt = (read(root/name) for name in names[:4])
    require(outer['passed'] is True and outer['actual_wrapper_exit_code'] == outer['exit_code'] == 0
            and outer['collector_final_waitid'] == 'ECHILD' and outer['identity_before'] == outer['identity_after'] == outer['final_identity'], 'Training collector failed')
    require(middle['passed'] is True and middle['exit_code'] == middle['driver_exit_code'] == 0
            and middle['timed_out'] is False and middle['cleanup_incomplete'] is False
            and middle['descendant_cleanup']['complete'] and middle['descendant_cleanup']['observed'] == []
            and middle['descendant_cleanup']['final_waitid'] == 'ECHILD', 'Training stage failed')
    require(receipt['actual_exit_code'] == receipt['scientific_driver_exit_code'] == 0
            and receipt['training_manifest_sha256'] == TRAIN_INNER and result['passed'] is True
            and result['exit_code'] == 0 and result['identity_before'] == result['identity_after']
            and result['completed'] == result['attempted'] == [[s,p] for s in SEEDS for p in POLICIES]
            and result['not_started'] == [] and result['totals']['closed_updates'] == 5400
            and result['totals']['completed_pi_paths'] == 691200, 'Training completion differs')
    terminal = tool_terminal(read(args.training_terminal), '1a298a5edb8-d253-3841')
    return dict(identities=actual, terminal=terminal, result=result, complete_training_raw_rehashed=False)


def bind(args):
    bound = dict(sources=sources(args))
    require(identity(args.h_terminals)['sha256'] == H_TERMINALS, 'Fixed original H observations changed')
    terminals = read(args.h_terminals)
    bound.update({name:stage(getattr(args, name), name, terminals) for name in STAGES})
    bound['baseline_members'] = closed(args.baselines, OLD_MANIFEST)
    require(len(bound['baseline_members']) == 104 and identity(args.baseline_receipt)['sha256'] == OLD_RECEIPT,
            'Retained baseline closure changed')
    old = read(args.baseline_receipt)
    require(old['actual_exit_code'] == 0 and old['terminal_state'] == 'succeeded'
            and all(old[k] is True for k in ('exit_confirmed','output_complete','output_durable'))
            and old['score_manifest_sha256'] == OLD_MANIFEST
            and identity(args.baselines/'RESULT.json')['sha256'] == old['score_result_sha256'], 'Retained score exit failed')
    bound['training'] = training_metadata(args)
    bound['target'] = identity(args.targets)
    require(bound['target']['sha256'] == TARGET, 'Fixed development target changed')
    bound['h_terminals'] = identity(args.h_terminals)
    return bound

"""Qualification or one fit16 real-envelope evaluation; never QVI execution."""
import argparse
import hashlib
import json
import platform
import sys
import time
import traceback
from pathlib import Path
from real_functions import RealEngine
from retention import Store, file_manifest
from word_io import read_bound_archive, decode_fit
from envelope import context_envelope, aggregate
import qualification_arithmetic
import qualification_semantics
import qualification_refusals
import qualification_policy


def environment():
    executable = Path(sys.executable).resolve()
    return {'python': sys.version, 'executable': str(executable),
            'executable_sha256': hashlib.sha256(executable.read_bytes()).hexdigest(),
            'platform': platform.platform(), 'machine': platform.machine(),
            'host': platform.node(), 'implementation': platform.python_implementation()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('qualification', 'evaluate_fit'), required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-manifest-sha', required=True)
    parser.add_argument('--input-archive')
    args = parser.parse_args()
    if (args.mode == 'evaluate_fit') != (args.input_archive is not None):
        parser.error('Only evaluate_fit requires the fixed original input archive')
    store = Store(args.output, 110 if args.mode == 'qualification' else 560)
    engine = RealEngine(store.event)
    started = time.monotonic()
    try:
        source_manifest = Path(__file__).with_name('SOURCE_MANIFEST.json').read_bytes()
        if hashlib.sha256(source_manifest).hexdigest() != args.source_manifest_sha:
            raise ValueError('In-process source manifest identity mismatch')
        # The supervisor validates all members before starting this Python process.
        store.save_json('ENVIRONMENT.json', environment())
        store.event('phase_started', mode=args.mode, source_manifest_sha256=args.source_manifest_sha)
        if args.mode == 'qualification':
            arithmetic = qualification_arithmetic.check(engine, store)
            policies = qualification_policy.check(store)
            semantics = qualification_semantics.check(engine, store)
            refusals = qualification_refusals.check(store)
            result = {'status': 'qualified', 'arithmetic': arithmetic, 'semantics': semantics,
                      'policies': policies, 'refusals': refusals, 'original_fit_arrays_decoded': 0}
        else:
            selected = read_bound_archive(Path(args.input_archive), store.write)
            contexts, head = decode_fit(selected)
            store.save_json('ADMITTED_REAL_INPUTS.json',
                {'contexts': [c.__dict__ for c in contexts], 'head': head.__dict__})
            store.event('fit16_contract_admitted', contexts=len(contexts),
                        target_law='Exact normalization of retained complete joint probability words')
            rows = []
            for index, context in enumerate(contexts):
                row = context_envelope(engine, context, head, index)
                store.save_json('contexts/context_'+str(index).zfill(2)+'.json', row)
                rows.append(row)
            result = aggregate(engine, rows)
            result['original_fit_arrays_decoded'] = 16
        result.update({'mode': args.mode, 'source_manifest_sha256': args.source_manifest_sha,
                       'work': engine.stats(), 'elapsed_seconds': time.monotonic()-started,
                       'new_qvi_steps': 0, 'new_model_forwards': 0, 'new_gradients': 0,
                       'new_training_updates': 0, 'selection_or_evaluation_contexts_read': 0})
        store.save_json('RESULT.json', result)
        store.event('phase_completed', status=result['status'])
    except BaseException as error:
        store.failure({'status': 'invalid_or_incomplete', 'mode': args.mode,
                       'source_manifest_sha256': args.source_manifest_sha,
                       'error_type': type(error).__name__, 'error': str(error),
                       'traceback': traceback.format_exc(), 'work': engine.stats(),
                       'elapsed_seconds': time.monotonic()-started,
                       'first_outcome_preserved': True, 'automatic_retries': 0})
        raise
    finally:
        store.close()
        raw = json.dumps(file_manifest(store.root), sort_keys=True, indent=2).encode('utf-8')+b'\n'
        (store.root/'FILE_MANIFEST.json').write_bytes(raw)


if __name__ == '__main__':
    main()

"""One new local finite-arithmetic workflow; never a Colab execution claim."""
import time
STARTED = time.monotonic()
import os
import signal
signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
signal.setitimer(signal.ITIMER_REAL, max(.001, STARTED + 180 - time.monotonic()))
import argparse
import contextlib
from pathlib import Path
import sys
sys.dont_write_bytecode = True
HERE = Path(__file__).absolute().parent
sys.path.insert(0, str(HERE / 'source'))
import hc_common as H


def main():
    budget = H.Budget(STARTED); store = out = wanted = before = source_zip_info = None
    manifest_sha = None; phase = 'local-bootstrap'; primary = None
    state = {'functional_attempts': 0, 'producer_returned': False, 'independent_attempts': 0,
        'independent_returned': False, 'returned': False, 'case_records': 0,
        'model_or_native_calls': 0, 'cloud_calls': 0, 'old_HOLD_reclassified': False}
    modules = {'hc_common': 'source/hc_common.py', 'cb_producer': 'source/cb_producer.py',
        'cb_fixture': 'source/cb_fixture.py', 'codec_bounds': 'source/codec_bounds.py',
        'cbr_main': 'saved/cbr_main.py', 'cbr_atoms': 'saved/cbr_atoms.py'}
    try:
        parser = argparse.ArgumentParser(); parser.add_argument('--source-manifest-sha256', required=True)
        parser.add_argument('--review-sha256', required=True); args = parser.parse_args()
        manifest_sha = args.source_manifest_sha256
        H.need(HERE == H.SOURCE and Path.cwd() == H.ROOT and sys.flags.isolated == 1
            and sys.dont_write_bytecode and sys.version_info >= (3, 10), 'Exact isolated local host entry/cwd')
        wanted = H.limits(8 << 20)
        out = H.ROOT / 'functional_once_v1'; H.mkdir(out)
        store = H.Store(out / 'work', budget.check, 7 << 20, 64)
        r = H.resources(wanted, 64 << 20, 1024)
        store.json('RESOURCE_BEFORE.json', r); H.check_free(r)
        review_raw = sys.stdin.buffer.read((128 << 10)+1)
        H.need(len(review_raw) <= 128 << 10 and sys.stdin.buffer.read(1) == b''
            and H.pin(review_raw)['sha256'] == args.review_sha256, 'Whole root approval stdin/SHA')
        store.keep('ROOT_REVIEW.original.json', review_raw, 128 << 10)
        phase = 'whole-source-before'
        before = H.source_snapshot(budget.check, manifest_sha)
        store.json('SOURCE_BEFORE.json', before)
        source_zip, source_zip_info = H.source_archive(budget.check, before)
        H.root_review(review_raw, before['manifest'], H.pin(source_zip))
        store.keep('SOURCE_ORIGINALS.zip', source_zip, 1 << 20)
        mf_raw, _ = H.read(H.SOURCE / 'SOURCE_MANIFEST.json', 128 << 10, budget.check)
        store.keep('SOURCE_MANIFEST.original.json', mf_raw, 128 << 10)
        originals = H.unchanged_inputs(budget.check)
        spec = H.parse(originals['data/CASE_SPEC.json'])
        H.need(not (set(modules)-{'hc_common'}).intersection(sys.modules), 'Fresh numerical module namespace')
        sys.path.insert(0, str(H.SOURCE / 'saved'))
        case_stream = store.stream('CASES.jsonl', H.PRODUCER_CAPS['CASES.jsonl'])
        stdout = store.stream('stdout.original', 64 << 10); stderr = store.stream('stderr.original', 64 << 10)
        singles = []
        def emit(name, value):
            budget.check(); H.need(name in H.PRODUCER_CAPS and name != 'RESULT.json', 'Exact fixed producer output roles')
            raw = value if type(value) is bytes else H.encode(value)
            if name == 'CASES.jsonl':
                H.need(singles == ['ALGEBRA.json', 'BASE_INPUT.json', 'HEAD_WORDS.row0.bin', 'HEAD_WORDS.row1.bin']
                    and type(value) is dict and type(value['ordinal']) is int
                    and value['ordinal'] == state['case_records'] < 26 and len(raw) <= 16384,
                    'All 26 complete case records in the original order')
                case_stream.bytes(raw); state['case_records'] += 1
            else:
                H.need(name not in singles and (name != 'PROOF_CHECKS.json' or state['case_records'] == 26),
                    'Complete source emission ordering, no repeated singleton')
                singles.append(name); store.keep(name, raw, H.PRODUCER_CAPS[name])
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            phase = 'original-producer'; state['functional_attempts'] = 1
            import cb_producer
            result = cb_producer.run(emit, budget.check, spec)
            state['producer_returned'] = True; budget.check()
            H.need(state['case_records'] == 26 and result['passed'] is True, 'One complete original producer return')
            case_stream.close(); store.json('RESULT.json', result, H.PRODUCER_CAPS['RESULT.json'])
            seven = {name: H.read(store.root/name, cap, budget.check)[0] for name, cap in H.PRODUCER_CAPS.items()}
            H.need(sum(map(len, seven.values())) <= 2 << 20, 'All seven full producer originals before independent check')
            phase = 'independent-saved-arithmetic'; state['independent_attempts'] = 1
            import cbr_main
            saved, negative = cbr_main.inspect(seven, spec, budget.check)
            state['independent_returned'] = True
            H.need(saved['passed'] is True and saved['cases'] == 26 and saved['negatives'] == 16
                and saved['positive']['numeric_terms'] == 815360 and saved['positive']['DP_cells'] == 832
                and negative['passed'] is True and len(negative['records']) == 16,
                'Same independent midpoint/byte-DP/integer-score checks and all sixteen negatives')
            store.json('SAVED_CHECKS.json', saved, H.MATH_CAPS['SAVED_CHECKS.json'])
            store.json('NEGATIVE_CHECKS.json', negative, H.MATH_CAPS['NEGATIVE_CHECKS.json'])
            H.need(sum(len(H.read(store.root/n, cap, budget.check)[0]) for n, cap in H.MATH_CAPS.items()) <= 5 << 19,
                'All nine complete arithmetic originals within the unchanged total cap')
            budget.check(); state['returned'] = True; phase = 'pair-complete'
    except BaseException as exc:
        primary = H.error(exc, phase)
    finally:
        H.finish(budget, store, out, wanted, manifest_sha, before, source_zip_info,
                 modules, state, primary, 8 << 20, 'functional')


if __name__ == '__main__':
    main()

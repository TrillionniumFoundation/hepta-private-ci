"""Complete the already sealed context-head evaluation without fitting."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OLD = ROOT / 'qualification/hcsn_continuation_20261207'


def main():
    output = HERE / 'context_evaluation'
    output.mkdir(exist_ok=False)
    original = OLD / 'context_gate_results'
    seal = json.loads((original / 'CANDIDATES_SEAL.json').read_text())
    for name, digest in seal['sha256'].items():
        source = original / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Changed prior fit artifact: ' + name)
        shutil.copyfile(source, output / name)
    shutil.copyfile(original / 'CANDIDATES_SEAL.json', output / 'CANDIDATES_SEAL.json')
    receipt = {'started_utc': datetime.now(timezone.utc).isoformat(),
               'prior_commit': 'bd31fb9d98cefd22d77af819d6af3b0e22f7334a',
               'candidate_seal_sha256': hashlib.sha256((output / 'CANDIDATES_SEAL.json').read_bytes()).hexdigest(),
               'refit': False, 'executor': 'current Linux research executor, NumPy CPU',
               'reason': 'The sealed experiment requires Python 3.12.16 and NumPy 2.3.5; this executor matches. No GPU acceleration is used by this evaluator.',
               'commands': [], 'completed': False}
    start = time.perf_counter()
    (HERE / 'context_execution_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    commands = [
        [sys.executable, str(OLD / 'context_gate/experiment.py'), 'evaluate', '--output', str(output)],
        [sys.executable, str(OLD / 'context_gate/verify.py'), '--output', str(output), '--report', str(HERE / 'context_evaluation_verification.json')],
    ]
    for index, command in enumerate(commands):
        began = time.perf_counter()
        with (HERE / f'context_phase_{index}.stdout.log').open('x') as stdout, (HERE / f'context_phase_{index}.stderr.log').open('x') as stderr:
            process = subprocess.run(command, cwd=ROOT, stdout=stdout, stderr=stderr, check=False)
        receipt['commands'].append({'argv': command, 'returncode': process.returncode, 'seconds': time.perf_counter() - began})
        if process.returncode:
            break
    receipt['completed'] = len(receipt['commands']) == 2 and all(x['returncode'] == 0 for x in receipt['commands'])
    receipt['ended_utc'] = datetime.now(timezone.utc).isoformat()
    receipt['elapsed_seconds'] = time.perf_counter() - start
    (HERE / 'context_execution_receipt.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2), flush=True)
    if not receipt['completed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()

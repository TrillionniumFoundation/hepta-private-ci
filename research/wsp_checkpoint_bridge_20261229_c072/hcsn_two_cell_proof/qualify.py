#!/usr/bin/env python3
"""Qualify a separate acyclic two-cell HCSN column and request byte-level proof.

The unchanged generic n<=4 kernel remains independently qualified. This smaller
ABI removes packed extraction and looping so the existing independent machine
checker can inspect actual object and final ELF bytes within its closed profile.
"""
import argparse
import ctypes
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys
import time

S = 32768
MAX16 = 65535
MAX32 = 4294967295
MAX64 = 18446744073709551615
GENERIC_ARTIFACT_SHA = 'bb0a3d9065a0c870449f7482868e1c5a4288e456c4aae59bf839c9cf722843f4'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(row):
    own, other, influence, rho, lower, gamma = row
    if not (1 <= own <= MAX16 and 1 <= other <= MAX16 and 0 <= influence <= S
            and 1 <= rho <= MAX32 and 0 <= lower <= S and 1 <= gamma <= MAX32):
        return 2
    return int(Fraction(rho + lower, S) - Fraction(other * influence, S * own)
               >= Fraction(gamma, S))


def cases():
    yield from [(1, 1, 0, 1, 0, 1), (2, 3, 4, 10, 0, 4),
                (2, 3, 3, 10, 0, 4), (2, 3, 5, 10, 0, 4),
                (MAX16, MAX16, S, MAX32, S, MAX32),
                (1, MAX16, S, 1, 0, 1), (MAX16, 1, S, 1, 0, 1),
                (MAX16, 1, S, 2, 0, 1), (1, 1, 0, 1, S, S + 1),
                (1, 1, 0, 1, S, S + 2), (1, MAX16, 1, 2 * S, 0, S // 2)]
    base = (2, 3, 4, 10, 0, 4)
    for position, values in enumerate(([0, MAX16 + 1, MAX64],
                                      [0, MAX16 + 1, MAX64],
                                      [S + 1, MAX16, MAX64],
                                      [0, MAX32 + 1, MAX64],
                                      [S + 1, MAX32, MAX64],
                                      [0, MAX32 + 1, MAX64])):
        for value in values:
            row = list(base)
            row[position] = value
            yield tuple(row)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--hepta', type=Path, required=True)
    parser.add_argument('--proof-deps', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--timeout-ms', type=int, default=15000)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = args.output.resolve()
    output.mkdir(exist_ok=False)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.hepta.resolve(strict=True)))
    sys.path.insert(0, str(args.proof_deps.resolve(strict=True)))
    import z3
    if z3.get_version_string() != '4.15.4':
        raise RuntimeError('the existing independent checker requires Z3 4.15.4')
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import compile_program_machine, emit_program_machine
    from hepta.hia_safe_core import validate_safe_core_artifact
    source = (root / 'hcsn_two_cell_column.hepta').read_bytes()
    core = assemble_program(source)
    document = core.as_dict() if hasattr(core, 'as_dict') else core
    (output / 'core.json').write_text(json.dumps(document, indent=2, sort_keys=True) + '\n')
    image = emit_program_machine(core)
    receipt = compile_program_machine(image, program=core, output=output / 'column.so',
                                       linker='ld', timeout_seconds=30)
    (output / 'column.o').write_bytes(image.object_bytes)
    (output / 'build_receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
    if sha(image.object_bytes) != receipt['object_sha256']:
        raise RuntimeError('retained object differs from the actual linked input')
    shared = ctypes.CDLL(str(output / 'column.so'))
    native = shared.hcsn_two_cell_column
    native.argtypes = [ctypes.c_uint64] * 6
    native.restype = ctypes.c_uint64
    generic_path = root.parent / 'hcsn_margin_native/qualification/hcsn_column.so'
    if sha(generic_path.read_bytes()) != GENERIC_ARTIFACT_SHA:
        raise RuntimeError('previous generic artifact identity differs')
    generic_shared = ctypes.CDLL(str(generic_path))
    generic = generic_shared.hcsn_column_margin
    generic.argtypes = [ctypes.c_uint64] * 6
    generic.restype = ctypes.c_uint64
    observations = []
    generic_calls = 0
    for row in cases():
        if any(type(x) is not int or not 0 <= x <= MAX64 for x in row):
            raise RuntimeError('unsigned scalar ABI input required')
        observed = int(native(*row))
        expected = exact(row)
        if observed != expected:
            raise RuntimeError(('independent rational disagreement', row, observed, expected))
        own, other, influence, rho, lower, gamma = row
        generic_statuses = None
        if own <= MAX16 and other <= MAX16 and influence <= MAX16 and rho <= MAX32 and lower <= MAX32:
            generic_statuses = []
            for j in range(2):
                weights = (own | (other << 16)) if j == 0 else (other | (own << 16))
                column = (influence << 16) if j == 0 else influence
                answer = int(generic(2, j, weights, column, rho | (lower << 32), gamma))
                if answer != observed:
                    raise RuntimeError(('generic column adapter disagreement', row, j, answer, observed))
                generic_statuses.append(answer)
                generic_calls += 1
        observations.append({'words': row, 'exact_status': expected, 'native_status': observed,
                             'generic_column_0_and_1': generic_statuses})
    started = time.monotonic()
    proof = None
    error = None
    try:
        proof = validate_safe_core_artifact(document, (output / 'column.o').read_bytes(),
            (output / 'column.so').read_bytes(), timeout_ms=args.timeout_ms,
            query_directory=output / 'proof_queries')
    except Exception as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)}
        proof = getattr(exc, 'validation', None)
    (output / 'machine_validation.json').write_text(json.dumps(
        {'error': error, 'validation': proof}, indent=2, sort_keys=True) + '\n')
    proved = bool(error is None and proof and proof.get('ok') is True
                  and proof.get('complete') is True and proof.get('status') == 'smt_validated')
    result = {'schema': 'hepta.hcsn-two-cell-independent-machine-qualification.v1',
        'timestamp_utc': datetime.now(timezone.utc).isoformat(), 'source_sha256': sha(source),
        'driver_sha256': sha(Path(__file__).read_bytes()), 'artifact_sha256': receipt['artifact_sha256'],
        'object_sha256': sha(image.object_bytes), 'generic_artifact_sha256': GENERIC_ARTIFACT_SHA,
        'native_hia_executed': True, 'native_cases': len(observations),
        'generic_adapter_native_calls': generic_calls, 'observations': observations,
        'independent_machine_refinement_in_declared_model': proved,
        'machine_validation_sha256': sha((output / 'machine_validation.json').read_bytes()),
        'proof_elapsed_seconds': time.monotonic() - started, 'proof_error': error,
        'z3_version': z3.get_version_string(), 'full_hardware_isa_proved': False,
        'original_generic_loop_kernel_machine_proved': False,
        'checkpoint_bound': False, 'public_mcp_route': False, 'complete_ndu': False}
    (output / 'qualification.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: value for key, value in result.items() if key != 'observations'}, indent=2, sort_keys=True))
    return 0 if proved else 2


if __name__ == '__main__':
    raise SystemExit(main())

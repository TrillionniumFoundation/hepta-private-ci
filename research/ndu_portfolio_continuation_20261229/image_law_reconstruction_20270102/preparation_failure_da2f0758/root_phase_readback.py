"""Independent read-only phase/ledger check; no provider or scientific calls."""
import hashlib
import json
from pathlib import Path
import time

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode()

def main():
    started = time.perf_counter()
    root = Path(__file__).resolve().parent
    names = ['PHASE_ORIGINAL.private.jsonl', 'LEDGER_ORIGINAL.private.json']
    expected = ['6094cce71f030c8f922b53a9245b32f4a55d49829a9e2d7e729460506c6644cc',
                'a78cf6008c439e91d6bc499ed9d74aa37064ac31ecfece4f8ec105519e1881aa']
    raw = [(root/n).read_bytes() for n in names]
    checks = []
    def check(name, good):
        checks.append(dict(name=name, passed=bool(good)))
        if not good:
            raise ValueError(name)
    for n, b, pin in zip(names, raw, expected):
        check('original_identity_'+n, sha(b) == pin)
    rows = [json.loads(line) for line in raw[0].splitlines()]
    job = json.loads(raw[1])['row']
    check('exact_original_rows', len(rows) == 18)
    binding = rows[0]['binding']
    check('raw_science_code_pin', sha(job['code'].encode()) == job['code_sha256'] ==
          binding['code_sha256'] == '52244984eb48f373c0363dc62a5aaf7b6940e1fa3c43d721e0684f6f68516dcb')
    check('ledger_payload', binding['payload_sha256'] == job['payload_sha256'])
    check('ledger_profile', binding['profile_sha256'] == job['profile_hash'])
    check('ledger_runner', binding['runner_sha256'] == job['runner_sha256'])
    check('original_identity', binding['identity'] == {k: job[k] for k in binding['identity']})
    check('unresolved_original_state', job['state'] == 'unknown' and job['submit_attempts'] == 1)
    previous, entered, ended = '0'*64, {}, {}
    for number, row in enumerate(rows, 1):
        body = {k: v for k, v in row.items() if k != 'record_sha256'}
        check('chain_'+str(number), row['previous_sha256'] == previous and row['sequence'] == number)
        check('canonical_'+str(number), sha(canonical(body)) == row['record_sha256'])
        check('binding_'+str(number), row['binding'] == binding)
        if row['transition'] == 'ENTER':
            entered[row['record_sha256']] = row['phase']
        if row['transition'] in ('RETURN', 'RAISE'):
            key = row['enter_sha256']
            check('unique_end_'+str(number), key in entered and key not in ended and entered[key] == row['phase'])
            ended[key] = row
        previous = row['record_sha256']
    check('all_enter_calls_ended', set(entered) == set(ended))
    prep = [r for r in rows if r['phase'] == 'prepare_execute']
    check('preparation_raised', len(prep) == 2 and [r['transition'] for r in prep] == ['ENTER', 'RAISE']
          and prep[-1]['details']['error']['class'] == 'RuntimeError')
    check('no_later_science_stage', not any(r['phase'] in
          ('prepare_disconnect', 'claim_verify', 'archive_upload', 'science_wrapper_execute') for r in rows))
    for n, b in zip(names, raw):
        check('unchanged_'+n, (root/n).read_bytes() == b)
    result = dict(schema='hepta.root-image-preparation-phase-readback.v1', checks=checks,
        passed=len(checks), failed=0, phase_rows=18, scientific_executions=0, provider_calls=0,
        original_request_science_entered=False, cloud_execution_stopped_confirmed=False,
        remote_preparation_side_effects_unknown=True, seconds=time.perf_counter()-started,
        source_control_flow_review='hepta_colab _stage_private call precedes science_wrapper_execute; '
            'cpu600 prepare_remote only creates stage and claim; exact source identities retained by original diagnostic',
        input_identities=dict(zip(names, expected)), source_sha256=sha(Path(__file__).read_bytes()))
    with (root/'ROOT_PHASE_READBACK.json').open('x') as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2)+'\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'checks'}))

if __name__ == '__main__':
    main()

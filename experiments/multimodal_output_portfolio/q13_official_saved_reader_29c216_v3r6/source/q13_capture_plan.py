"""Saved-response retrieval plan only; no H/service/native call or admission."""
from pathlib import Path
import argparse
import os
import sys
from q13_io import artifact_ref, json_bytes, pin, read, require, same, service, write_new

CATALOG = 'e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9'
CONTRACT = 'hepta.hia.agent-native.v1'
KINDS = ('native_evidence', 'measurements', 'evaluation_receipt', 'cost_ledger')
STAGES = ('WORKLOAD_ARTIFACT', 'CONTEXT', 'CANDIDATE', 'CORE_ADMISSION',
          'EMIT', 'NATIVE_PROOF', 'EVALUATE')

def saved(path):
    raw = read(path)
    return {'path': str(path), **pin(raw)}, service(raw)

def saved_terminal(directory, stage):
    names = [stage+'.COMPLETED.original.json', stage+'.LAST_CACHED.original.json',
             stage+'.RECOVERY_OBSERVATION.original.json']
    paths = [directory/name for name in names] + sorted(directory.glob(stage+'.POLL_*.original.json'))
    found = []
    for path in paths:
        if not path.is_file(): continue
        identity, obj = saved(path)
        if obj.get('status') == 'completed': found.append((identity,obj))
    require(bool(found), 'no actual completed '+stage+' response')
    require(all(same(obj,found[0][1]) for _,obj in found), 'conflicting completed histories require explicit selection')
    return found[0]

def get_refs(proof, evaluation):
    for obj in (proof, evaluation):
        require(obj.get('contract_version') == CONTRACT and obj.get('status') == 'completed',
                'complete original official response')
    checks = proof['result']['checks']
    require(type(checks) is list and len(checks) == 1, 'one lowering claim')
    check = checks[0]
    require(check['claim'] == 'lowering_refinement' and check['status'] == 'proved',
            'UNKNOWN cannot authorize native result admission')
    result = evaluation['result']
    require(same(result['candidate_artifact'], check['subject']['native_artifact']) and
            same(result['baseline_artifact'], result['candidate_artifact']),
            'same native self baseline')
    require(result['outcome'] == 'unchanged' and result['adopted'] is False and
            all(result[k] is True for k in ('planned_workload_complete',
                'report_complete', 'termination_confirmed')), 'complete unchanged result')
    refs = {'native_evidence': check['evidence_artifact'], 'measurements': result['measurements'],
            'evaluation_receipt': result['evaluation_receipt'], 'cost_ledger': result['full_cost_ledger']}
    require(all(artifact_ref(x) for x in refs.values()), 'exact official artifact references')
    return refs

def next_request(artifact, previous=None):
    require(artifact_ref(artifact), 'actual ref')
    request = {'artifact': artifact, 'catalog_sha256': CATALOG, 'max_bytes': 65536}
    if previous is not None:
        require(previous.get('status') == 'completed' and
                previous.get('contract_version') == CONTRACT, 'completed page')
        value = previous['result']
        require(same(value['artifact'], artifact) and value['encoding'] == 'utf8' and
                type(value['content']) is str and 0 < len(value['content'].encode('utf8')) <= 65536,
                'full opaque UTF-8 page; do not parse scientific words in JS')
        require('next_cursor' in value, 'explicit cursor/EOF')
        if value['next_cursor'] is None: return None
        require(type(value['next_cursor']) is str and 0 < len(value['next_cursor']) <= 8192,
                'opaque cursor from prior original page')
        request['cursor'] = value['next_cursor']
    return request

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--service-root', action='append', default=[])
    p.add_argument('--batch-dir', action='append', default=[], help='NN=/absolute/directory')
    p.add_argument('--output', required=True)
    a = p.parse_args(); require(len(a.service_root) <= 8, 'bounded explicit roots')
    selected = {}; missing = []; records = []
    for value in a.batch_dir:
        number, path = value.split('=', 1); batch = int(number)
        require(0 <= batch < 24 and batch not in selected, 'unique explicit batch')
        selected[batch] = Path(path).resolve(strict=True)
    for batch in range(24):
        if batch in selected: continue
        paths = [Path(root).resolve(strict=True) / ('batch_%02d' % batch) for root in a.service_root]
        paths = list(dict.fromkeys(path for path in paths if path.is_dir()))
        if len(paths) == 1: selected[batch] = paths[0]
        else: missing.append({'batch': batch, 'reason': 'missing or ambiguous saved directory',
                              'candidates': [str(path) for path in paths]})
    output = Path(a.output); require(output.is_absolute(), 'absolute output')
    output.mkdir(exist_ok=False)
    fd = os.open(output.parent, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try: os.fsync(fd)
    finally: os.close(fd)
    for batch, directory in sorted(selected.items()):
        try:
            pp, proof = saved_terminal(directory, 'NATIVE_PROOF')
            ep, evaluation = saved_terminal(directory, 'EVALUATE')
            refs = get_refs(proof, evaluation)
            row = {'batch': batch, 'service_directory': str(directory),
                   'source_files': [pp, ep], 'artifacts': {}}
            for kind in KINDS:
                name = 'batch_%02d.%s.PAGE_000.REQUEST.json' % (batch, kind)
                request = next_request(refs[kind])
                identity = write_new(output / name, json_bytes(request))
                row['artifacts'][kind] = {'artifact': refs[kind], 'first_request': {'path': str(output / name), **identity},
                    'page_directory': 'batch_%02d/%s' % (batch, kind)}
            records.append(row)
        except (ValueError, FileNotFoundError, KeyError, TypeError) as exc:
            missing.append({'batch': batch, 'directory': str(directory),
                            'reason': type(exc).__name__ + ': ' + str(exc)})
    plan = {'schema': 'q13.capture-plan.recovery-v2', 'batches': records, 'missing': missing,
            'required_batches': 24, 'artifacts_per_batch': 4, 'page_cap': 128,
            'artifact_bytes_cap': 8 << 20, 'whole_reader_admission': False,
            'service_calls_performed': 0, 'native_calls_performed': 0,
            'EOF_rule': 'Save every request, initial response and all polls; follow actual next_cursor until explicit null; join opaque content bytes; verify whole ref SHA',
            'history_rule': 'Do not overwrite failed/UNKNOWN/wrong-baseline or unfinished operations',
            'u64_rule': 'Python exact integers; all output u64 as decimal strings',
            'performance_claim': False}
    write_new(output / 'CAPTURE_PLAN.json', json_bytes(plan))
    print(json_bytes({'state': 'plan_only', 'ready': len(records), 'missing': len(missing)}).decode(), end='')
    return 0

if __name__ == '__main__': sys.exit(main())

"""Collect immutable fixed-64 evidence and independently replay sampling only."""
from fractions import Fraction
from pathlib import Path
import hashlib
import json
import os
import tarfile

ROOT = Path('/home/qian-qi/work/wsp-fit53-new-schedules-20261204-v1')
OUT = ROOT / 'draw_once'
EXPECTED_RESULTS = 'c97409c73fa2c4dd7b9448d4e234185279da240828f8e7a9ba3f18b4ade27f56'
FIELDS = ('schema', 'deadline', 'initial_budget', 'target_tick', 'duration', 'drive',
          'reliability', 'read_price', 'read_delay', 'prior_distance', 'latency_price',
          'repair_price', 'failure_probability')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        while part := stream.read(1024 ** 2):
            h.update(part)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': h.hexdigest()}


def save_new(path, value):
    with path.open('xb') as stream:
        stream.write(encoded(value) + b'\n')
        stream.flush()
        os.fsync(stream.fileno())


def audit_sampling():
    schedules = json.loads((OUT / 'SCHEDULES.json').read_bytes())
    receipt = json.loads((OUT / 'DRAW_COMPLETE.json').read_bytes())
    inputs = json.loads((ROOT / 'INPUT_BINDING.json').read_bytes())
    protocol = json.loads((ROOT / 'artifacts/original_protocol').read_bytes())
    known = set(json.loads((ROOT / 'artifacts/known_schedule_hashes').read_bytes()))
    assert len(known) == 17076
    log = [json.loads(line) for line in (OUT / 'ENTROPY.jsonl').read_bytes().splitlines()]
    assert len(log) % 2 == 0
    accepted, seen, rejections = [], set(), []
    counts = {'iid': 0, 'ood': 0}
    for request_index in range(len(log) // 2):
        entropy, decision = log[2 * request_index:2 * request_index + 2]
        assert entropy['kind'] == 'entropy' and decision['kind'] == 'decision'
        assert entropy['request'] == decision['request'] == request_index
        domain = 'iid' if counts['iid'] < 32 else 'ood'
        assert entropy['domain'] == domain and counts[domain] < 32
        menus = protocol['train_domain' if domain == 'iid' else 'ood_domain']
        groups = [(name, menus[key]) for name, key in (
            ('duration', 'durations'), ('drive', 'drives'),
            ('reliability', 'reliabilities'), ('read_price', 'prices'), ('read_delay', 'delays'))]
        specs = [(name, choices) for name, choices in groups for _ in range(6)]
        specs.append(('prior_distance', protocol['prior_distances']))
        size = 1
        for _, choices in specs:
            assert len(choices) == len(set(choices))
            size *= len(choices)
        assert size == (36691771392 if domain == 'iid' else 417942208512)
        raw = bytes.fromhex(entropy['hex'])
        assert len(raw) == 32
        value = int.from_bytes(raw, 'little')
        if value >= 2**256 - 2**256 % size:
            assert decision['reason'] == 'integer_range_rejection'
            rejections.append(decision)
            continue
        rank = value % size
        assert rank == decision['rank']
        digits = [0] * len(specs)
        remaining = rank
        for i in range(len(specs) - 1, -1, -1):
            remaining, digits[i] = divmod(remaining, len(specs[i][1]))
        assert remaining == 0
        public = {'schema': 'joint-current-at-due-fixed-deadline-v1',
                  'deadline': 6, 'initial_budget': 3, 'target_tick': 6,
                  'latency_price': menus['latency_price'], 'repair_price': menus['repair_price'],
                  'failure_probability': menus['failure_probability']}
        for (name, choices), digit in zip(specs, digits, strict=True):
            if name == 'prior_distance':
                public[name] = float(choices[digit])
            else:
                public.setdefault(name, []).append(choices[digit])
        digest = sha(encoded(public))
        reason = 'known_history' if digest in known else 'within_batch_duplicate' if digest in seen else 'accepted'
        assert decision['reason'] == reason and decision['schedule13_sha256'] == digest
        if reason != 'accepted':
            rejections.append(decision)
            continue
        assert decision['ordinal'] == counts[domain] and decision['domain'] == domain
        row = schedules['worlds'][len(accepted)]
        assert row['domain'] == domain and row['ordinal'] == counts[domain]
        assert row['rank'] == rank and row['entropy_request'] == request_index
        assert {key: row['public'][key] for key in FIELDS} == public
        assert row['schedule13_sha256'] == digest
        assert row['public_json_sha256'] == sha(encoded(row['public']) + b'\n')
        accepted.append(digest)
        seen.add(digest)
        counts[domain] += 1
    assert counts == receipt['counts'] == {'iid': 32, 'ood': 32}
    assert len(accepted) == len(seen) == 64 and not seen.intersection(known)
    assert receipt['schedule_sha256'] == sha((OUT / 'SCHEDULES.json').read_bytes())
    assert receipt['entropy_log_sha256'] == sha((OUT / 'ENTROPY.jsonl').read_bytes())
    return {'status': 'PASS', 'entropy_records': len(log) // 2, 'accepted': counts,
            'rejections': rejections, 'known_history_count': len(known),
            'new_entropy_requests': 0, 'new_model_calls': 0,
            'known_overlap': 0, 'documented_unavailable_history': 512,
            'absolute_historical_nonoverlap_proven': False,
            'models': inputs['model_order']}


def main():
    result_raw = (OUT / 'evaluation/RESULTS.json').read_bytes()
    assert sha(result_raw) == EXPECTED_RESULTS
    results = json.loads(result_raw)
    stats = json.loads((OUT / 'STATISTICS.json').read_bytes())
    assert results['status'] == 'COMPLETE' and results['fully_completed'] is True
    assert len(results['native_calls']) == 256 and len(results['worlds']) == 64 and not results['failures']
    assert stats['results_sha256'] == EXPECTED_RESULTS
    audit = audit_sampling()
    save_new(OUT / 'INDEPENDENT_SAMPLING_AUDIT.json', audit)
    summary = {'status': 'COMPLETE', 'frozen_evaluation': pin(OUT / 'evaluation/RESULTS.json'),
               'statistics': pin(OUT / 'STATISTICS.json'), 'sampling_audit': pin(OUT / 'INDEPENDENT_SAMPLING_AUDIT.json'),
               'wall_seconds': results['wall_seconds'], 'self_cpu_seconds': results['self_cpu_seconds'],
               'child_cpu_seconds': results['child_cpu_seconds'], 'evidence_bytes': results['evidence_bytes_accounted'],
               'native_calls': 256, 'worlds': 64, 'model_worlds': 512, 'new_fits': 0,
               'primary_mean_benefit_qualified_both_domains': stats['primary_mean_benefit_qualified_both_domains'],
               'domains': {}}
    for domain in ('iid', 'ood'):
        rows = [row for row in results['worlds'] if row['domain'] == domain]
        model_rows = []
        for label in stats['models']:
            states = [row['model_state_summaries'][label] for row in rows]
            model_rows.append({'model': label, 'states': sum(row['states'] for row in rows),
                'native_negative_states': sum(row['native_negative_states'] for row in states),
                'native_unresolved_states': sum(row['native_unresolved_states'] for row in states),
                'independent_negative_states': sum(row['independent']['negative_states'] for row in states),
                'independent_unresolved_states': sum(row['independent']['unresolved_states'] for row in states),
                'native_all_state_noninferiority_worlds': sum(row['native_all_state_noninferiority'] for row in states),
                'independent_all_state_noninferiority_worlds': sum(row['independent']['all_state_noninferiority'] for row in states)})
        contrasts = []
        for contrast in stats['domain_results'][domain]['contrasts']:
            contrasts.append({key: value for key, value in contrast.items() if key != 'all_32_world_gains'})
        summary['domains'][domain] = {'states_per_model': sum(row['states'] for row in rows),
                                      'models': model_rows, 'contrasts': contrasts}
    save_new(OUT / 'SUMMARY.json', summary)
    files = sorted(p for p in OUT.rglob('*') if p.is_file())
    manifest = {'schema': 'hepta-fixed64-complete-remote-evidence-manifest-v1',
                'files': [pin(p) for p in files], 'complete_evidence_bytes': sum(p.stat().st_size for p in files)}
    save_new(OUT / 'EVIDENCE_MANIFEST.json', manifest)
    compact = ROOT / 'fixed64_compact_evidence.tar.gz'
    with tarfile.open(compact, 'x:gz') as archive:
        for p in sorted(ROOT.iterdir()):
            if p.is_file() and p.suffix in ('.py', '.md', '.json'):
                archive.add(p, arcname='source/' + p.name, recursive=False)
        for p in OUT.iterdir():
            if p.is_file():
                archive.add(p, arcname='evidence/' + p.name, recursive=False)
        archive.add(OUT / 'evaluation/RESULTS.json', arcname='evidence/RESULTS.json', recursive=False)
    print(json.dumps({'archive': pin(compact), 'summary': summary}, sort_keys=True))


if __name__ == '__main__':
    main()

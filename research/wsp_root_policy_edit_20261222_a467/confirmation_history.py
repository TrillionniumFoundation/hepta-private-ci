"""Prepare complete exposed-signature exclusion; no reward read or sampling."""
from pathlib import Path
import importlib.util
import json
import math
import common as c


def main():
    workspace = c.HERE.parent
    old = workspace/'neuron_audit/e6_transport_public/generate_confirmation.py'
    spec = importlib.util.spec_from_file_location('prior_confirmation_source', old)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    known = module.history()
    root = workspace/'neuron_audit/e6_transport_comparison_v1/fresh_generation/generation'
    manifest = c.load(root/'OUTPUT_MANIFEST.json')
    identity = next(row for row in manifest if row['name'] == 'ALL64_PUBLICS_BEFORE_GRAPHS.json')
    public_rows = json.loads(c.check(root/identity['name'], identity))
    additions = [row['signature'] for row in public_rows]
    assert len(known) == 4432 and len(additions) == 64
    assert not set(known) & set(additions)
    known += additions
    assert len(known) == len(set(known)) == 4496
    closure = workspace/'generator_recovery/original_confirmation64/source_closure'
    domain_path = closure/'selected/event/inputs/original_sources/joint_protocol.json'
    original = c.load(domain_path)
    fields = [('duration', 'durations'), ('drive', 'drives'), ('reliability', 'reliabilities'),
              ('read_price', 'prices'), ('read_delay', 'delays')]
    def belongs(signature, domain):
        v = json.loads(signature)
        if (v['schema'], v['deadline'], v['initial_budget'], v['target_tick']) != (
                'joint-current-at-due-fixed-deadline-v1', 6, 3, 6):
            return False
        return (all(len(v[k]) == 6 and all(x in domain[d] for x in v[k]) for k, d in fields)
                and v['prior_distance'] in original['prior_distances']
                and all(v[k] == domain[k] for k in ('latency_price', 'repair_price', 'failure_probability')))
    domains = {}
    for name, key in [('iid', 'train_domain'), ('ood', 'ood_domain')]:
        domain = original[key]
        nominal = len(original['prior_distances'])*math.prod(len(domain[d]) for _, d in fields)**6
        removed = sum(belongs(sig, domain) for sig in known)
        domains[name] = dict(original_domain=domain, Cartesian_public_count_before_history=nominal,
                             historical_Cartesian_members=removed,
                             nominal_Cartesian_count_after_history=nominal-removed)
    history = b''.join((json.dumps(value, ensure_ascii=False)+'\n').encode() for value in known)
    history_pin = c.save(c.HERE/'KNOWN4496.private.jsonl', history)
    report = dict(schema='hepta.root-policy-edit.confirmation-history.v1', known_count=4496,
        archive_signature_only=True, candidate_reselection=False, new_worlds=0,
        historical_payoffs_read=False, history=history_pin, domains=domains,
        prior_distances=original['prior_distances'], original_protocol=c.pin(domain_path.read_bytes()),
        history_loader_source=c.pin(old.read_bytes()), second64_publics=c.pin((root/identity['name']).read_bytes()),
        actual_sampling_target='PCG64 pushforward of independent uniform 128-bit seeds, conditioned on not in fixed known set',
        Cartesian_counts_are_nominal_support_not_uniformity_proof=True,
        peers_retained=True, entropy_calls=0)
    c.save(c.HERE/'HISTORY_RECEIPT.json', report)
    print(dict(known_count=4496, domains=domains, new_worlds=0))


if __name__ == '__main__':
    main()

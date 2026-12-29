"""Extract public field expectations and fixed digests from existing frozen packages."""
import argparse
import hashlib
import json
from pathlib import Path

FIRST = {
    'verified87.json': 'afd13d45f07d8e736c685eb938452c5e3d58ce3ebf57130d54f7c353f7ae5df8',
    'sources87.json': 'c0d2917ed9666b61e751475a986457643e410dfe079bc6da608d184acfa30a2c',
    'verify87.py': 'f9565e6a93b8bdc82f7e604570c0fb49782527dddc5a63b35709e1577e7fc635',
    'sources87.py': '5400f8e0d6a1295c268e4244fbd0de70edcb23329577cc0b25e206ed72a2e946',
}
SECOND = {
    'verify97.py': '8d9ed39fd1ed3726038f130545f1d70e4aee1fe86a2aa0aca37ca48a7b1ae884',
    'exchange97.py': '97d2302727a39e7aa0ff59221bc37a32d06ff5f5ad4b88353233ab93c2bc6dbf',
    'relay97.py': '6a4e0208641d38659edccba2962e262a6b6662b6009e1e5762bc699b0f76589c',
    'built.json': '9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be',
    'build-verified97.json': '793effbc403b204cd148e64f1b0e584afcbac84d63aa4d16c49cd901d5f53090',
    'calibrated97.json': '26bf735ece2d8f12f5218db091c3426a2e8f29b90198e3c6dc24d2589906b900',
}
FIELDS = (
    'passed failed filtered marker_count population_calls journal_frames population_trace_sha256 '
    'route_observed deliveries first_capture next_capture stop_dispatched plain_restored_source '
    'old_receipt_invalid provider_requests dropped_caller_exit fresh_caller_read isolated_copy_exit '
    'isolated_copy terminal_recovered_from_copy window_ms prior_restarts rev3_after_restart_denied '
    'explicit_fixture_revision fifth_previous_h2 fifth_reopened rev5_replay_denied'
).split()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def projection(prior, receiver):
    docs = {}
    for directory, pins in ((prior,FIRST),(receiver,SECOND)):
        for name, expected in pins.items():
            raw = (directory/name).read_bytes()
            if sha(raw) != expected:
                raise ValueError('frozen input mismatch')
            if name.endswith('.json'):
                docs[name] = json.loads(raw)
    earlier = {}
    for item in docs['verified87.json']['records']:
        if item['name'] in ('native86revoke','native86fresh'):
            earlier[item['case']] = dict(selector=item['selector'],phases={k:item[k] for k in FIELDS},
                caller_sha256=item['caller_sha256'], report_sha256=item['relay_report_sha256'],
                test_binary=item['test_binary_sha256'])
    commands = {}
    run = receiver/'runs/cli_only_97'
    for entry in (run/'process').glob('*.json'):
        data = entry.read_bytes()
        info = json.loads(data)
        sub = 'prime' if entry.stem.startswith(('init-', 'bootstrap')) else 'normal'
        output = (run/sub/entry.name).read_bytes()
        if info['exit'] != 0 or info['output_bytes'] != len(output) or info['output_sha256'] != sha(output):
            raise ValueError('frozen invocation')
        commands[entry.stem] = dict(action=info['command'], entry_sha256=sha(data), bytes=len(output),
                                    output_sha256=sha(output), exit=info['exit'])
    if len(commands) != 14 or set(earlier) != {'revoked','fifth'}:
        raise ValueError('frozen denominator')
    sources = docs['sources87.json']
    return dict(data_sources={**FIRST, **SECOND}, earlier=earlier, calibration=docs['calibrated97.json'],
                old_receiver=docs['verified87.json']['chain_source'], commands=commands,
                revised_blobs={k:sources['files'][k]['candidate']['git_blob'] for k in sources['changed']},
                cargo_lock=sources['files']['codex-rs/Cargo.lock']['shared']['sha256'],
                fleet_revision=sources['fleet_dependency_revision'], declared_tree=sources['candidate_tree'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prior', type=Path)
    parser.add_argument('receiver', type=Path)
    args = parser.parse_args()
    print(json.dumps(projection(args.prior,args.receiver),indent=2,sort_keys=True))

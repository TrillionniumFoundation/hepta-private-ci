"""Bounded post-hoc saved E6 chain check; no Actor/DP/forward PMF."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import resource
import signal
import struct
import sys
import tempfile
import time
import zipfile


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def run(input_path, artifact_path):
    started = time.process_time()
    counts = {'reused_probability_scalars': 0, 'parent_chain_nodes': 0,
              'parent_chain_edges': 0, 'secondary_edges_read': 0,
              'saved_PMF_transformations': 0, 'new_Actor_calls': 0,
              'new_DP_calls': 0, 'new_forward_PMF_calls': 0,
              'new_probability_closures': 0, 'new_worlds': 0, 'weight_edits': 0}
    report = {'schema': 'hepta-saved-wait-chain-certificate-v1', 'completed': False,
              'counts': counts, 'posthoc_mechanism_audit': True}
    try:
        packed = input_path.read_bytes()
        assert len(packed) == 727420
        assert sha(packed) == 'fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94'
        result_raw = (artifact_path / 'RESULT.json').read_bytes()
        assert sha(result_raw) == 'c96ba1080c4ca1b0975b5058c0b64a7bc9ecfe1ab56e57cfd441e7557144a57a'
        result = json.loads(result_raw)
        with zipfile.ZipFile(input_path) as z, tempfile.TemporaryDirectory(prefix='saved-wait-chain-') as temp:
            temporary = Path(temp)
            for name in ('evidence_decode.py', 'evidence.py', 'quantize.py', 'io_tools.py', 'support_evidence.py'):
                (temporary / name).write_bytes(z.read('code/' + name))
            sys.path.insert(0, str(temporary))
            import evidence_decode as decode
            import support_evidence as support
            scalars = []
            layout = json.loads(z.read('CLOSURE_LAYOUT.private.json'))
            for ordinal, part in enumerate(layout['parts']):
                raw = z.read(part['file'])
                assert sha(raw) == part['sha256'] and len(raw) == part['bytes']
                first, values = decode.slots(raw)
                assert first == ordinal * 209 and all(len(row) == 1 for row in values)
                scalars.extend(row[0] for row in values)
            assert len(scalars) == 833
            counts['reused_probability_scalars'] = len(scalars)
            nodes = layout['nodes']
            policy = json.loads(z.read('POLICIES.private.json'))['inherited_policies']['e6']
            words = bytes.fromhex(policy['hex'])
            assert len(words) == policy['bytes'] == len(nodes) == 396
            assert sha(words) == policy['sha256'] == '9e252639bb7b7e177b824edca01438c934dc39ceb4082a6a4253c7289fb8dc8b'
            world = json.loads(gzip.decompress(z.read('world.json.gz')))
            assert world['root'] == 0 and world['public']['target_tick'] == 6
            chain, source = [], 0
            while True:
                assert len(chain) < 7 and source not in chain
                row = nodes[source]
                state = world['states'][row['state']]
                assert row['tick'] == state['tick'] == len(chain)
                assert state['history'] == [] and state['pending'] is None
                assert state['submitted'] is None and state['terminal'] is False
                assert all(world['masks'][row['state']][a] for a in (0, 4, 5))
                chain.append(source)
                counts['parent_chain_nodes'] += 1
                action = words[source]
                if action in (0, 4, 5):
                    break
                assert action == 1, 'no substitute for the frozen WAIT-chain test'
                edges = row['edges'][str(action)]
                assert len(edges) == 1
                edge = edges[0]
                assert scalars[edge['probability_index']] == 1
                child = edge['child']
                assert child > source and nodes[child]['tick'] == row['tick'] + 1
                assert F(nodes[child]['fee']) >= F(row['fee'])
                counts['parent_chain_edges'] += 1
                source = child
            assert len(chain) == 7 and action == 4
            terminal_action = action
            fee = F(nodes[chain[-1]]['fee']) - F(nodes[chain[0]]['fee'])
            assert fee == F(3602879701896397, 72057594037927936)
            primary_p = [scalars[nodes[i]['positive_index']] for i in chain]
            assert all(p == primary_p[0] for p in primary_p)
            independent = world['raw_laws']['independent']
            secondary_p = [F(float(independent['posterior'][nodes[i]['state']])) for i in chain]
            assert all(p == secondary_p[0] for p in secondary_p)
            for i, j in zip(chain, chain[1:]):
                row = independent['edges'][nodes[i]['state']][0]
                assert len(row) == 1
                probability, child_state, edge_fee = row[0]
                assert F(float(probability)) > 0 and child_state == nodes[j]['state']
                assert F(nodes[i]['fee']) + F(float(edge_fee)) == F(nodes[j]['fee'])
                counts['secondary_edges_read'] += 1
            for law in ('learned_exact', 'archived_independent'):
                old = decode.pmf(z.read('PMF_' + law + '_e6.private.bin'))
                pin = result['metrics'][law]['support_safe']['PMF']
                raw = (artifact_path / pin['file']).read_bytes()
                assert sha(raw) == pin['sha256'] and len(raw) == pin['bytes']
                new = support.decode_pmf(raw)
                assert all(calls == len(chain) for _, calls in old)
                assert {(reward + fee, 1): prob for (reward, _), prob in old.items()} == new
                counts['saved_PMF_transformations'] += 1
            report.update(completed=True, nodes=len(chain), continuation_calls=len(chain)-1,
                terminal_action=terminal_action, common_deadline_tick=6,
                exact_saved_probability_constant_both_laws=True,
                all_history_empty=True, all_pending_and_submitted_absent=True,
                total_fee=str(fee), exact_J_gain=str(F(5, 4)*fee+F(6, 100)),
                chain_index_bytes_sha256=sha(b''.join(struct.pack('<I',i) for i in chain)),
                scope='one previously exposed root; reference-law and saved-PMF identity only')
    except Exception as exc:
        report['failure_type'] = type(exc).__name__
    finally:
        report['CPU_seconds'] = time.process_time() - started
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--input', type=Path, required=True)
    p.add_argument('--artifacts', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    assert not args.output.exists()
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    signal.alarm(20)
    answer = run(args.input, args.artifacts)
    with args.output.open('x') as stream:
        json.dump(answer, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(answer, sort_keys=True))

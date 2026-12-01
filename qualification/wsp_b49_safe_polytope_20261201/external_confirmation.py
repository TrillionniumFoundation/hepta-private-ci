"""Execute the previously registered fifteenth arm on the unchanged existing draw."""
import base64
import copy
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback
import zipfile

import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def main(context, checkpoint_b64):
    started = time.process_time(); output = Path.cwd()/'evidence'; output.mkdir(exist_ok=False)
    try:
        root = Path(context['original_analysis_root'])
        code = root/'input/source/wsp_analytic_belief_confirm_20261201'
        sys.path.insert(0, str(code)); sys.path.insert(0, str(root/'input/original/authenticated_v1/044/outer/source/reference'))
        import readback
        import data_contract as dc
        import value_graph as vg
        protocol = context['registered_protocol']
        assert digest((root/'aggregate/SEEDS.private.bin').read_bytes()) == protocol['shared_seed_file_sha256']
        verified = json.loads((root/'aggregate/INDEPENDENT_READBACK.json').read_text())
        assert verified['status'] == 'COMPLETE_INDEPENDENT_SOURCE_AND_EXACT_READBACK' and verified['worlds'] == 512
        raw = base64.b64decode(checkpoint_b64)
        assert digest(raw) == protocol['checkpoint_sha256'] == '5868f3ed9ea1a3c3a14999f6f03b2c848cdaae2e2b2ececb259005e448db3827'
        (output/'B49_ACTION_REPAIR.MODEL.json.gz').write_bytes(raw)
        edited = json.loads(gzip.decompress((output/'B49_ACTION_REPAIR.MODEL.json.gz').read_bytes()))
        keep_raw = (root/'input/candidates/KEEP.MODEL.json.gz').read_bytes()
        assert digest(keep_raw) == 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
        keep_model = json.loads(gzip.decompress(keep_raw)); original_head = dc.head(keep_model); head = dc.head(edited)
        restored = copy.deepcopy(edited); restored['network']['w2'][3] = keep_model['network']['w2'][3]
        restored['network']['b2'][3] = keep_model['network']['b2'][3]
        assert dc.canonical(restored) == dc.canonical(keep_model)
        assert head[:3].tobytes() == original_head[:3].tobytes()
        delta_squared = sum(((F(float(a))-F(float(b)))**2 for a, b in zip(head[3], original_head[3])), F(0))
        radius_squared = sum((F(float(v))**2 for v in original_head[:3].flat), F(0))/4
        assert 0 < delta_squared <= radius_squared
        originals = [json.loads(line) for line in (root/'aggregate/OBSERVATIONS.jsonl').read_text().splitlines()]
        member_pins = json.loads((root/'aggregate/COMPLETE_MEMBER_PINS.json').read_text())
        assert [x['ordinal'] for x in originals] == list(range(512))
        observations = []; total_states = 0
        for ordinal, meta in enumerate(originals):
            prefix = f'world_{ordinal:03}'
            folder = root/'aggregate'/prefix
            for name in ('graph.private.json.gz', 'inputs.private.npz', 'evaluations.private.npz'):
                data = (folder/name).read_bytes(); pin = member_pins[prefix+'/'+name]
                assert len(data) == pin['bytes'] and digest(data) == pin['sha256']
            graph_raw = gzip.decompress((folder/'graph.private.json.gz').read_bytes())
            assert digest(graph_raw) == meta['graph_sha256']; graph = json.loads(graph_raw)
            with np.load(folder/'inputs.private.npz', allow_pickle=False) as arrays:
                h = arrays['hidden'].copy(); old_scores = arrays['KEEP_scores'].copy()
            assert vg.strict_scores(original_head, h)[0].tobytes() == old_scores.tobytes()
            scores = vg.strict_scores(head, h)[0]
            assert scores[:, :4].tobytes() == old_scores[:, :4].tobytes()
            masks = np.asarray(graph['masks'], dtype=bool)
            old = np.where(masks, old_scores, -np.inf).argmax(1)
            actions = np.where(masks, scores, -np.inf).argmax(1)
            baseline = readback.policy_values(graph, old)
            values = readback.policy_values(graph, actions)
            with np.load(folder/'evaluations.private.npz', allow_pickle=False) as arrays:
                assert np.array_equal(old, arrays['KEEP_actions'])
                assert all(float(v) == x for v, x in zip(baseline, arrays['KEEP_values']))
            negative_advantages = 0
            for i, a in enumerate(actions):
                q = F(graph['terminal'][i][a]) if int(a) in (0, 4, 5) else sum(
                    (F(p)*(baseline[j]-F(fee)) for p, j, fee in graph['edges'][i][int(a)-1]), F(0))
                negative_advantages += int(q < baseline[i])
            gain = values[graph['initial']]-baseline[graph['initial']]
            observations.append({'ordinal': ordinal, 'domain': meta['domain'], 'graph_sha256': meta['graph_sha256'],
                'states': len(h), 'root_gain_exact': str(gain), 'root_gain': float(gain),
                'KEEP_utility': float(baseline[graph['initial']]), 'B49_utility': float(values[graph['initial']]),
                'changed_actions': int(np.sum(actions != old)),
                'negative_KEEP_advantage_states': negative_advantages,
                'worse_value_states': sum(v < b for v, b in zip(values, baseline))})
            np.savez_compressed(output/f'world_{ordinal:03}.private.npz', scores=scores,
                actions=actions.astype(np.uint8), values=np.array([float(v) for v in values]))
            total_states += len(h)
        stats = {}
        for domain in ('IID', 'OOD'):
            rows = [x for x in observations if x['domain'] == domain]; assert len(rows) == 256
            gains = [F(x['root_gain_exact']) for x in rows]; average = math.fsum(float(x) for x in gains)/256
            stats[domain] = {'n': 256, 'mean_gain': average, 'mean_gain_exact': str(sum(gains, F(0))/256),
                'mean_utility': math.fsum(x['B49_utility'] for x in rows)/256,
                'wins': sum(x > 0 for x in gains), 'ties': sum(x == 0 for x in gains), 'losses': sum(x < 0 for x in gains),
                'declines_below_minus_0_05': sum(x < -F(1, 20) for x in gains),
                'minimum_gain': float(min(gains)), 'maximum_gain': float(max(gains)),
                'paired_Hoeffding_lower_alpha_0_005': average-protocol['bound'][domain]*math.sqrt(2*math.log(200)/256),
                'changed_actions': sum(x['changed_actions'] for x in rows),
                'negative_KEEP_advantage_states': sum(x['negative_KEEP_advantage_states'] for x in rows),
                'worse_value_states': sum(x['worse_value_states'] for x in rows)}
        result = {'status': 'COMPLETE_PRE_REGISTERED_B49_EXTERNAL_CONFIRMATION', 'worlds': 512, 'states': total_states,
            'checkpoint_sha256': digest(raw), 'checkpoint_uncompressed_sha256': digest(gzip.decompress(raw)),
            'shared_seed_sha256': protocol['shared_seed_file_sha256'], 'only_B49_parameters_changed': True,
            'exact_delta_squared': str(delta_squared), 'exact_radius_squared': str(radius_squared),
            'within_exact_shared_L2_budget': True, 'statistics': stats,
            'positive_mean_gate': all(stats[d]['paired_Hoeffding_lower_alpha_0_005'] > 0 for d in stats),
            'adopted': False, 'family_error_budget': .01, 'combined_primary_plus_appendix_family_error_budget': .06,
            'SIGN_nonnegative_theorem_applied_to_B49': False, 'new_worlds': 0, 'gradient_steps': 0,
            'candidate_tuning_after_primary_results': False, 'prior_14_arm_protocol_unchanged': True,
            'cpu_seconds': time.process_time()-started, 'raw_model_law_only': True, 'market_return_claim': False}
        (output/'RESULT.json').write_text(json.dumps(result, indent=2)+'\n')
        (output/'OBSERVATIONS.private.json').write_text(json.dumps(observations, indent=2)+'\n')
        (output/'REGISTERED_PROTOCOL.json').write_text(json.dumps(protocol, indent=2)+'\n')
        print(json.dumps({k: v for k, v in result.items() if k not in ('exact_delta_squared', 'exact_radius_squared')}), flush=True)
    except BaseException:
        (output/'FAILURE.txt').write_text(traceback.format_exc())
    finally:
        members = {p.name: {'bytes': p.stat().st_size, 'sha256': digest(p.read_bytes())} for p in output.iterdir() if p.is_file()}
        (output/'MANIFEST.json').write_text(json.dumps(members, indent=2)+'\n')
        with zipfile.ZipFile(Path.cwd()/'B49_APPENDIX_RAW.zip', 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in sorted(output.iterdir()): archive.write(path, path.name)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    os.umask(0o077)
    main(APPENDIX_CONTEXT, B49_CHECKPOINT_B64)

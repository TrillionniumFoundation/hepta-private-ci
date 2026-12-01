"""Run one fixed block of the unchanged scientific confirmation on Kaggle.

The exact controller diff is retained. Only experiment identity, presealed
entropy transport, batch selection and final aggregation placement change.
"""
import difflib
import hashlib
import json
from pathlib import Path
import sys
import traceback


EXPERIMENT = 'hepta-native-belief-confirm-20261201-3fa9-cloud-b'


def transform(source):
    original = source

    def replace(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)

    replace("    seeds=os.urandom(512*32);(output/'SEEDS.private.bin').write_bytes(seeds)",
            "    seeds=PRESEALED_SEEDS.read_bytes(); assert len(seeds)==512*32\n"
            "    assert digest(seeds)==PRESEALED_SHA256\n"
            "    (output/'SEEDS.private.bin').write_bytes(seeds)")
    replace('        for batch in range(8):',
            '        for batch in (CLOUD_BATCH_INDEX,):')
    replace('hepta-native-belief-confirm-20261201-3fa9/{domain}/{index}',
            EXPERIMENT + '/{domain}/{index}')
    begin = source.index('        statistics={};events={}\n')
    end = source.index('    except BaseException:\n', begin)
    source = source[:begin] + """        result={'status':'COMPLETE_FROZEN_CLOUD_BATCH','experiment_id':CLOUD_EXPERIMENT,
            'batch':CLOUD_BATCH_INDEX,'worlds':len(observations),'states':all_states,
            'all_state_structural_gate':True,'independent_stopping_path_check':path_totals,
            'native_matches_oracle_sign_all_words':all(r['native_matches_oracle_sign_words'] for r in observations),
            'compiled_probability_equals_direct_source_noedit_all_words':True,
            'new_hidden_source_work':vg.WORK,'exact_policy_DP_passes':64*len(protocol['arms']),
            'self_cpu_seconds':time.process_time()-start_cpu,
            'native_child_cpu_seconds':math.fsum(r['child_cpu_seconds'] for r in native_runs),
            'wall_seconds':time.monotonic()-start_wall,'candidate_pins':pins,
            'protocol_commit':protocol_commit,'production_adoption':False,
            'pure_weight_edit_success_claim':False,'epistemic_transition_uncertainty_coverage':False}
""" + source[end:]
    replace("    return result['status']=='COMPLETE_FROZEN_INDEPENDENT_CONFIRMATION'",
            "    return result['status']=='COMPLETE_FROZEN_CLOUD_BATCH'")
    assert 'os.urandom(' not in source
    patch = ''.join(difflib.unified_diff(original.splitlines(True), source.splitlines(True),
                                        fromfile='frozen-confirm.py', tofile='cloud-block-controller.py'))
    return source, patch


def run(root, batch, destination, request_id):
    assert 0 <= batch < 8
    seal = json.loads((root / 'DURABLE_INPUT_SEAL.json').read_text())
    assert seal['experiment_id'] == EXPERIMENT and seal['entropy_calls'] == 1
    for name, expected in seal['members'].items():
        raw = (root / name).read_bytes()
        assert len(raw) == expected['bytes']
        assert hashlib.sha256(raw).hexdigest() == expected['sha256']
    frozen = root / 'source/wsp_analytic_belief_confirm_20261201'
    source = (frozen / 'confirm.py').read_text()
    manifest = json.loads((frozen / 'SOURCE_MANIFEST.json').read_text())
    assert hashlib.sha256(source.encode()).hexdigest() == manifest['confirm.py']['sha256']
    adapted, patch = transform(source)
    destination.mkdir(parents=True, exist_ok=False)
    (destination / 'CONTROLLER_PATCH.diff').write_text(patch)
    (destination / 'DURABLE_INPUT_SEAL.json').write_bytes((root / 'DURABLE_INPUT_SEAL.json').read_bytes())
    (destination / 'CONTROLLER_PROTOCOL.json').write_bytes((root / 'source/wsp_analytic_belief_cloud_confirm_20261201/PROTOCOL.json').read_bytes())
    namespace = {'__name__':'hepta_frozen_cloud_batch','__file__':str(frozen / 'confirm.py'),
                 'PRESEALED_SEEDS':root / 'SEEDS.private.bin','PRESEALED_SHA256':seal['seeds_sha256'],
                 'CLOUD_BATCH_INDEX':batch,'CLOUD_EXPERIMENT':EXPERIMENT}
    exec(compile(adapted, str(frozen / 'confirm.py') + '[cloud transport]', 'exec'), namespace)
    (root / 'programs/native_belief').chmod(0o700)
    namespace['run'](root / 'original', root / 'candidates', root / 'programs',
                     root / 'prior_confirmation', destination / 'run', seal['protocol_commit'])
    result = json.loads((destination / 'run/RESULT.json').read_text())
    result['request_id'] = request_id
    result['adapted_controller_sha256'] = hashlib.sha256(adapted.encode()).hexdigest()
    result['frozen_controller_sha256'] = hashlib.sha256(source.encode()).hexdigest()
    (destination / 'BATCH_STATUS.json').write_text(json.dumps(result, indent=2) + '\n')
    assert result['status'] == 'COMPLETE_FROZEN_CLOUD_BATCH' and result['worlds'] == 64
    rows = [json.loads(line) for line in (destination / 'run/OBSERVATIONS.jsonl').read_text().splitlines()]
    assert [r['ordinal'] for r in rows] == list(range(batch*64, batch*64+64))


def provider_main(root, batch, destination, request_id):
    try:
        run(root, batch, destination, request_id)
    except BaseException:
        destination.mkdir(parents=True, exist_ok=True)
        (destination / 'FAILURE.json').write_text(json.dumps({'status':'FAILED_PRESERVED_PREFIX',
            'experiment_id':EXPERIMENT,'request_id':request_id,'batch':batch,
            'error':traceback.format_exc(),'new_entropy_draw':False}, indent=2) + '\n')
    finally:
        # Provider COMPLETE means artifact publication, not scientific success.
        files = [{'path':str(p.relative_to(destination)), 'bytes':p.stat().st_size,
                  'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(destination.rglob('*')) if p.is_file() and p.name != 'MANIFEST.json']
        manifest = {'schema':'hepta-artifact-manifest-v1','request_id':request_id,'files':files}
        (destination / 'MANIFEST.json').write_text(json.dumps(manifest, indent=2) + '\n')
        print(json.dumps({'request_id':request_id,'artifact_members':len(files),
                          'scientific_success':not (destination / 'FAILURE.json').exists()}), flush=True)


if __name__ == '__main__':
    provider_main(Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])

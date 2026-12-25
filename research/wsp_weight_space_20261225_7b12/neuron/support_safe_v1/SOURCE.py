"""Pinned, bounded private-input support-safe launcher; standard library only."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import zipfile

PROTOCOL = json.loads('{"CPU_hard":520,"CPU_soft":500,"address_space_bytes":2147483648,"alpha":"19/20","closure_layout":{"bytes":71581,"sha256":"cd59fd3e90f8f9f8a02fa741bb69d7eee30895ce42045b8806a04a779329f625"},"closure_parts":[{"bytes":218993,"file":"CLOSURE_PART0.private.bin","sha256":"eb2bf7e7cc0a1fda489a94b619697996be926fa48946d0b0484767a8bb54fa51"},{"bytes":352520,"file":"CLOSURE_PART1.private.bin","sha256":"519756771782b067e076440cacd6bfc5a4c3a47e9946e8696a9b2b335f257e0d"},{"bytes":410547,"file":"CLOSURE_PART2.private.bin","sha256":"3853028734bfd1a5794724f571e639208848fe9f46c95b43ea97c24a729c9ea0"},{"bytes":575270,"file":"CLOSURE_PART3.private.bin","sha256":"ef1a1911b2723ebdbc02f65fea5bdbe8277c016bd785591d4e8e1542b45907b2"}],"collect_maximum_bytes":67108864,"control_edges":437,"control_nodes":396,"gamma":"1/4","inclusive_call_cost":"1/100","inherited_PMFS":{"PMF_archived_independent_e6.private.bin":{"bytes":96,"sha256":"0229769c221f886e0816fc736d775b77e514b599f6c4a43b2f65824b4e41fe4d"},"PMF_archived_independent_global.private.bin":{"bytes":117,"sha256":"3528e0e0cf7d39fcea7d9b760a2a29d2e091f206f4fb0751754a173b2ce15660"},"PMF_archived_independent_stop.private.bin":{"bytes":34,"sha256":"95a59f17c43d28cceb1587ca45318523b95c788bba606d298a8d442600a24d2e"},"PMF_learned_exact_e6.private.bin":{"bytes":4183,"sha256":"9069d68688f542cd4783739223e7f463650ff27c94203fde19211d1712bd3ab7"},"PMF_learned_exact_global.private.bin":{"bytes":4246,"sha256":"68b2c664d799ac07247e9e4c74f0fb04d4bf00b3cd7e8905e0637c32543924d1"},"PMF_learned_exact_stop.private.bin":{"bytes":34,"sha256":"95a59f17c43d28cceb1587ca45318523b95c788bba606d298a8d442600a24d2e"}},"input_archive":{"bytes":727420,"sha256":"fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94"},"input_files":29,"input_manifest":{"bytes":3387,"sha256":"f3c5d98e15e487ca3a4c2dd668b08f24d505e9142296e1fbc23dd4c551d37ff5"},"input_uncompressed_bytes":2227641,"key_list":{"bytes":17424,"sha256":"8da638971815c84cc05ea390c8d7b18688255a453a710d15f13143acf800bdfe"},"maximum_science_bytes":18999968,"maximum_single_scientific_file_bytes":1639320,"maximum_with_attestations_and_logs":35908256,"old_policy_family":{"bytes":311451,"sha256":"86ec45ee9613cdbb31fdc0bc40a1ca8aafc12bd6f631c39f6490995f2c3bc30c"},"optimization_DPs":1,"original_CVaR_constrained_NDU_optimum_claim":false,"original_program":{"bytes":115164,"sha256":"704b98950580cdff49f406718e6411b5b2265a9848897fdb3184de7f43ac52c8"},"parent_policy_sha256":"9e252639bb7b7e177b824edca01438c934dc39ceb4082a6a4253c7289fb8dc8b","parent_safe_extension_sha256":"fc672bb9fae300eb7a3a85a98a73b5b0d6218b06074c0b15b08442645601be67","physical_compute_price":"unknown","population_quality_claim":false,"primary_optimization":"lexicographic mean, minus inclusive calls, then smallest action index","prior_baseline_call_count":7,"provenance":{"bytes":1510,"sha256":"e685d0fc0544c9c720ec4a30d258dceea95ce09e073b04e6b93c30134ac62b45"},"request_id":"wsp25-7b12-support-safe-real-v1","root_PMF_replays":4,"router_artifacts":["SUMMARY.json","RESULT.json","CANDIDATE.private.json","VALUES_LAYOUT.private.json","VALUES_PART0.private.bin","VALUES_PART1.private.bin","VALUES_PART2.private.bin","VALUES_PART3.private.bin","VALUES_PART4.private.bin","VALUES_PART5.private.bin","VALUES_PART6.private.bin","VALUES_PART7.private.bin","PMF_learned_exact_parent_safe_extension.private.bin","PMF_learned_exact_support_safe.private.bin","PMF_archived_independent_parent_safe_extension.private.bin","PMF_archived_independent_support_safe.private.bin","LAUNCH_INTENT.json"],"safe_terminal_atom_bound":108,"schema":"hepta-support-safe-real-contract-v1","scientific_artifacts":["SUMMARY.json","RESULT.json","CANDIDATE.private.json","VALUES_LAYOUT.private.json","VALUES_PART0.private.bin","VALUES_PART1.private.bin","VALUES_PART2.private.bin","VALUES_PART3.private.bin","VALUES_PART4.private.bin","VALUES_PART5.private.bin","VALUES_PART6.private.bin","VALUES_PART7.private.bin","PMF_learned_exact_parent_safe_extension.private.bin","PMF_learned_exact_support_safe.private.bin","PMF_archived_independent_parent_safe_extension.private.bin","PMF_archived_independent_support_safe.private.bin"],"secondary_probability_use_after_candidate_freeze":true,"source_files":{"CONTRACT.zh.md":{"bytes":5751,"sha256":"710a971d58a5878f2bb57d379bafc0e6d0e87e3cb5cc1d3377f32bb3466e8304"},"driver.py":{"bytes":12791,"sha256":"5bba58b444e410c6a18f505f6446ed812b6b34021a5fd6d465df92d94f5a173d"},"freeze.py":{"bytes":11186,"sha256":"bfc3205c54906fa80a33a223c2a4f4a714f42898f0f6b0efffc16d07dec6dd67"},"input_contract.py":{"bytes":3222,"sha256":"279bcf181b27db413cb0fee8ee14929435f74e7575327df54c6cb26ad5061601"},"launcher.py.in":{"bytes":3945,"sha256":"c3e391db3fc84968d7d789d5a41cd4db1186d8cbb97a1766a474c446346b547c"},"qualify.py":{"bytes":9892,"sha256":"99ee20fd784ac9cf25010d5c2722bebef785238bb2b2c497907af8a14ca50411"},"qualify_bootstrap.py":{"bytes":3176,"sha256":"fe2b6bc5aecf2147ad8eea8bdbca4f3a21b490aa1ed3ab88dda3d32c251de2d1"},"solver.py":{"bytes":4979,"sha256":"608221eb9b78d4a9ad96b450ad6824e006ae5eefbdf1439e1d75530d89943eb4"},"support_evidence.py":{"bytes":3185,"sha256":"4930b00cb87c916a52ff88141ea20ea2ae63bd8e03eca7f4edddbf3ea7b2312c"}},"static_output_preflight":{"bytes":627,"sha256":"5b5907683b2546aaf17d387392a9511dc4868668241ef4cbc392ed53a44fb1b8"},"status_at_freeze":"zero real support-safe optimization or new-policy PMF executions","synthetic_protocol":{"bytes":875,"sha256":"5d161f0c4956e3ed8ea7e5f577d88782f0a629be3ec74b7729c1a45210afdd5c"},"synthetic_qualification":{"bytes":1592,"sha256":"b302e51bd7ca79f155944e5629f846ba516a409c6e67cee6d45a79f50597fb2d"},"terminal_loss_cap":"75660473739824333/72057594037927936","wall_alarm":540,"world":{"bytes":9385,"sha256":"9fb615df35aefefc6bee1c24ea99f0a823695eb2e123b5fd308f682c26e35260"}}\n')


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def intent(value):
    target = Path('LAUNCH_INTENT.json')
    temporary = Path('LAUNCH_INTENT.json.tmp')
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert len(raw) <= 65536
    with temporary.open('xb') as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    os.replace(temporary, target)
    descriptor = os.open('.', os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def bootstrap():
    started = False
    intent(dict(schema='hepta-support-safe-launch-intent-v1', phase='before_preparation',
                request_id=PROTOCOL['request_id'], scientific_invocation_bounds=[0, 0]))
    try:
        assert not sys.flags.optimize, 'normal Python assertion mode required'
        source = Path('../inputs/SUPPORT_INPUT.private.zip')
        assert not source.is_symlink() and source.stat().st_size <= 4 * 1024**2
        raw = source.read_bytes()
        assert pin(raw) == PROTOCOL['input_archive']
        folder = Path('.support_safe_stage')
        folder.mkdir(exist_ok=False)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            assert len(archive.infolist()) == PROTOCOL['input_files'] <= 64
            assert sum(item.file_size for item in archive.infolist()) == PROTOCOL['input_uncompressed_bytes'] <= 8 * 1024**2
            manifest_raw = archive.read('MANIFEST.json')
            assert pin(manifest_raw) == PROTOCOL['input_manifest']
            manifest = json.loads(manifest_raw)['files']
            assert len(archive.infolist()) == len(manifest) + 1
            assert set(archive.namelist()) == set(manifest) | {'MANIFEST.json'}
            for name, expected in manifest.items():
                relative = Path(name)
                assert not relative.is_absolute() and '..' not in relative.parts
                body = archive.read(name)
                assert pin(body) == expected and len(body) <= 4 * 1024**2
                destination = folder / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open('xb') as stream:
                    stream.write(body); stream.flush(); os.fsync(stream.fileno())
        sys.path.insert(0, str((folder / 'code').resolve()))
        import driver
        intent(dict(schema='hepta-support-safe-launch-intent-v1', phase='before_scientific_invocation',
                    request_id=PROTOCOL['request_id'], scientific_invocation_bounds=[0, 1]))
        started = True
        code = driver.main(PROTOCOL, folder)
        intent(dict(schema='hepta-support-safe-launch-intent-v1', phase='scientific_invocation_returned',
                    request_id=PROTOCOL['request_id'], scientific_invocation_bounds=[1, 1], exit_code=code))
        return code
    except BaseException as error:
        if not started:
            result = dict(schema='hepta-support-safe-preparation-failure-v1', completed=False,
                          error=repr(error), actual_scientific_invocations=0, new_optimization_DPs=0,
                          new_PMFs=0, new_Actor_calls=0, new_worlds=0, new_gradients=0)
            for name in PROTOCOL['scientific_artifacts']:
                raw = b'' if name.endswith('.bin') else (json.dumps(result) + '\n').encode()
                with Path(name).open('xb') as stream:
                    stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps(dict(error=repr(error), scientific_dispatch_stage_reached=started)), flush=True)
        return 1


if __name__ == '__main__':
    sys.exit(bootstrap())

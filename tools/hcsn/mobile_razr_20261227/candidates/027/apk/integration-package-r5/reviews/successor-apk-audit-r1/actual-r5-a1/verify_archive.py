#!/usr/bin/env python3
"""Review the complete fixed actual HOST audit archive without inflating it to disk."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import tarfile

ROOT = Path(__file__).resolve().parent
ARCHIVE = (672160, '2f25bb6c3cac4ca5a67cd2afcd54231c596780ab1ab3248fa65f08d538a6cc91')
INDEX = (29529, 'a94466036a205d9f2047af8099b395369c8a6bcb6d5e265dba2f085bbf2cc2a4')
BUILD = (219661, 'b66c2aa1f758ba786d3d820358bf2a02ab36eb09a814a17b1ae9848758350736')
AUDIT = (3184, 'a3eec526683ca40cdaf37f0a57c97564afd623e9d83ea5a56f5f5110589edf04')
ENTRY = (42272, '67e4ca213e4b9617e58880cccf9422e354f465cb7fb9370dc4bc3ceda0c1d210')
NATIVE = (7925, 'daaad3a3c8896caf4a1ff4159fe4ad65579855d0b6fab2d7f0a71067e9d1f6dc')
JNI = (229560, '5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca')
MANIFEST = (14912, 'f8f37b14ed4f8d53b8df05a64824553cd37c1300ac50cdafad5e7375d9becd42')
PACKAGER = (51687, '51a6187e08a06e5f51df0b53dcc7e2ea51c7294dcb14115a2bdadd8d71e32524')
RECIPE = (19722, '58856c96ff180f4e13ea55093d72eca4b7bd0856e42d99ac003f9914a81e8e1f')
FAMILIES = {'org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence',
            'org/trillionnium/hepta/local/LocalModelImport'}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def need(value, why):
    if not value:
        raise ValueError(why)


def exact(raw, expected):
    need(tuple(pin(raw).values()) == expected, 'fixed bytes differ')


def main():
    archive = ROOT / 'ORIGINAL-AUDIT.tar.xz'
    exact(archive.read_bytes(), ARCHIVE)
    originals = {}
    with tarfile.open(archive, 'r:xz') as bundle:
        for member in bundle.getmembers():
            path = PurePosixPath(member.name)
            need(member.isfile() and member.name not in originals and not path.is_absolute()
                 and all(x not in ('', '.', '..') for x in path.parts)
                 and 0 <= member.size <= 64 * 1024 * 1024, 'ordinary bounded unique archive member')
            raw = bundle.extractfile(member).read()
            need(len(raw) == member.size, 'archive member length')
            originals[member.name] = raw
    exact(originals['INDEX.json'], INDEX)
    index = json.loads(originals['INDEX.json'])
    need(len(index) == len({r['name'] for r in index}) == 100, 'complete actual index')
    need(set(originals) == {row['name'] for row in index} | {'INDEX.json'}, 'exact indexed file set')
    for row in index:
        need(pin(originals[row['name']]) == {k: row[k] for k in ('bytes', 'sha256')}, 'indexed bytes: ' + row['name'])
    get = lambda name: json.loads(originals[name])
    bind = lambda ref, name: need(pin(originals[name]) == {k: ref[k] for k in ('bytes', 'sha256')}, 'reference: ' + name)
    exact(originals['build/BUILD-RESULT.json'], BUILD)
    exact(originals['VERIFICATION.json'], AUDIT)
    exact(originals['audit-source.py'], ENTRY)
    exact(originals['source/package027.py'], PACKAGER)
    exact(originals['source/build_java_overlay.py'], RECIPE)
    exact(originals['java/APP-INTEGRATION-SOURCE-r8.json'], MANIFEST)
    exact(originals['native/BUILD-MANIFEST.json'], NATIVE)
    exact(originals['native/libhepta_leased316_htp.so'], JNI)
    result, audit = get('build/BUILD-RESULT.json'), get('VERIFICATION.json')
    complete = get('build/BUILD-COMPLETE.json')
    bind(complete['result'], 'build/BUILD-RESULT.json')
    need(complete['apk'] == result['apk'] == audit['actual_unsigned_apk'], 'actual APK closure')
    need(result['passed'] and complete['passed'] and audit['verification_passed']
         and audit['original_inputs_unchanged'] and result['original_inputs_unchanged'], 'actual successful immutable audit')
    for key in ('signed', 'installed', 'htp_executed', 'app_integration_qualified',
                'business_phone_qualified', 'final_old_llm_retirement_complete'):
        need(result[key] is False, 'no runtime claim: ' + key)
    references = {'class_abi_closure':'CLASS-ABI-CLOSURE.json', 'dex_hia_closure':'DEX-HIA-CLOSURE.json',
        'json_abi_jar':'JSON-ABI-JAR.json', 'json_abi_apk':'JSON-ABI-APK.json', 'class_delta':'CLASS-DELTA.json',
        'apk_payload_delta':'APK-PAYLOAD-DELTA.json', 'source_manifest':'FINAL-SOURCE-MANIFEST-027.json',
        'manifest_source':'AndroidManifest.xml', 'manifest_delta':'MANIFEST-DELTA.json',
        'jni_qnn_payloads':'JNI-QNN-PAYLOADS.json'}
    for key, name in references.items(): bind(result[key], 'build/' + name)
    bind(result['builder'], 'source/package027.py')
    bind(result['overlay_result'], 'java/RESULT.json')
    java = get('java/RESULT.json'); source = get('java/APP-INTEGRATION-SOURCE-r8.json')
    need(java['passed'] and java['original_inputs_unchanged'] and java['original_026_jar_amended'] is True,
         'output amendment and original-file preservation distinguished')
    need(get('java/BUILD-COMPLETE.json') == {'result': pin(originals['java/RESULT.json']), 'jar': java['output_jar']}, 'Java completion')
    need(java['production_sources_compiled'] == len(source['files']) == 23, 'exact production source count')
    source_map = {}
    for row in source['files'] + source['build_tools']:
        relative = row['path'].split('/java/', 1)[1]
        bind(row, 'java/sources/' + relative); source_map[relative] = pin(originals['java/sources/' + relative])
    need(java['inputs']['sources'] == source_map and len(source_map) == 25, 'actual sources and tools')
    for owner, folder, exit_key in ((result, 'build', 'returncode'), (java, 'java', 'exit_code')):
        need(len(owner['commands']) == 9 and len({r['name'] for r in owner['commands']}) == 9, 'actual command coverage')
        for row in owner['commands']:
            need(row[exit_key] == 0 and row['timed_out'] is False, 'actual completed command')
            for stream in ('stdout', 'stderr'): bind(row[stream], folder + '/commands/' + row['name'] + '.' + stream)
    delta = get('build/CLASS-DELTA.json')['entries']
    changed = {row['name'] for row in delta}; modified = {row['name'] for row in delta if row['parent'] is not None}
    need(len(changed) == len(delta) and all(row['candidate'] is not None for row in delta), 'class delta complete without removals')
    cg = get('build/CLASS-ABI-CLOSURE.json'); strict = cg['strict_abi']; ac = cg['accessor_closure']
    need(cg['passed'] and cg['exemptions'] == [] and strict['pass'] and strict['member_exemptions'] == 0,
         'zero strict exemptions')
    need(len(strict['rows']) == len({r['class'] for r in strict['rows']}) and {r['class'] for r in strict['rows']} == modified
         and all(r['all_old_nonprivate_members_preserved'] and r['old_synthetic_accessors_checked'] for r in strict['rows']),
         'every actually changed old class covered')
    need(ac['pass'] and ac['checked_old_accessor_count'] == len(ac['accessor_method_mapping'])
         and len({tuple(r['old_target']) for r in ac['accessor_method_mapping']}) == len(ac['accessor_method_mapping']),
         'unique complete accessor rows')
    for key in ('changed_old_accessor_targets','declared_delta_mismatches','deleted_classes','missing_old_accessor_targets',
                'non_synthetic_accessor_targets','retained_class_byte_differences','unresolved_merged_accessor_calls','unsupported_removals'):
        need(ac[key] == [], 'accessor error: ' + key)
    need(all(r['same_target_and_semantics'] and r['old_normalized'] == r['actual_target']['normalized']
             for r in ac['accessor_method_mapping']), 'accessor semantics preserved')
    successor = get('observations/R4-TO-SUCCESSOR-CLASS-DELTA.json')
    need(len(successor) == len({r['name'] for r in successor}) == audit['successor_class_delta']['changed_entries'], 'successor delta count')
    need({r['name'][:-6] for r in successor} == FAMILIES
         and all(r['previous'] and r['candidate'] and r['previous'] != r['candidate'] for r in successor), 'only two actual outer classes changed')
    candidate_delta = {r['name']:r['candidate'] for r in delta}
    need(all(candidate_delta[r['name']] == r['candidate'] for r in successor), 'two delta products agree')
    apk_entries = get('observations/ACTUAL-APK-ENTRIES.json')
    apk_delta = get('build/APK-PAYLOAD-DELTA.json')
    need(len(apk_entries) == result['actual_apk_entry_count'] == apk_delta['candidate_entry_count'] == audit['apk_entries'], 'actual ZIP count')
    need(apk_delta['removed'] == [] and len(apk_delta['preserved']) == audit['preserved_payloads']
         and len(apk_delta['added']) == audit['additions'], 'actual payload counts')
    need(set(apk_delta['replaced']) == {'AndroidManifest.xml','classes.dex','assets/hepta-build-identity.json'}, 'explicit replacements')
    need(all(apk_entries[name] == value for name,value in apk_delta['preserved'].items())
         and all(apk_entries[name] == value for name,value in apk_delta['added'].items())
         and all(apk_entries[name] == value['candidate'] for name,value in apk_delta['replaced'].items()), 'ZIP member identity closure')
    dg = get('build/DEX-HIA-CLOSURE.json'); dex = dg['dex_accessor_closure']
    need(dg['passed'] and dex['pass'] and dex['unresolved_accessor_ids'] == []
         and dex['scanned_method_ids'] == sum(r['method_id_count'] for r in dex['dex']) == audit['actual_dex_method_ids'], 'actual DEX coverage')
    need(all(apk_entries[r['name']] == {k:r[k] for k in ('bytes','sha256')} for r in dex['dex']), 'DEX bytes belong to exact APK')
    for name in ('JSON-ABI-JAR.json','JSON-ABI-APK.json'):
        gate = get('build/' + name)
        need(gate['passed'] and gate['candidate']['passed'] and gate['candidate']['bad_reference_count'] == 0
             and gate['candidate']['bad_references'] == [] and gate['candidate']['unavailable_class_references'] == []
             and gate['application']['sha256'] == result['compiled_jar']['sha256'], 'actual JSON ABI closure')
        if 'apk' in gate:
            need(gate['apk']['passed'] and gate['apk']['bad_references'] == []
                 and gate['apk']['sha256'] == result['apk']['sha256'], 'actual JSON ABI APK binding')
    bind(result['native_complete'], 'native/BUILD-COMPLETE.json')
    native_complete = get('native/BUILD-COMPLETE.json')
    bind(native_complete['result'], 'native/BUILD-RESULT.json')
    bind(native_complete['manifest'], 'native/BUILD-MANIFEST.json')
    bind(native_complete['jni'], 'native/libhepta_leased316_htp.so')
    native, app = get('native/BUILD-MANIFEST.json'), get('payload/leased316-htp-artifacts.v1.json')
    bind(native['source_manifest'], 'native/NATIVE-SOURCE-MANIFEST.json')
    exact(originals['native/NATIVE-SOURCE-MANIFEST.json'], (81994, '381960e6e919350d1215362204335e4f174c4a95fbe0aae24c2b4acc7530b6a3'))
    need(app['jni']['source_manifest_sha256'] == pin(originals['native/NATIVE-SOURCE-MANIFEST.json'])['sha256'], 'JNI source manifest identity')
    need(native['target'] == 'aarch64-none-linux-android31' and native['model_sha256'] == app['model_sha256']
         == '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'
         and native['phone_head_sha256'] == app['phone_head_sha256']
         == '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929', 'unchanged model and API31')
    need(apk_entries['lib/arm64-v8a/libhepta_leased316_htp.so'] == pin(originals['native/libhepta_leased316_htp.so']), 'actual packaged JNI equals prior link output')
    need(len(app['sdk']) == 8 and app['sdk'] == [{k:r[k] for k in ('domain','name','bytes','sha256')} for r in native['sdk']], 'eight fixed native runtime identities')
    for row in app['sdk']:
        name = ('lib/arm64-v8a/' if row['domain'] == 'arm64' else 'assets/hcsn/leased316-htp/qnn237/dsp/') + row['name']
        need(apk_entries[name] == {k:row[k] for k in ('bytes','sha256')}, 'actual runtime member')
    for name,size,sha in (
        ('libhepta_model_import.so',7576,'56aa0a9b2d993c37e84aae9586369efaf2830d678f6e15bad3fcfe8a51d82908'),
        ('libhepta_mini47_lease_probe.so',33480,'147653ad86bc17314d093e9d78a860893867d231f79b77ddc95b500909eb7c34'),
        ('libhepta_mini47_retire.so',64656,'5d3071d10245e63121242ef8f1c94b5174a848561fcbfe3d18442d53e0233a2b')):
        exact(originals['legacy-elf/' + name], (size,sha))
        need(apk_entries['lib/arm64-v8a/' + name] == pin(originals['legacy-elf/' + name]), 'legacy native byte preservation')
    tail = get('observations/APK-UNSIGNED-TAIL.json')
    need(tail['apk_sha256'] == result['apk']['sha256'] and tail['zip_entry_count'] == len(apk_entries)
         and tail['apk_signing_block_magic_absent_at_required_footer'] is True, 'actual unsigned tail')
    need(audit['actual_strict_abi_rows'] == len(strict['rows']) and audit['actual_accessor_rows'] == len(ac['accessor_method_mapping']), 'audit counts derive from actual full records')
    report = {'schema':'hepta.027-r5-independent-captured-apk-review.v1','passed':True,
        'scope':'ACTUAL_COMPLETED_HOST_AUDIT_AND_ALL_CAPTURED_ORIGINAL_BYTES',
        'archive':pin(archive.read_bytes()),'indexed_original_files_verified':len(index),
        'actual_build':pin(originals['build/BUILD-RESULT.json']),'actual_audit':pin(originals['VERIFICATION.json']),
        'actual_auditor_source':pin(originals['audit-source.py']),
        'apk':{k:result['apk'][k] for k in ('bytes','sha256')},'jar':{k:result['compiled_jar'][k] for k in ('bytes','sha256')},
        'production_source_count':len(source['files']),'build_tool_count':len(source['build_tools']),
        'original_026_to_successor_changed_or_added_classes':len(delta),'strict_abi_rows':len(strict['rows']),
        'accessor_rows':len(ac['accessor_method_mapping']),'strict_abi_or_accessor_exemptions':0,
        'audited_r4_to_successor_changed_classes':[r['name'] for r in successor],
        'audited_r4_to_successor_added_or_removed_classes':0,
        'dex_method_ids':dex['scanned_method_ids'],'dex_partitions':len(dex['dex']),
        'raw_java_commands_verified':len(java['commands']),'raw_apk_commands_verified':len(result['commands']),
        'apk_entries':len(apk_entries),'preserved_payloads':len(apk_delta['preserved']),
        'added_payloads':len(apk_delta['added']),'replaced_payloads':sorted(apk_delta['replaced']),
        'runtime_library_bytes_rehashed_by_fixed_host_auditor':8,'native_jni_byte_identity':pin(originals['native/libhepta_leased316_htp.so']),
        'previous_native_elf_qualification_transferred_only_by_exact_byte_identity':True,
        'full_apk_or_jar_received_locally':False,'complete_actual_host_audit_archive_received_locally':True,
        'all_archive_members_checked_without_expanding_large_json_to_disk':True,
        'actual_unsigned_tail_verified':True,'old_three_native_payloads_preserved':True,
        'legacy_import_source_admission_changed_but_native_removal_not_claimed':True,
        'native_hia_gate_is_not_htp_app_uid_execution':True,
        'signed':False,'installed':False,'phone_operations':0,'htp_executed':False,'business_qualified':False,
        'hmx_tensor_utilization_qualified':False,'vendor_elf_16k_qualification_inferred':False,
        'existing_production_or_gate_tests_rerun':False,'production_inputs_modified':False,
        'reviewer_source':pin(Path(__file__).read_bytes())}
    target = ROOT / 'LOCAL-REVIEW.json'
    raw = (json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
    with target.open('xb') as stream: stream.write(raw)
    print(json.dumps({'passed':True,'report':str(target),**pin(raw)}))


if __name__ == '__main__':
    main()

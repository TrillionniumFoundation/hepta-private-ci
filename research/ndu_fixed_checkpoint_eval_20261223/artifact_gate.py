"""Complete fixed-eval originals gate before ordinary collect may release a runtime."""
import argparse
import bisect
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import zipfile

import bank_archive as bank
import cloud_contract as contract
import eval_identity as retention
import heldout_checkpoints as cp
import zip_volumes as volumes


def file_identity(path, cap):
    before = path.lstat()
    if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
            or not 0 <= before.st_size <= cap or path.resolve() != path):
        raise ValueError('Bounded regular retained original required')
    digest = hashlib.sha256()
    total = 0
    with path.open('rb') as stream:
        while block := stream.read(65536):
            total += len(block)
            if total > cap:
                raise ValueError('Retained original grew beyond cap')
            digest.update(block)
    after = path.lstat()
    if volumes.identity(before) != volumes.identity(after) or total != before.st_size:
        raise ValueError('Retained original changed during identity check')
    return dict(bytes=total,sha256=digest.hexdigest())


class VolumeReader(io.RawIOBase):
    def __init__(self, root, parts):
        super().__init__()
        self.root, self.parts = root, parts
        self.offsets, self.position = [0], 0
        for part in parts:
            self.offsets.append(self.offsets[-1]+part['bytes'])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.position

    def seek(self, offset, whence=io.SEEK_SET):
        base = 0 if whence == io.SEEK_SET else self.position if whence == io.SEEK_CUR else self.offsets[-1]
        if whence not in (io.SEEK_SET,io.SEEK_CUR,io.SEEK_END) or base+offset < 0:
            raise ValueError('Invalid volume stream seek')
        self.position = base+offset
        return self.position

    def read(self, size=-1):
        available = max(0,self.offsets[-1]-self.position)
        remaining = available if size < 0 else min(size,available)
        blocks = []
        while remaining:
            index = bisect.bisect_right(self.offsets,self.position)-1
            local = self.position-self.offsets[index]
            take = min(remaining,self.parts[index]['bytes']-local)
            with (self.root/self.parts[index]['name']).open('rb') as stream:
                stream.seek(local)
                body = stream.read(take)
            if len(body) != take:
                raise ValueError('Retained ZIP volume ended early')
            blocks.append(body)
            self.position += take
            remaining -= take
        return b''.join(blocks)


def check_attestations(input_record, resources, config, identity, expected_source):
    if (input_record.get('schema') != 'hepta-colab-private-input-attestation-cpu600-v1'
            or any(input_record.get(k) != v for k,v in identity.items())
            or input_record.get('manifest_sha256') != config['input_manifest_sha256']
            or input_record.get('files') != contract.private_input_rows(config)
            or input_record.get('total_bytes') != sum(row['bytes'] for row in contract.private_input_rows(config))
            or input_record.get('router_binding',{}).get('task_id') != config['owning_task']
            or input_record.get('all_file_bytes_verified_before_child') is not True
            or input_record.get('all_file_bytes_unchanged_after_child') is not True):
        raise ValueError('Complete native before/after input attestation required')
    if (resources.get('schema') != 'hepta-colab-private-process-resource-cpu600-v1'
            or resources.get('profile') != contract.PROCESS
            or resources.get('identity') != identity
            or resources.get('code_sha256') != expected_source
            or resources.get('source_imports_before_limits') is not False
            or resources.get('cgroup_enforced') is not False):
        raise ValueError('Native pre-import resource/source attestation differs')
    for name,maxima in contract.CAPS.items():
        pair = resources.get('actual_rlimits',{}).get(name)
        if (not isinstance(pair,list) or len(pair) != 2
                or any(type(v) is not int or not 0 <= v <= cap for v,cap in zip(pair,maxima))):
            raise ValueError('Attested resource ceiling differs')
    if (len(resources.get('affinity',[])) != 1
            or type(resources.get('nice')) is not int or resources['nice'] < 15):
        raise ValueError('Attested affinity/nice differs')


def gate(root, manifest_raw, terminal, config, expected_source):
    root = Path(root)
    if not root.is_absolute() or root.resolve() != root:
        raise ValueError('Canonical exact 30-original directory required')
    contract.validate_config(config)
    manifest = bank.parse(manifest_raw)
    if (terminal.get('state') not in ('succeeded','failed','cancelled')
            or type(terminal.get('exit_code')) is not int
            or (terminal['state'] == 'succeeded') != (terminal['exit_code'] == 0)
            or terminal.get('cloud_execution_stopped') is not True
            or terminal.get('cloud_process_group_alive') is not False
            or terminal.get('artifact_manifest_sha256') != hashlib.sha256(manifest_raw).hexdigest()
            or terminal.get('artifact_manifest_size') != len(manifest_raw)):
        raise ValueError('Bounded terminal identity and stopped group required')
    keys = ('job_id','payload_sha256','endpoint','kernel_id','session_id')
    identity = {k:terminal[k] for k in keys}
    if any(manifest.get(k) != v for k,v in identity.items()) or manifest.get('errors'):
        raise ValueError('Native terminal artifact manifest contains errors or identity mismatch')
    entries = manifest['entries']
    expected_names = set(contract.ARTIFACTS)|{'stdout','stderr'}
    if set(entries) != expected_names or {p.name for p in root.iterdir()} != expected_names:
        raise ValueError('All 28 declared artifacts and both original logs required')
    observed, total = {}, 0
    for name in sorted(expected_names):
        cap = 8*1024**2 if name in ('stdout','stderr') else 4194304
        if name.endswith('.json'):
            cap = 65536
        item = file_identity(root/name,cap)
        if item != dict(bytes=entries[name]['size'],sha256=entries[name]['sha256']):
            raise ValueError('Retained original differs from final native manifest')
        observed[name] = item
        total += item['bytes']
    if total > 100663296:
        raise ValueError('All declared artifacts plus original provider logs exceed 96 MiB')
    parse = lambda name: bank.parse((root/name).read_bytes())
    check_attestations(parse('hepta-input-attestation.json'),parse('hepta-process-resources.json'),
                       config,identity,expected_source)
    index, status = parse('natural-volume-index.json'),parse('natural-transport-status.json')
    if (index.get('schema') != 'fixed-pair-eval-private600-volume-index-v1'
            or index.get('archive_complete') is not True or index.get('source_sha256') != expected_source
            or status.get('schema') != 'fixed-pair-eval-private600-transport-status-v1'
            or status.get('transport_complete') is not True
            or status.get('hold_runtime') is not False
            or status.get('full_exception_capture_complete') is not True
            or status.get('identity_checks_status') != 'passed'
            or status.get('volume_index') != observed['natural-volume-index.json']
            or status.get('archive_sha256') != index['archive_sha256']
            or status.get('archive_bytes') != index['archive_bytes']):
        raise ValueError('Complete volume index/transport status required')
    parts = index['parts']
    names = [f'natural-result-{i:02d}.zip.part' for i in range(24)]
    if len(parts) != 24 or [p['name'] for p in parts] != names:
        raise ValueError('Exact predeclared ordered volume names required')
    used, ended, aggregate = 0, False, hashlib.sha256()
    for part in parts:
        actual = observed[part['name']]
        if (set(part) != {'name','bytes','sha256','empty_placeholder'}
                or any(part[k] != actual[k] for k in actual)
                or part['empty_placeholder'] != (actual['bytes'] == 0)):
            raise ValueError('Volume identity or explicit placeholder differs')
        if actual['bytes'] == 0:
            ended = True
            if actual['sha256'] != volumes.EMPTY_SHA:
                raise ValueError('Empty placeholder SHA differs')
        else:
            if ended:
                raise ValueError('Nonempty volume follows stream end')
            used += 1
            if actual['bytes'] < 4194304:
                ended = True
            with (root/part['name']).open('rb') as stream:
                while body := stream.read(65536):
                    aggregate.update(body)
    archive_bytes = sum(p['bytes'] for p in parts)
    if (not 0 < archive_bytes <= volumes.ZIP_BYTES or index['archive_bytes'] != archive_bytes
            or index['archive_sha256'] != aggregate.hexdigest()
            or index['used_parts'] != used or index['empty_placeholders'] != 24-used):
        raise ValueError('Complete streamed archive aggregate differs')
    captured, members = {}, []
    retain = {'ARTIFACT_MANIFEST.json','verification.json','evidence/execution_binding.json',
              'evidence/source_identities.json','identity_checks.json',
              'checkpoint_reconstruction.json','evidence/checkpoint-reconstruction.original.json',
              'evidence/source/heldout/HELDOUT_SOURCE_MANIFEST.json'}
    with zipfile.ZipFile(VolumeReader(root,parts)) as archive:
        infos = archive.infolist()
        names = [volumes.relative(item.filename) for item in infos]
        if (not 1 <= len(infos) <= volumes.MAX_FILES or len(set(names)) != len(names)
                or archive.comment or any(item.compress_type != zipfile.ZIP_STORED
                    or item.flag_bits != 8 or item.extra or item.comment
                    or not stat.S_ISREG(item.external_attr >> 16)
                    or not 0 <= item.file_size <= 4194304 for item in infos)):
            raise ValueError('Exact bounded non-seekable stored ZIP format required')
        for item in infos:
            digest, count, capture = hashlib.sha256(), 0, []
            with archive.open(item) as source:
                while body := source.read(65536):
                    count += len(body)
                    digest.update(body)
                    if item.filename in retain:
                        capture.append(body)
            if count != item.file_size:
                raise ValueError('ZIP original byte count differs')
            members.append(dict(name=item.filename,bytes=count,sha256=digest.hexdigest()))
            if item.filename in retain:
                captured[item.filename] = b''.join(capture)
    members.sort(key=lambda row:row['name'])
    raw_bytes = sum(row['bytes'] for row in members)
    if (raw_bytes > volumes.RAW_BYTES or index['raw_files'] != len(members)
            or index['raw_bytes'] != raw_bytes
            or index['actual_raw_inventory_sha256'] != hashlib.sha256(volumes.canonical(members)).hexdigest()
            or index['zip_header_bytes'] != archive_bytes-raw_bytes):
        raise ValueError('Full raw directory inventory/header count differs')
    descriptors = {row['name']:row for row in members}
    if 'identity_checks.json' not in captured or 'evidence/source_identities.json' not in captured:
        raise ValueError('Complete source/bank/entry/environment identity proof missing')
    if status.get('identity_proof') != descriptors['identity_checks.json']:
        raise ValueError('Transport status does not seal the retained identity proof')
    proof = bank.parse(captured['identity_checks.json'])
    expected_sources = bank.parse(captured['evidence/source_identities.json'])
    checked_identities = retention.verify(proof,expected_sources,config,expected_source)
    for name,item in expected_sources.items():
        copied = descriptors.get('evidence/source/'+name)
        if copied is None or {k:copied[k] for k in ('bytes','sha256')} != item:
            raise ValueError('Copied original source does not match before/after identity proof')
    entry_copy = descriptors.get('evidence/source/ENTRY.py')
    if entry_copy is None or {k:entry_copy[k] for k in ('bytes','sha256')} != proof['before']['entry_source']:
        raise ValueError('Original native entry copy differs from identity proof')
    manifest_name = 'evidence/source/heldout/HELDOUT_SOURCE_MANIFEST.json'
    if manifest_name not in captured:
        raise ValueError('Complete fixed-eval producer source manifest missing')
    producer = bank.parse(captured[manifest_name])
    if (producer.get('schema') != 'fixed-pair-eval-source-closure-v1'
            or producer.get('files') != {k:v for k,v in expected_sources.items()
                if k != 'heldout/HELDOUT_SOURCE_MANIFEST.json'}
            or producer.get('protocol_sha256') != config['protocol_sha256']
            or producer.get('core_snapshot_sha256') != contract.CORE_SNAPSHOT_SHA
            or producer.get('core_manifest_sha256') != contract.CORE_MANIFEST_SHA
            or producer.get('checkpoint_identities') != {'initial':cp.INITIAL,'head8':cp.HEAD8}
            or len(expected_sources) != 35):
        raise ValueError('Complete exact 35-source closure must be preserved')
    for name,item in proof['before']['checkpoint_files'].items():
        row = descriptors.get('checkpoints/'+name)
        if row is None or {k:row[k] for k in ('bytes','sha256')} != item:
            raise ValueError('Complete restored checkpoint/layout original missing or changed')
    for name in ('checkpoint_reconstruction.json','evidence/checkpoint-reconstruction.original.json'):
        if name not in captured:
            raise ValueError('Exact checkpoint reconstruction proof/original missing')
    reconstructed = bank.parse(captured['checkpoint_reconstruction.json'])
    if (reconstructed.get('schema') != 'fixed-pair-complete-checkpoint-reconstruction-proof-v1'
            or reconstructed.get('full_initial_identity') != cp.INITIAL
            or reconstructed.get('full_head8_identity') != cp.HEAD8
            or reconstructed.get('complete_layout_identities') != cp.LAYOUTS
            or reconstructed.get('non_span_reconstructed_bytes_equal') is not True
            or reconstructed.get('ML_modules_absent_before_and_after') is not True):
        raise ValueError('Full byte-reconstruction admission claims differ')
    original_inputs = {row['name']:row for row in contract.private_input_rows(config)}
    for source_name,member_name in (
            ('checkpoint-reconstruction.json','evidence/checkpoint-reconstruction.original.json'),
            ('head8-head0-span.f32le','evidence/head8-head0-span.original.f32le')):
        expected_input = {k:original_inputs[source_name][k] for k in ('bytes','sha256')}
        member = descriptors.get(member_name)
        if member is None or {k:member[k] for k in ('bytes','sha256')} != expected_input:
            raise ValueError('Original native checkpoint transport bytes differ')
    complete_index_present = 'ARTIFACT_MANIFEST.json' in captured
    worker_claim = False
    if complete_index_present:
        listing = bank.parse(captured['ARTIFACT_MANIFEST.json'])
        if listing.get('schema') != 'natural-phase-artifact-manifest-v1':
            raise ValueError('Scientific Store manifest schema differs')
        completed = listing['files']
        if len({row['name'] for row in completed}) != len(completed):
            raise ValueError('Scientific Store manifest duplicates a name')
        for row in completed:
            if row != descriptors.get(row['name']):
                raise ValueError('Completed scientific original missing or changed')
        if ('verification.json' not in captured
                or listing['verification_sha256'] != descriptors['verification.json']['sha256']
                or listing['count_before_manifest'] != len(completed)
                or listing['bytes_before_manifest'] != sum(row['bytes'] for row in completed)):
            raise ValueError('Scientific verification/index relation differs')
        verification = bank.parse(captured['verification.json'])
        worker_claim = verification.get('completed') is True
        if worker_claim and (verification.get('schema') != 'fixed-pair-eval-private-worker-v1'
                or verification.get('mode') != config['mode'] or verification.get('arm') != config['arm']
                or verification.get('scientific_worker') != 'heldout_worker.run'
                or verification.get('original_scientific_run_function_unchanged') is not False
                or verification.get('original_actual_generator_source_unchanged') is not True
                or verification.get('source_manifest_sha256') != config['source_manifest_sha256']
                or verification.get('protocol_sha256') != config['protocol_sha256']
                or verification.get('independent_reader_manifest_sha256') != config['independent_reader_manifest_sha256']
                or verification.get('optimizer_updates') != 0
                or verification.get('gradient_calls') != 0
                or verification.get('checkpoint_selection_performed') is not False
                or verification.get('original_training_or_proposal_worker_run_called') is not False
                or verification.get('actual_tree_count') != 16
                or verification.get('actual_head_emissions_and_decodes') != 1216
                or verification.get('exact_leaf_scores') != 1168):
            raise ValueError('New fixed-pair eval worker/mode/closure must be truthfully identified')
        if worker_claim and set(descriptors) != {row['name'] for row in completed}|{'ARTIFACT_MANIFEST.json'}:
            raise ValueError('Claimed completed science has unindexed originals')
    if 'evidence/execution_binding.json' in captured:
        if bank.parse(captured['evidence/execution_binding.json']) != config:
            raise ValueError('Retained exact execution binding differs')
    elif terminal['state'] == 'succeeded':
        raise ValueError('Successful source omitted execution binding')
    if terminal['state'] == 'succeeded':
        if (terminal.get('exit_code') != 0 or not worker_claim
                or status.get('worker_exit_code') != 0 or status.get('science_completed') is not True
                or index.get('scientific_completed') is not True):
            raise ValueError('Native success and worker/transport completion disagree')
    for name,item in observed.items():
        cap = 8*1024**2 if name in ('stdout','stderr') else 4194304
        if file_identity(root/name,cap) != item:
            raise ValueError('Retained originals changed during full archive pass')
    return dict(schema='fixed-pair-eval-private600-precollect-integrity-v1',passed=True,
        declared_artifacts=28,provider_logs=2,total_artifacts_and_logs_bytes=total,
        aggregate_cap_bytes=100663296,archive_bytes=archive_bytes,archive_sha256=index['archive_sha256'],
        original_members=len(members),original_member_bytes=raw_bytes,used_volumes=used,
        empty_placeholders=24-used,all_volume_sha256_and_member_CRC_checked=True,
        after_input_attestation_checked=True,native_terminal_state=terminal['state'],
        complete_source_bank_entry_environment_identity_proof=checked_identities,hold_runtime=False,
        full_original_exception_capture_reported=True,
        new_fixed_eval_worker_claimed_completed=worker_claim,
        original_scientific_worker_unchanged=False,mode=config['mode'],
        scientific_outcome_independently_recomputed=False,
        full_dependency_package_identity_claimed=False,
        permits_ordinary_collect_of_this_complete_original_bundle=True,
        permits_training_or_public_media_release=False,
        original_provider_manifest_sha256=hashlib.sha256(manifest_raw).hexdigest(),
        source_sha256=expected_source)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    for name in ('files','native-manifest','native-terminal','execution-config','entry-source-sha256'):
        parser.add_argument('--'+name,required=True)
    arguments=parser.parse_args()
    value=gate(Path(arguments.files),Path(arguments.native_manifest).read_bytes(),
        bank.parse(Path(arguments.native_terminal).read_bytes()),
        bank.parse(Path(arguments.execution_config).read_bytes()),arguments.entry_source_sha256)
    value['checker_source_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    print(json.dumps(value,sort_keys=True,indent=2))

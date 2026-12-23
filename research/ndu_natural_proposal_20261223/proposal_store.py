"""Create-only originals with the finite proposal's fixed byte partitions."""
import re
from output_store import Store as OriginalStore
from zip_volumes import RAW_BYTES

PARTITIONS = dict(actual=43036480, checkpoints=16542940,
    joint_gradients=6617176, head_gradients=2236928, moments=4473856,
    sites=65536, sources=1048576, metadata=4194304, finalization=3145728)
PLANNED_RAW_CAP = 81361524
MAX_FILES = 4096
FINAL_NAMES = {'identity_checks.json', 'failure_partial_tree.json',
               'input_accesses.json', 'verification.json', 'ARTIFACT_MANIFEST.json'}
STAGES = ('initial', 'supervised_08', 'supervised_32', 'joint_01', 'joint_02')


def partition(name, final=False):
    """Unexpected binary files cannot consume metadata slack."""
    if type(name) is not str or type(final) is not bool:
        raise ValueError('Exact output-name/finalization types required')
    if final:
        if name not in FINAL_NAMES:
            raise ValueError('Only declared final records use the final reserve')
        return 'finalization'
    if name in FINAL_NAMES:
        raise ValueError('Final record requires an explicit final write')
    if name.startswith('evidence/source/'):
        return 'sources'
    if re.fullmatch(r'objects/[0-3]/[a-f0-9]{64}\.(txt|png|wav|avi)', name):
        return 'actual'
    if any(name.startswith('actual/'+stage+'/') for stage in STAGES):
        tail = name.rsplit('/', 1)[-1]
        if tail not in {'interval_input.json', 'interval.json', 'summary.json'} and not re.fullmatch(r'tree_0[0-7]\.json', tail):
            raise ValueError('Unexpected actual-batch record')
        return 'actual'
    if name in {'checkpoints/'+stage+'.f32le' for stage in STAGES}:
        return 'checkpoints'
    if name in {'gradients/joint_01.f32le', 'gradients/joint_02.f32le'}:
        return 'joint_gradients'
    if name in {'gradients/supervised_08.f32le', 'gradients/supervised_32.f32le'}:
        return 'head_gradients'
    if name in {'moments/supervised_%02d_%s.f32le' % (step, kind)
                for step in (8, 32) for kind in ('m', 'v')}:
        return 'moments'
    if name in {'sites/frozen_sites.json', 'sites/labels.json'}:
        return 'sites'
    if name.endswith('.json'):
        return 'metadata'
    raise ValueError('Output has no predeclared byte partition')


class Store(OriginalStore):
    """Enforce the raw capacity bound without relying on compression."""
    def __init__(self, root, seconds):
        if sum(PARTITIONS.values()) != PLANNED_RAW_CAP or PLANNED_RAW_CAP > RAW_BYTES:
            raise ValueError('Frozen proposal capacity arithmetic differs')
        super().__init__(root, seconds)
        self.partition_bytes = {name: 0 for name in PARTITIONS}
        self.partition_files = {name: 0 for name in PARTITIONS}

    def write(self, name, raw, cap, final=False):
        category = partition(name, final)
        if name not in self.files:
            if type(raw) is not bytes:
                raise ValueError('Original bytes required')
            if (len(self.files) >= MAX_FILES or self.total+len(raw) > PLANNED_RAW_CAP
                    or self.partition_bytes[category]+len(raw) > PARTITIONS[category]):
                raise ValueError('Proposal count/partition capacity exceeded; preserve prefix')
            if category == 'sources' and (self.partition_files[category] >= 128 or len(raw) > 262144):
                raise ValueError('Source count or individual source cap exceeded')
            if category == 'metadata' and self.partition_files[category] >= 256:
                raise ValueError('Other metadata count cap exceeded')
            item = super().write(name, raw, cap, final)
            self.partition_bytes[category] += len(raw)
            self.partition_files[category] += 1
            return item
        return super().write(name, raw, cap, final)

    def finish(self, report):
        report.update(completed_file_count=len(self.files), completed_file_bytes=self.total,
            raw_cap_bytes=RAW_BYTES, proposal_planned_raw_cap_bytes=PLANNED_RAW_CAP,
            proposal_partition_caps=dict(PARTITIONS),
            proposal_partition_bytes_before_verification=dict(self.partition_bytes),
            proposal_partition_files_before_verification=dict(self.partition_files),
            zip_header_reserve_bytes=2*1024**2, private_scientific_outputs=True,
            transport_profile='private600-proposal-stream-v1',
            original_store_source_unchanged=True, original_scientific_worker_unchanged=False,
            full_actual_directory_collection_required_even_on_partial_write=True)
        result = self.json('verification.json', report, 262144, final=True)
        # Reusing this generic file-list schema does not claim the old training
        # schedule or its complete scientific audit was executed.
        self.json('ARTIFACT_MANIFEST.json', dict(
            schema='natural-phase-artifact-manifest-v1', files=list(self.files.values()),
            verification_sha256=result['sha256'], bytes_before_manifest=self.total,
            count_before_manifest=len(self.files), partial_files_require_directory_collection=True),
            2*1024**2, final=True)


class QualificationStore(OriginalStore):
    """Retain the distinct numerical qualification under the same native caps."""
    def write(self, name, raw, cap, final=False):
        if name not in self.files and type(raw) is bytes:
            ceiling = RAW_BYTES if final else RAW_BYTES-3*1024**2
            if len(self.files) >= MAX_FILES or self.total+len(raw) > ceiling:
                raise ValueError('Bounded qualification output exceeded; preserve complete prefix')
        return super().write(name, raw, cap, final)

    def finish(self, report):
        report.update(completed_file_count=len(self.files), completed_file_bytes=self.total,
            raw_cap_bytes=RAW_BYTES, zip_header_reserve_bytes=2*1024**2,
            private_scientific_outputs=True, transport_profile='private600-proposal-qualification-v1',
            original_store_source_unchanged=True, original_scientific_worker_unchanged=False,
            training_partition_bound_claimed=False,
            full_actual_directory_collection_required_even_on_partial_write=True)
        result = self.json('verification.json', report, 262144, final=True)
        self.json('ARTIFACT_MANIFEST.json', dict(
            schema='natural-phase-artifact-manifest-v1', files=list(self.files.values()),
            verification_sha256=result['sha256'], bytes_before_manifest=self.total,
            count_before_manifest=len(self.files), partial_files_require_directory_collection=True),
            2*1024**2, final=True)

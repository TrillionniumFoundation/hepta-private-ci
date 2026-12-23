"""Transport-only tighter byte budget; the frozen scientific Store is unchanged."""
from output_store import Store as OriginalStore
from zip_volumes import RAW_BYTES

FINAL_RESERVE = 3*1024**2


class Store(OriginalStore):
    def write(self, name, raw, cap, final=False):
        # OriginalStore still validates names, deadlines, duplication and files.
        # The smaller cap reserves native logs and attestations outside the ZIP.
        if name not in self.files and isinstance(raw, bytes):
            ceiling = RAW_BYTES if final else RAW_BYTES-FINAL_RESERVE
            if self.total+len(raw) > ceiling:
                raise ValueError('Private600 raw output budget exceeded; retain prefix')
        return super().write(name, raw, cap, final)

    def finish(self, report):
        report.update(completed_file_count=len(self.files), completed_file_bytes=self.total,
            raw_cap_bytes=RAW_BYTES, zip_header_reserve_bytes=2*1024**2,
            private_scientific_outputs=True, transport_profile='private600-stream-v2',
            original_store_source_and_scientific_worker_unchanged=True)
        result = self.json('verification.json', report, 262144, final=True)
        self.json('ARTIFACT_MANIFEST.json', dict(
            schema='natural-phase-artifact-manifest-v1', files=list(self.files.values()),
            verification_sha256=result['sha256'], bytes_before_manifest=self.total,
            count_before_manifest=len(self.files), partial_files_require_directory_collection=True),
            2*1024**2, final=True)

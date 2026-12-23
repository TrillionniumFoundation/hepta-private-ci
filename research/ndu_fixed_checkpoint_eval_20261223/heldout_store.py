"""Conservative eval originals cap within the unchanged streamed ZIP envelope."""
import output_store as original
from zip_volumes import RAW_BYTES

FINAL_RESERVE = 3*1024**2


class Store(original.Store):
    def write(self, name, raw, cap, final=False):
        ceiling = RAW_BYTES if final else RAW_BYTES-FINAL_RESERVE
        if name not in self.files and self.total+len(raw) > ceiling:
            raise ValueError('Eval raw original cap exceeded; retain complete actual prefix')
        return super().write(name,raw,cap,final=final)

    def finish(self, report):
        report.update(completed_file_count=len(self.files),completed_file_bytes=self.total,
            raw_cap_bytes=RAW_BYTES,finalization_reserve_bytes=FINAL_RESERVE,
            zip_header_reserve_bytes=2*1024**2,private_scientific_outputs=True)
        result = self.json('verification.json',report,262144,final=True)
        self.json('ARTIFACT_MANIFEST.json',dict(schema='natural-phase-artifact-manifest-v1',
            files=list(self.files.values()),verification_sha256=result['sha256'],
            bytes_before_manifest=self.total,count_before_manifest=len(self.files),
            partial_files_require_directory_collection=True),2*1024**2,final=True)

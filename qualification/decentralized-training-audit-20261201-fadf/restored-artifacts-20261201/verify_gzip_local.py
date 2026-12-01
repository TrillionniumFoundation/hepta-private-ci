"""Independently decode one fixed original job-log container; execute no archive code."""
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

REPO = Path("/workspace/scratch/fadf42de35d0/final-source")
COMMIT = "75b489f12e02e898d32234efb0c09d36cff4f6aa"
PATH = "qualification/decentralized-training-audit-20261201-fadf/skill-root-46607025131/FULL_JOB.log.gz"
EXPECTED_CONTAINER = "355d0b7c9f6d86e988794ee118941b29090213d9"
EXPECTED_RAW = "2fe6251dc64700d2c122359990721a3bd3f0723b"


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(REPO), *args])


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


if git("rev-parse", COMMIT + ":" + PATH).decode().strip() != EXPECTED_CONTAINER:
    raise ValueError("fixed audit commit container differs")
container = git("cat-file", "blob", EXPECTED_CONTAINER)
if len(container) != 142861 or blob(container) != EXPECTED_CONTAINER:
    raise ValueError("original container identity differs")
raw = gzip.decompress(container)
if len(raw) != 142828 or blob(raw) != EXPECTED_RAW:
    raise ValueError("original decoded bytes differ")
result = dict(status="original_log_bytes_verified", original_commit=COMMIT,
    original_path=PATH, gzip_git_blob=blob(container), gzip_bytes=len(container),
    gzip_sha256=hashlib.sha256(container).hexdigest(), raw_git_blob=blob(raw),
    raw_bytes=len(raw), raw_sha256=hashlib.sha256(raw).hexdigest(),
    decoder="Python standard-library gzip.decompress", original_zip_validation=False,
    archive_contents_executed=False, new_native_tests=0, new_model_executions=0)
with Path(__file__).with_name("GZIP_READBACK.json").open("x", encoding="utf-8") as stream:
    json.dump(result, stream, indent=2, sort_keys=True)
    stream.write("\n")
print(json.dumps(result, sort_keys=True))

"""Read retained selected-risk evidence without executing or extracting archive code."""
import hashlib
import json
from pathlib import Path
import tarfile

archive = Path("/home/qian-qi/ndu-risk-selected-988f-science-v1.tar.gz")
expected = "2a07c9b1040197d79f9ad92b6183ebbc1680bc9f49b8f6cb8b5d8eccbd562ef4"
digest = hashlib.sha256()
with archive.open("rb") as stream:
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
assert digest.hexdigest() == expected
wanted = ("training/RESULT.json", "covariance/RESULT.json",
          "cold_restore/RESULT.json", "COLD_SUBPROCESS.json",
          "SUMMARY.json", "QUALIFICATION.json")
result = {"schema": "hepta.selected-risk-retained-read.v1", "archive_sha256": expected,
          "archive_bytes": archive.stat().st_size, "members": [], "records": {}}
with tarfile.open(archive, "r:gz") as tar:
    for count, member in enumerate(tar, 1):
        assert count <= 1024
        if member.isfile():
            result["members"].append({"name": member.name, "bytes": member.size})
        if member.isfile() and any(member.name.endswith(suffix) for suffix in wanted):
            assert 0 <= member.size <= 131072
            data = tar.extractfile(member).read(131073)
            assert len(data) == member.size
            result["records"][member.name] = {"sha256": hashlib.sha256(data).hexdigest(),
                                              "bytes": len(data), "value": json.loads(data)}
print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))

"""Verify the checked transport archive and materialize nonexecutable data."""
import hashlib
import json
import re
import tarfile
import sys
from pathlib import Path,PurePosixPath

archive,manifest,dest=map(Path,sys.argv[1:])
info=json.loads(manifest.read_text());assert hashlib.file_digest(archive.open("rb"),"sha256").hexdigest()==info["sha256"]
allowed={x["path"]:x for x in info["members"]};assert len(allowed)==len(info["members"])
patterns=[r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",r"(?i)(?:X-Amz-Signature|X-Goog-Signature|sig)=[0-9a-z%/+]{16,}",r"(?i)authorization\s*[:=]\s*bearer\s+[A-Za-z0-9._~+/-]{10,}",r"\b(?:github_pat_|gh[pousr]_)[A-Za-z0-9_]{16,}",r"(?i)https?://[^\s/]+:[^\s/@]+@",r'(?i)"(?:password|access_token|refresh_token|api_key|client_secret|private_key)"\s*:\s*"[^"]{6,}']
flagged=[]
with tarfile.open(archive) as handle:
    members=handle.getmembers()
    assert len(members)==len(allowed) and {m.name for m in members}==set(allowed)
    for item in members:
        name=PurePosixPath(item.name);assert item.isfile() and not name.is_absolute() and ".." not in name.parts and item.size<=2_000_000
        raw=handle.extractfile(item).read();record=allowed[item.name]
        assert item.size==record["bytes"] and hashlib.sha256(raw).hexdigest()==record["sha256"]
        if item.name.endswith((".json",".jsonl",".stdout",".stderr","stdout","stderr")):
            for n,patt in enumerate(patterns):
                if re.search(patt,raw.decode()):flagged.append([item.name,n])
        out=dest/name;out.parent.mkdir(exist_ok=True,parents=True);out.write_bytes(raw)
assert not flagged,flagged
print(json.dumps({"members":len(allowed),"archive_bytes":archive.stat().st_size,"sha256":info["sha256"],"signed_url_or_credential_matches":len(flagged)}))

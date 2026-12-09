"""Audit source digitization, timeline and exact paired tool outcomes."""
from pathlib import Path
import hashlib
import json
import tarfile
import re
import sys

archive = Path(sys.argv[1]); expected=sys.argv[2]; dest=Path(sys.argv[3])
assert hashlib.file_digest(archive.open("rb"),"sha256").hexdigest()==expected
patterns=[
    r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
    r"(?i)(?:X-Amz-Signature|X-Goog-Signature|sig)=[0-9a-z%/+]{16,}",
    r"(?i)authorization\s*[:=]\s*bearer\s+[A-Za-z0-9._~+/-]{10,}",
    r"\b(?:github_pat_|gh[pousr]_)[A-Za-z0-9_]{16,}",
    r"(?i)https?://[^\s/]+:[^\s/@]+@",
    r'(?i)"(?:password|access_token|refresh_token|api_key|client_secret|private_key)"\s*:\s*"[^"]{6,}',
]
seen={}
with tarfile.open(archive) as t:
    for m in t.getmembers():
        p=Path(m.name);assert m.isfile() and not p.is_absolute() and ".." not in p.parts and m.name not in seen
        assert m.size<=3500000
        b=t.extractfile(m).read()
        if p.suffix in (".py",".md",".json",".jsonl",".csv",".stdout",".stderr") or p.name in ("stdout","stderr"):
            matches=[i for i,pattern in enumerate(patterns) if re.search(pattern,b.decode())]
            assert not matches,(m.name,matches)
        seen[m.name]={"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
        target=dest/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
manifest={"archive":archive.name,"sha256":expected,"members":seen,"credential_or_signed_url_matches":0}
(dest/"ORIGINAL_MANIFEST.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
print(json.dumps({"members":len(seen),"bytes":sum(r["bytes"] for r in seen.values()),"sha256":expected}))

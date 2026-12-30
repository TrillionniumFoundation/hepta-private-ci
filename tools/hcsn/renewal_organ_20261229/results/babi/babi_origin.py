"""Archive-level and opaque English file crosschecks. Never loads a target value."""
import json, os, tarfile, re, argparse, hashlib
from pathlib import Path

SOURCES = {
    "keras": ["https://s3.amazonaws.com/text-datasets/babi_tasks_1-20_v1-2.tar.gz",
              "84f5296ab9a1ad0dc9464e08c491d65cd08830fca3acae9ab86f75e0fb81573c"],
    "parlai": ["https://parl.ai/downloads/babi/babi.tar.gz",
               "f7f0bee187efca0d81c3daac1b162cda4eb7f9505dee5ad6846eabbed3dbf92e"]
}
REFERENCES = {
    "keras": ["https://raw.githubusercontent.com/keras-team/keras/2.2.4/examples/babi_memnn.py",
              "6b36bdf07b4dc64b18730cfb2ef083f15ecc496dab48ee1979a676094e6cce20"],
    "parlai": ["https://raw.githubusercontent.com/facebookresearch/ParlAI/main/parlai/tasks/babi/build.py",
               "9e9a1e46731f742ebd2cc8caf8f50d8c9b88592a0a711e9ead81e02a7c9cd2d8"],
    "license_card": ["https://huggingface.co/datasets/facebook/babi_qa/raw/main/README.md",
                     "bf7ca1f8db223dc784ad5bad81d1576606a0c1a75b40641ee1f7da85ba7a7b00"]
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def inspect(path, expected):
    if sha(path.read_bytes())!=expected:
        raise ValueError("Archive identity mismatch")
    digest = {}
    with tarfile.open(path,"r:gz") as tb:
        for m in tb:
            if re.fullmatch(r"tasks_1-20_v1-2/en/qa\d+_[a-z0-9-]+_(?:train|test)\.txt",m.name):
                if not m.isfile() or m.name in digest or m.size>8_000_000:
                    raise ValueError("Invalid file in archive")
                digest[m.name]=sha(tb.extractfile(m).read())
        license_hash = sha(tb.extractfile("tasks_1-20_v1-2/LICENSE.txt").read())
    if len(digest)!=40:
        raise ValueError("Expected 40 files")
    return digest,license_hash

def main(a,b):
    ka,kl=inspect(a,SOURCES["keras"][1])
    pa,pl=inspect(b,SOURCES["parlai"][1])
    if ka!=pa:
        raise ValueError("en mismatch")
    return {"archive_url_and_sha256":SOURCES, "source_readme_url_and_sha256":REFERENCES,
            "bytes":{"keras":a.stat().st_size,"parlai":b.stat().st_size},
            "exact_matches":len(ka),"en_sha256":ka,
            "license_sha256":{"keras":kl,"parlai":pl}}

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("keras",type=Path)
    p.add_argument("parlai",type=Path)
    a=p.parse_args()
    print(json.dumps(main(a.keras,a.parlai),sort_keys=True,indent=2))

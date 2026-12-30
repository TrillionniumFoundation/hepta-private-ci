"""Reproduce the one post hoc first-four-echo counterexample with double capture."""
from run import HERE, PKG, compile_java, copy_sources, hashes, launch, seeds
from pathlib import Path
import hashlib
import json
import tempfile


def main():
    lock = (HERE/"FROZEN.json").read_bytes()
    assert hashes()==json.loads(lock)
    seed=seeds(hashlib.sha256(lock).digest())["fresh"]
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        root=Path(tmp)
        compile_java(root,copy_sources(root)+[HERE/"SparseWitness.java"])
        print(launch(root,"SparseWitness",seed),end="")


if __name__=="__main__":
    main()

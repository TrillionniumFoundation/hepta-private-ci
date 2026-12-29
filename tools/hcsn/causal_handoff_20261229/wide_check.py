"""Check the wide fixture using independently expanded tensors with bounded scratch memory."""
from pathlib import Path
import hashlib
import json
import importlib.util
import numpy as np
from verify import HERE, STEM, PARENT, Q, read, require, sha
from wide import code
from difflib import unified_diff


def inspect(stem, spec, files):
    size = spec["size"]
    d, layers = spec["d"], spec["layers"]
    n = 0
    whole, core = hashlib.sha256(), hashlib.sha256()
    work = STEM/"results"/size
    for part in ("weights.npz", "ci_prior.npz"):
        read(work/part, files[f"results/{size}/{part}"][1])
    model = stem.Stem.load(work/"weights.npz")
    head = model.head
    changed = head.copy()
    changed[8] *= np.float32(.75)
    changed[8,-1] += np.float32(.225)
    with np.load(work/"ci_prior.npz", allow_pickle=False) as candidate:
        require(candidate["head"].tobytes() == changed.tobytes(), "candidate")
    require(sha(head.tobytes()) == spec["original"] and
            sha(changed.tobytes()) == spec["candidate"], "head identities")
    for (name,a), (expected,count,digest) in zip(model.tensors(),spec["tensors"],strict=True):
        require((name,a.size)==(expected,count) and a.dtype == np.dtype("<f4"), "tensor")
        mem = memoryview(np.ascontiguousarray(a)).cast("B")
        h = hashlib.sha256()
        for i in range(0, len(mem), 65536):
            block = mem[i:i+65536]
            h.update(block)
            whole.update(block)
            if name != "head":
                core.update(block)
            n += len(block)
        require(h.hexdigest()==digest, name)
    require((n,whole.hexdigest())==(spec["size_bytes"],spec["base"]), size)
    identity = b"dense.state.v1"+b"".join(x.to_bytes(8,"big") for x in
        (d,layers,*spec["rest"]))+core.hexdigest().encode("ascii")
    pairs = d*layers
    return dict(width=d, layers=layers, tensor_count=len(spec["tensors"]), file_bytes=n,
                expanded_sha256=whole.hexdigest(), core=sha(identity), state_pairs=pairs,
                hidden_and_delayed_bytes=pairs*8+32, keep_record_bytes=pairs*8+32+329,
                reset_record_bytes=329, second_head_bytes=changed.nbytes, read_scratch_bytes=65536,
                primary_arrays_bytes=n+changed.nbytes, three_full_array_bytes=3*n)


def main():
    require((HERE/"causal_wide.rs").read_bytes()==code.encode(), "wide variant identity")
    original=read(PARENT/"causal_execute.rs",
        "211739d9f5d40c63ce6aac4761f69c32c19982fc8d6f1abf9b3d63c4b4e60c80")
    parent=original+b'\n#[path = "causal_handoff.rs"]\nmod handoff;\n'
    final=parent+b'\n#[path = "causal_wide.rs"]\nmod wide;\n'
    p="codex-rs/hepta-neuron/src/causal_execute.rs"
    expected=f"diff --git a/{p} b/{p}\n"+"".join(unified_diff(parent.decode().splitlines(True),
        final.decode().splitlines(True),f"a/{p}",f"b/{p}"))
    if not (HERE/"wide.patch").exists():
        with (HERE/"wide.patch").open("xb") as f:
            f.write(expected.encode())
    require(expected.encode()==(HERE/"wide.patch").read_bytes(), "attachment")
    files=json.loads(read(STEM/"RELEASE.json",
        "29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2"))["files"]
    read(STEM/"stem.py",files["stem.py"][1])
    loader = importlib.util.spec_from_file_location("frozen_stem",STEM/"stem.py")
    stem = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(stem)
    vectors=json.loads(read(PARENT/"vectors.json",
        "9c67618506b9b3df65045571e8fb88343c91d0bcaee37852d11f17cb8c2e96fc"))
    require([s["size"] for s in vectors["models"]]==["0.1B","0.5B","1B"], "cases")
    rows={s["size"]:inspect(stem,s,files) for s in vectors["models"][1:]}
    print(json.dumps(dict(scope="Python CPU tensor expansion and independent digest preflight",
        rust_executed_by_this_verifier=False, forward_runs_in_this_verifier=0,
        parent_with_both_modules_sha256=sha(final), models=rows,
        files={n:sha((HERE/n).read_bytes()) for n in
               ("wide.py","wide_check.py","wide.patch","causal_wide.rs")},
        authority="DENY_ALL"), indent=2))


if __name__ == "__main__":
    main()

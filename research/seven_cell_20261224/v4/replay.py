"""Candidate regression on synthetic rows. No formal job, data, or admission."""
import argparse
import ctypes as ct
from hashlib import sha256
import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace

import numpy as np
import scipy
from scipy.optimize import lsq_linear

HERE = Path(__file__).resolve().parent
SOURCE = "842152b89dc9393cd3bb448c99d04cea7f9f5c2948981e219c0ca852de1d2cb6"
A1 = "c8a503fdaf5abbaeb83b353425b4862160ceee739c38548c634d7a3cb50665a4"
LIB = "be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8"
FEATURE = "de2893332b6ed11ffffdea88d0cb0e6fd0f9344ba2b19a7de3cd435160f96ae4"
KEY = "training_Reader_calls_for_this_row"
TYPO = "training_Reader_calls_for_this_training_row"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(data):
    return sha256(data).hexdigest()


def unpack(checkout, root):
    base = checkout / "research/cell_system_audit_20261223"
    src = (base / "learn_a4_storage_b2_v4/SOURCE_B2_V4.tar.gz").read_bytes()
    parts = base / "learn_a1_reader555b_v1/publication-evidence-v1/parts/A1_READER555B_RAW_V1.tar.gz"
    archive = b"".join((parts / f"part{i:03}").read_bytes() for i in range(8))
    require(digest(src) == SOURCE and digest(archive) == A1, "frozen source or binary archive")
    with tarfile.open(fileobj=io.BytesIO(src), mode="r:gz") as source:
        for member in source:
            path = Path(member.name)
            if member.isfile() and path.suffix == ".py" and path.parts[0] in ("source", "references"):
                require(".." not in path.parts, "member escapes")
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.extractfile(member).read())
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as pack:
        lib = pack.extractfile("inputs/eligibility.so").read()
    require(digest(lib) == LIB, "eligibility binary")
    (root / "eligibility.so").write_bytes(lib)
    src = root / "source/feature_native.py"
    require(digest(src.read_bytes()) == FEATURE, "source module")
    (root / "source/feature_original.py").write_bytes(src.read_bytes())
    subprocess.run(["patch", "-s", "--fuzz=0", "-p1", "-i", HERE/"feature_reader.patch"],
                   check=True, cwd=root)
    sys.path[:0] = [str(root / rel) for rel in
                    ("source", "references/a1", "references/baseline", "references/core")]
    return digest(src.read_bytes())


def synthetic(root, generation, module):
    import bindings as b
    import curator_inputs as curator
    import head_artifacts as heads
    import training_binding as training
    from native_inputs import parameters

    tag = b.put_json(root/"fixture.json", {"test_only": True, "generation": generation})
    profile = dict(schema="hepta.research.har.shared-profile.v1", source_kind="har_science",
                   protocol_sha256=b.PROTOCOL, seeds=list(b.SEEDS), normalizer_fit_split="T1",
                   shared_across_all_arms_and_seeds=True, parameter_producer_source=tag,
                   normalizer_fit_receipt=tag, source_archive_sha256=tag["sha256"],
                   encodings={k:tag for k in heads.ENCODINGS}, logical_cell_id="synthetic-only",
                   test_only=True)
    profile_pin = b.put_json(root/"profile.json", profile)
    doc = dict(schema="hepta.sequence-reader.head.v1", cell_id="synthetic-only",
               modality="multimodal", attention="causal", query_q24=[b.Q//2,-b.Q//2]*6,
               key_q24=[-b.Q//2,b.Q//2]*6, value_q24=[0]*12, local_q24=[0]*12,
               bias_q24=b.Q//2, **{k+"_digest": tag["sha256"] for k in heads.ENCODINGS})
    head = heads.validate_document(doc, heads.checked_profile(profile_pin))
    facts = {"invocation":{"unit_id":"synthetic", "profile":profile_pin,
                           "learning_generation":generation}, "raw_result":tag,
             "head_identity":{"numeric_49_i64_le_sha256":b.numeric_sha(parameters(head))}}
    parent = module.ActualParent(tag, facts, b.put_json(root/"HEAD.json", doc), head)
    rng = random.Random(4210+generation)
    role = ("T1", "G2")[generation-1]
    records, windows = [], []
    for i in range(256):
        x = [[rng.randint(-285000,285000) for _ in range(12)] for _ in range(16)]
        y = int(sum(row[0] for row in x) > 0)
        row = dict(id=f"synthetic:{i:05}", x_q24=x, target=y, test_only=True,
                   normalizer_sha256=tag["sha256"], archive_sha256=tag["sha256"])
        line = b.json_bytes(row)
        records.append(line)
        windows.append(curator.Window(row, digest(line), tuple(v for row in x for v in row), y))
    (root/"train").mkdir()
    dest = curator.TRAIN[role]
    data = b.put(root/dest, b"".join(records))
    metadata = b.put_json(root/"TEST_ROLE.json", dict(
        schema="hepta.learn.har-curator.result.v1", status="DATA_PREPARED_NO_MODEL_EXECUTION",
        source_manifest_sha256=curator.DATA_SOURCE, design_freeze_sha256=curator.DESIGN,
        outputs={dest:data}, model_calls=0, native_calls=0, training_runs=0, test_only=True))
    return parent, training.TrainingRole(generation, role, metadata, data, tuple(windows))


def native(path, request, f0):
    import bindings as b

    raw = b.pinned(request["input"])
    require(len(raw) == 2120, "input")
    left, right = b"\x5d"*32, b"\xb1"*32
    buffers = [ct.create_string_buffer(left + v + right, len(v)+64)
               for v in (raw, b"\xa5"*1736, b"")]
    args = [v for buf in buffers for v in (ct.byref(buf,32), len(buf)-64)]
    value = int(f0(*args))
    source, out, work = map(bytes, buffers)
    require(value == 1736 and source == left + raw + right and work == left + right
            and out[:32] == left and out[-32:] == right, "ABI or guard bytes")
    receipt = b.put_json(path/"F0_RETURN.json", dict(test_only=True, native_confirmed=1,
                         return_u32=value, source_after_hex=source.hex(), output_after_hex=out.hex()))
    return {**request, "output": b.put(path/"OUTPUT.bin", out[32:-32]),
            "native_confirmed":1, "return":receipt}


def mutations(path, batch, reply, module, wire):
    import bindings as b

    context = b.decode(b.pinned(reply["provenance"]))
    require(context[KEY] == 0 and TYPO not in context, "writer")
    cases = [{}, {TYPO:0}, {TYPO:0,KEY:0}, {KEY:False}, {KEY:0.0}, {KEY:1}, {KEY:"0"}]
    for i, change in enumerate(cases):
        altered = dict(context)
        del altered[KEY]
        altered.update(change)
        ref = b.put_json(path / f"altered{i}.json", altered)
        try:
            module.returned_features(batch, 0, {**reply,"provenance":ref}, wire)
        except ValueError as error:
            require(str(error) == "actual R1/source feature-only origin", "wrong rejection stage")
        else:
            raise ValueError("ambiguous reader claim")
    return len(cases)


def run_group(root, generation, f0):
    import baseline_bridge
    import bindings as b
    import box_lsq
    import exact_learning
    import feature_native as fixed
    import feature_original as old
    import wire

    root.mkdir()
    parent, train = synthetic(root, generation, fixed)
    batch = fixed.begin_features(root, parent, train)
    before = old.FeatureBatch(old.ActualParent(**vars(parent)), train, batch.original_binding, batch.binding_pin)
    results = []
    for i in range(256):
        path = root / f"row.{i:03}"
        path.mkdir()
        request = fixed.feature_input(path, batch, i, wire)
        reply = native(path, request, f0)
        if i == 0:
            try:
                old.returned_features(before, i, reply, wire)
            except KeyError as error:
                require(error.args == (TYPO,), "wrong original exception")
            else:
                raise ValueError("original unexpectedly accepted")
            rejected = mutations(path, batch, reply, fixed, wire)
        results.append(fixed.returned_features(batch, i, reply, wire))
    deps = SimpleNamespace(numpy=np, lsq_linear=lsq_linear)
    modules = {"wire":wire, "box_lsq":box_lsq, "exact_learning":exact_learning}
    pin = b.put_json(root/"test_deps.json", dict(test_only=True, scipy=scipy.__version__, numpy=np.__version__))
    step = b.decode(b.pinned(baseline_bridge.box_fit(root, batch, results, modules, deps, pin)))
    raw = b.decode(b.pinned(step["original_result"]))
    require(step["status"] == "NUMERIC_STEP_ONLY" and step["adoption_authority"] is False
            and raw["solver_attempts"] == raw["solver_returns"] == 1
            and raw["independent_kkt"]["projected_gradient_inf"] <= 1e-8, "solver path")
    return dict(generation=generation, role=train.role, rows=len(results), original_keyerror_reproduced=1,
                rejected_origins=rejected, verified_twice=len(results), reader_calls=0,
                native_calls=len(results), solver_returns=raw["solver_returns"],
                independent_kkt=raw["independent_kkt"], theta_sha256=b.numeric_sha(raw["theta_q24"]),
                step_status=step["status"], adoption_authority=step["adoption_authority"])


def run(checkout):
    with tempfile.TemporaryDirectory(prefix="synthetic-bvls-") as temp:
        root = Path(temp).resolve()
        changed = unpack(checkout, root)
        f0 = ct.CDLL(str(root/"eligibility.so")).f0
        f0.argtypes = [ct.c_void_p,ct.c_size_t]*3
        f0.restype = ct.c_uint32
        results = [run_group(root/f"group{i}",i,f0) for i in (1,2)]
        return dict(scope="synthetic feature/solver regression only, no HAR, no Reader or scientific replay",
                    original_sha256=FEATURE, changed_sha256=changed, source_archive=SOURCE, native_sha256=LIB,
                    numpy=np.__version__, scipy=scipy.__version__, results=results)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("checkout",type=Path)
    print(json.dumps(run(cli.parse_args().checkout),sort_keys=True,indent=2,allow_nan=False))

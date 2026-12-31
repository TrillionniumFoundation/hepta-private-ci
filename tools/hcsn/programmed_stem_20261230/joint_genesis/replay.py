"""Offline native build and disposable journal experiments."""
import contextlib
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

D = Path(__file__).resolve().parent
BASE = D.parent / "neuron_consumer"
PINS = {
    "Cargo.lock": "7143b09b89458faee9f7d71280bd94a7925b4a1b8834c12484b01630ea209adc",
    "build.py": "443a447731e84f9b724fcba70318e9e6876bf09f9e458a1165cdd6b3044dab73",
    "SOURCE.json": "dfb4f92907b4940aeea43c6c4d1da8f74e06bcf95ab61adaebd94821a953bf13",
}
SOURCE = "6b1c5f943748344b708a6752b5294dde3cdde307"
NAMES = ["main.rs", "bank.rs", "genesis.rs", "planes.rs", "closure.rs"]
PAGE = "018d5b94b365ae728e9582def8473a66d1ff3da140821ab12efb05f9a60f85cf"
SLICE = "196a6a95bfc000c8a4b97036a5d5a296c3aca3d9a76fe67a18cf4245c67ed0af"


def builder(here):
    assert here.parent == D and here.resolve() == here
    for key, expected in PINS.items():
        raw = (BASE / key).read_bytes()
        assert sha256(raw).hexdigest() == expected
        if not (here / key).exists():
            (here / key).write_bytes(raw)
        assert (here / key).read_bytes() == raw
    assert json.loads((here / "SOURCE.json").read_bytes())["commit"] == SOURCE
    spec = importlib.util.spec_from_file_location("offline_build", here / "build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(here, work):
    assert __debug__ and (work / "rust31/codex-rs").is_dir()
    b = builder(here)
    folder = here / "compiled"
    folder.mkdir()
    with contextlib.redirect_stdout(io.StringIO()):
        source = b.prepare(folder, work / "rust31")
    assert len(source) == 97
    assert b.digest((folder / "Cargo.lock").read_bytes()) == PINS["Cargo.lock"]


def compile_local(here):
    b = builder(here)
    tree = here / "compiled"
    for name, n, key in b.entries():
        raw = (tree / name).read_bytes()
        b.need(len(raw) == n and b.sha1(b"blob %d\0" % n + raw).hexdigest() == key)
    # Declare the feature-receipt crate as a direct dependency of the test binary.
    manifest = b.CARGO.replace(
        '[dependencies]\n',
        '[dependencies]\ncodex-hepta-infer-core = { path = "hepta-infer-core" }\n',
    )
    (tree / "Cargo.toml").write_text(manifest)
    before = 'name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    lock = (here / "Cargo.lock").read_text()
    b.need(lock.count(before) == 1)
    (tree / "Cargo.lock").write_text(lock.replace(before, before + ' "codex-hepta-infer-core",\n'))
    for name in NAMES:
        (tree / "src" / name).write_bytes((D / name).read_bytes())
    b.cargo(tree, "build", "--locked", "--quiet")
    assert all((tree / "src" / n).read_bytes() == (D / n).read_bytes() for n in NAMES)
    return tree / "target/debug/neuron-consumer"


def exercise(exe, work):
    page = (work / "binding/chain34.u8").read_bytes()
    assert len(page) == 71680 and sha256(page).hexdigest() == PAGE
    assert sha256(page[44336:50336]).hexdigest() == SLICE

    def call(cwd, mode):
        command = subprocess.run(
            [exe, mode], input=page, cwd=cwd, stdout=subprocess.PIPE, check=True, timeout=360,
        )
        return json.loads(command.stdout)

    with tempfile.TemporaryDirectory(dir=D) as path:
        path = Path(path)
        a = call(path, "create")
        old = {n: (path / n).read_bytes() for n in ("child", "child.anchor", "before", "before.anchor")}
        b = call(path, "resume")
        n = 0
        for k in ["temporal", "kernels"]:
            initial = a[k].pop("live_bindings")
            assert initial == b[k].pop("live_bindings")
            n += len(initial)
        assert n == 11
        assert a["kernels"]["different_decisions"] == 3
        assert all((path / k).read_bytes()[:8] == b"HPTACJ03" for k in ("parent", "mixed"))
        assert all((path / k).read_bytes()[:8] == b"HPTACG01" for k in ("child", "grand"))
        files = {k: (path / k).read_bytes() for k in ("parent", "parent.anchor", "child", "child.anchor")}
        assert all(old[k] != files[k.replace("before", "parent")] for k in old)

        # Test only fresh copies with no open owner. Leave current state untouched.
        probes = {}
        for branch in ("child", "parent"):
            for stale in ("journal", "anchor", "pair"):
                with tempfile.TemporaryDirectory(dir=path) as stage:
                    stage = Path(stage)
                    for key, val in files.items():
                        kind = "anchor" if key.endswith(".anchor") else "journal"
                        if key.startswith(branch) and stale in ("pair", kind):
                            val = old[key.replace("parent", "before")]
                        (stage / key).write_bytes(val)
                    probes[branch + "_" + stale] = call(stage, "inspect")
        latest = call(path, "inspect")
        assert latest == dict(long_sequence=18, parent_writable=False)
        assert probes["child_pair"] == dict(long_sequence=17, parent_writable=False)
        assert probes["parent_pair"] == dict(parent_writable=True)
        for k in ("child", "parent"):
            assert probes[k + "_journal"] == dict(rejected=k, reason="AcknowledgedHistoryMissing")
            assert probes[k + "_anchor"] == dict(rejected=k, reason="CommitUncertain")
        return dict(
            source=SOURCE, source_count=97, page=PAGE, event_slice=SLICE, created=a, resumed=b,
            exact_bindings=n, current=latest, archived=probes,
        )


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("python3 -IB replay.py WORK_ROOT")
    work = Path(sys.argv[1]).resolve()
    os.environ.update(TMPDIR=str(D), CARGO_NET_OFFLINE="true")
    with tempfile.TemporaryDirectory(dir=D) as here:
        here = Path(here)
        prepare(here, work)
        result = exercise(compile_local(here), work)
        print(json.dumps(result, sort_keys=True, indent=2))

"""Generate reviewable native patches and exact source identities from pinned Git objects."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

MAIN = "494689d10dde0883f9140b9ed6c42f1c97833fac"
TREE = "33e293f02f9cceb339ffeb8aea77832d1cd924f5"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main-checkout", type=Path, required=True)
    parser.add_argument("--patch-root", type=Path, default=Path(__file__).parent / "native_integration_patch")
    args = parser.parse_args()
    patch = args.patch_root.resolve()
    paths = sorted(str(p.relative_to(patch)) for p in (patch / "codex-rs").rglob("*") if p.is_file())
    stages = {
        "STAGE1_NEURON.patch": ["codex-rs/hepta-neuron/src/lib.rs", "codex-rs/hepta-neuron/src/hcsn_qvi.rs"],
        "STAGE2_AGENTD.patch": ["codex-rs/hepta-agentd/src/lib.rs", "codex-rs/hepta-agentd/src/hcsn_qvi_model.rs"],
        "STAGE3_NEURON_REGRESSION.patch": [p for p in paths if p.startswith("codex-rs/hepta-neuron/") and "/src/" not in p],
        "STAGE4_CONSUMER_REGRESSION.patch": ["codex-rs/hepta-agentd/BUILD.bazel", "codex-rs/hepta-agentd/src/shared_terminal_runtime.rs", "codex-rs/hepta-agentd/src/hcsn_qvi_model_tests.rs", "codex-rs/hepta-agentd/src/hcsn_qvi_model_test_support.rs"],
        "ADDITIVE_NATIVE.patch": paths,
    }
    grouped = [p for name, values in stages.items() if name != "ADDITIVE_NATIVE.patch" for p in values]
    if sorted(grouped) != paths:
        raise ValueError("Stage partition must cover every file exactly once")
    tree = subprocess.check_output(["git", "-C", str(args.main_checkout), "rev-parse", MAIN + "^{tree}"], text=True).strip()
    if tree != TREE:
        raise ValueError("Pinned main tree mismatch")
    records = {}
    with tempfile.TemporaryDirectory(prefix="hcsn-native-patch-", dir=patch.parent) as tmp:
        root = Path(tmp)
        def git(*values, **kwargs):
            return subprocess.run(["git", "-C", str(root), *values], check=True, capture_output=True, **kwargs)
        git("init", "-q")
        for relative in paths:
            exists = subprocess.check_output(["git", "-C", str(args.main_checkout), "ls-tree", MAIN, "--", relative])
            base = subprocess.check_output(["git", "-C", str(args.main_checkout), "show", MAIN + ":" + relative]) if exists else None
            raw = (patch / relative).read_bytes()
            if base is not None:
                target = root / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(base)
            records[relative] = {"base_sha256": sha(base) if base is not None else None,
                                 "patched_sha256": sha(raw), "bytes": len(raw)}
        git("add", ".")
        git("-c", "user.name=HCSN qualification", "-c", "user.email=hcsn-qualification@example.invalid", "commit", "-qm", "Pinned native patch baseline")
        for relative in paths:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(patch / relative, target)
        git("add", "--intent-to-add", ".")
        git("diff", "--check")
        patch_hashes = {}
        for name, selected in stages.items():
            raw = git("diff", "--binary", "--full-index", "HEAD", "--", *selected).stdout
            (patch / name).write_bytes(raw)
            patch_hashes[name] = sha(raw)
        git("apply", "--check", "--reverse", str(patch / "ADDITIVE_NATIVE.patch"))
    record = {"main": MAIN, "tree": TREE,
              "scope": "four additive implementation files, permanent crate regressions, frozen fixtures and compile-data wiring; no dependency/rule/old-PEN changes or activation",
              "files": records, "patches": patch_hashes,
              "validation": {"diff_check": True, "reverse_apply_check": True,
                             "stage_partition_exact": True}}
    (patch / "SOURCE_IDENTITY.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"files": len(records), "bytes": sum(r["bytes"] for r in records.values()),
                      "patches": patch_hashes}, indent=2))


if __name__ == "__main__":
    main()

"""Replay the published scalar kernel against the de-identified main receipt."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent.parent / "hia_q30_boundary_20261222"
PUBLIC = "c408c02af821ca7a278f4b94ba96e76ddc093b7b7b6d86671af7f7cab017a302"
ORIGINAL = "353323656be844c693c418013bf8c93fc9b8fab3c229702d9c1323c2c6dfb640"
RECEIPT = "receipts/BUILD_RECEIPT.json"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run():
    binding = json.loads((ROOT / "NATIVE_BINDING.json").read_text())
    files = binding["files"]
    changed = {p: digest(ROOT / p) for p in files if digest(ROOT / p) != files[p]}
    if changed != {RECEIPT: PUBLIC} or files[RECEIPT] != ORIGINAL:
        raise ValueError("unexpected change to archived sources or receipts")
    record = json.loads((ROOT / RECEIPT).read_text())
    if (record["native_artifact"]["sha256"] != files["native/program.so"]
            or record["core_sha256"] != files["canonical_program.json"]
            or record["object_sha256"] != files["native/program.o"]):
        raise ValueError("public artifact identities disagree")
    with TemporaryDirectory() as tmp:
        obj = Path(tmp) / "rebuilt.o"
        main = "from hepta.cli import hia_main; raise SystemExit(hia_main())"
        meta = json.loads(subprocess.check_output([
            sys.executable, "-c", main, "build", str(ROOT / "kernel.hiaasm"),
            "--backend", "native", "-o", str(obj)]))
        if (not meta["claims"]["direct_machine_code"] or meta["claims"]["fallback_used"]
                or digest(obj) != record["object_sha256"] or meta["artifact_sha256"] != digest(obj)):
            raise ValueError("rebuild differs from published object")
        # The legacy binding and its qualification are never modified.
        files[RECEIPT] = PUBLIC
        replacement = Path(tmp) / "public-binding.json"
        replacement.write_text(json.dumps(binding, sort_keys=True))
        out = Path(tmp) / "qualify"
        subprocess.run([sys.executable, str(ROOT / "qualify_native.py"), "--directory", str(ROOT),
                        "--binding", str(replacement), "--out", str(out)], check=True,
                       stdout=subprocess.DEVNULL)
        result = json.loads((out / "QUALIFICATION.json").read_text())
        return dict(legacy_binding="rejected", public_receipt=PUBLIC, rebuilt_object=digest(obj),
                    original_image=digest(ROOT / "native/program.so"),
                    replay={k: result[k] for k in ("status", "native_calls", "integer_mismatches",
                                                    "box_failures", "float_bound_failures")})


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))

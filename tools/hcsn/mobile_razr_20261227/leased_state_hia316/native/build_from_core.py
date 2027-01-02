#!/usr/bin/env python3
"""Emit the fixed HIA316 Core directly; no Android execution or runtime adoption."""
from pathlib import Path
import argparse, hashlib, json, sys

CORE_SHA = "8c4440202770c65f3bfa38f2eeb2054a5eefd6a40cbdb4bf3cb4cccdcae21b6e"
COMPILER_REF = "632c7a928a762b2de842fed56f4d658ad07ff675"
MANIFEST_SHA = "61da0988830c1c5cc80506d1f056ae34a83f486eae9fa47bf4487e40bea5773c"
OBJECT_SHA = "bdcbc66b88028b0714769b045b980a60564c0172e0646e2a280fe9971ccaa19b"
FUNCTION = "hepta_hia_leased316_check"
EXTENT = 316 * 8

def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--compiler", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--host-reference", action="store_true")
    args = p.parse_args()
    here = Path(__file__).resolve().parent
    compiler = args.compiler.resolve(strict=True)
    manifest_path = here / "compiler-sources.json"
    if pin(manifest_path)["sha256"] != MANIFEST_SHA:
        raise ValueError("fixed compiler manifest differs")
    manifest = json.loads(manifest_path.read_text())
    if manifest["commit"] != COMPILER_REF or len(manifest["files"]) != 119:
        raise ValueError("fixed compiler closure required")
    for row in manifest["files"]:
        path = (compiler / row["path"]).resolve(strict=True)
        if not path.is_relative_to(compiler):
            raise ValueError("compiler dependency escapes selected root")
        actual = pin(path)
        if actual["bytes"] != row["bytes"] or actual["sha256"] != row["sha256"]:
            raise ValueError("compiler source differs: " + row["path"])
    core = here / "leased316.core.hepta"
    if pin(core)["sha256"] != CORE_SHA:
        raise ValueError("fixed HIA316 Core differs")
    sys.path.insert(0, str(compiler))
    from hepta.hia_program import verify_program
    from hepta.hia_program_aarch64_direct import emit_program_aarch64_direct, compile_program_aarch64_direct
    from hepta.hia_program_native import build_program_machine
    checked = verify_program(json.loads(core.read_text()))
    if checked.canonical_bytes != core.read_bytes() or checked.sha256 != CORE_SHA:
        raise ValueError("Core was not canonical or did not verify identically")
    args.out.mkdir(parents=True, exist_ok=False)
    image = emit_program_aarch64_direct(checked, foreign_buffer_exports=((FUNCTION, EXTENT),))
    obj = args.out / "leased316.aarch64.o"
    arm = compile_program_aarch64_direct(image, program=checked, output=obj)
    if pin(obj)["sha256"] != OBJECT_SHA:
        raise RuntimeError("actual AArch64 direct object differs from qualified bytes")
    host = None
    if args.host_reference:
        host = build_program_machine(checked, args.out / "leased316.host.so", linker="ld",
                                     foreign_buffer_exports=((FUNCTION, EXTENT),))
    result = {
        "schema": "hepta.hia316-core-reproduction.v1", "pass": True,
        "source": pin(Path(__file__).resolve()), "core": pin(core),
        "compiler_manifest": pin(manifest_path), "compiler_ref": COMPILER_REF,
        "compiler_sources_verified": len(manifest["files"]),
        "aarch64_object": pin(obj), "aarch64_build": arm, "host_build": host,
        "maximum_bytes": EXTENT, "maximum_elements": 316,
        "phone_operations": 0, "android_executed": False, "input_authority": False,
    }
    (args.out / "BUILD.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"pass": True, "aarch64_object": pin(obj),
                      "report": pin(args.out / "BUILD.json"), "phone_operations": 0}))

if __name__ == "__main__":
    main()

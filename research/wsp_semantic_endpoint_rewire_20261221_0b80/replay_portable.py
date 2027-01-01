"""Prepare an isolated semantic177 replay from the two recorded archives."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, subprocess, sys, zipfile

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--event-root", type=Path, default=Path(__file__).resolve().parent)
    ap.add_argument("--development-archive", type=Path, required=True)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    root, work = args.event_root.resolve(), args.work.resolve()
    dependency = json.loads((root / "DEPENDENCIES.json").read_bytes())["development_archive"]
    if pin(args.development_archive.read_bytes()) != {k: dependency[k] for k in ("bytes", "sha256")}:
        raise ValueError("development archive identity")
    original = (root / "PROTOCOL.json").read_bytes()
    p = json.loads(original)
    work.mkdir(parents=True, exist_ok=False)
    (work / "assets").mkdir()
    nested = work / "fixed177_complete.zip"
    with zipfile.ZipFile(args.development_archive) as archive:
        raw = archive.read("dependencies/fixed177_complete.zip")
    if hashlib.sha256(raw).hexdigest() != "72766c60ad49d5c9d9eee666999c27f5ba9c854d5ec6f25a85a5691e1cedd5a4":
        raise ValueError("nested complete input archive identity")
    nested.write_bytes(raw)
    paths = {}
    with zipfile.ZipFile(nested) as archive:
        manifest = json.loads(archive.read("BUNDLE_MANIFEST.json"))
        by_sha = {row["sha256"]: row for row in manifest["files"]}
        for sha in p["asset_paths"]:
            row = by_sha[sha]
            raw = archive.read(row["name"])
            if pin(raw) != {k: row[k] for k in ("bytes", "sha256")}:
                raise ValueError("original asset identity: " + sha)
            path = work / "assets" / (sha + ".bin")
            path.write_bytes(raw)
            paths[sha] = str(path)
    for name, identity in p["source_inputs"].items():
        raw = (root / name).read_bytes()
        if pin(raw) != identity:
            raise ValueError("original source identity: " + name)
        (work / name).write_bytes(raw)
    sys.path.insert(0, str(work))
    spec = importlib.util.spec_from_file_location("replay_study", work / "study.py")
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)
    p["original_protocol"] = pin(original)
    p["original_numeric_profile"] = p["numeric_profile"]
    p["numeric_profile"] = study.profile()
    p["asset_paths"] = paths
    p["event"] += "-portable-replay"
    p["replay_scope"] = "New scalar environment explicitly recorded; original cached parent and candidates unchanged."
    raw = (json.dumps(p, sort_keys=True, indent=2) + "\n").encode()
    (work / "PROTOCOL.json").write_bytes(raw)
    print(json.dumps({"prepared": True, "candidate_evaluation_requested": args.run,
                      "protocol": pin(raw), "resolved_assets": len(paths), "work": str(work)}), flush=True)
    if args.run:
        return subprocess.run([sys.executable, str(work / "study.py")], check=False).returncode
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

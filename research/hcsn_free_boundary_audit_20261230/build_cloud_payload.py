"""Rebuild the single public-source payload used by HeptaRuntime Colab."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    root = here.parents[1]
    manifest = json.loads((root / "tools/hcsn/replayed_feature_edit_20261230/SOURCE_DEPENDENCIES.json").read_text())
    files = {}
    for record in manifest["files"]:
        data = (root / record["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError("Pinned source changed: " + record["path"])
        files[record["path"]] = data.decode()
    for directory, names in [
        ("parameter_flow_20261230", ["model.py", "verify.py"]),
        ("replayed_feature_edit_20261230", ["editor.py", "qualify.py", "test_editor.py"]),
        ("calibrated_operator_r11_20261031/numerics", ["kernel.py"]),
    ]:
        for name in names:
            path = root / "tools/hcsn" / directory / name
            files[str(path.relative_to(root))] = path.read_text()
    payload = (here / "cloud_entry.template.py").read_text().replace("__FILES__", repr(files))
    digest = hashlib.sha256(payload.encode()).hexdigest()
    expected = json.loads((here / "CLOUD_RECEIPT.json").read_text())["source_sha256"]
    if digest != expected:
        raise ValueError("Payload differs from the completed run; create a new qualification")
    with args.output.open("x") as stream:
        stream.write(payload)
    print(json.dumps({"path": str(args.output), "sha256": digest, "files": len(files)}))


if __name__ == "__main__":
    main()

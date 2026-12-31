"""Rebuild the frozen single-file second Colab qualification payload."""
import argparse
import hashlib
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--checkout", type=Path)
    parser.add_argument("--expect-sha256")
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    root = args.checkout.resolve() if args.checkout else here.parents[1]
    manifest = json.loads((here / "NEW_MODULES_SOURCE_MANIFEST.json").read_text())
    files = {}
    for record in sorted(manifest["files"], key=lambda row: row["path"]):
        data = (root / record["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError("Pinned source changed: " + record["path"])
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        if blob != record["git_blob"]:
            raise ValueError("Pinned Git blob changed: " + record["path"])
        files[record["path"]] = data.decode("utf-8")
    template = (here / "new_modules_cloud_entry.template.py").read_text()
    payload = template.replace("__FILES__", repr(files)).replace("__MANIFEST__", repr(manifest))
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    if args.expect_sha256 and digest != args.expect_sha256:
        raise ValueError("Payload differs from the completed qualification")
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        stream.write(payload)
    print(json.dumps({"output": str(args.output), "sha256": digest,
                      "files": len(files), "execution_timeout_seconds": manifest["execution_timeout_seconds"]}))


if __name__ == "__main__":
    main()

"""Package exact UTF-8 sources/table bytes; no numerical or cloud execution."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HARNESS = "research/hcsn_free_boundary_20261214/adaptive_field_cloud.py"
PROTOCOL = "research/hcsn_free_boundary_20261214/adaptive_field_cloud_protocol_v1.json"
PROTOCOL_SHA = "78334932a666418c150ecb2da6f6b0f6ba488cc181c6cc3b5a67e8a7067b658e"

BOOTSTRAP = r'''
import hashlib
from pathlib import Path, PurePosixPath
import runpy
import sys
import tempfile


def main():
    destination = Path.cwd().resolve()
    with tempfile.TemporaryDirectory(prefix="hcsn-adaptive-field-") as temporary:
        root = Path(temporary)
        for relative, item in SOURCES.items():
            path = PurePosixPath(relative)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("unsafe embedded source path")
            payload = item["text"].encode("utf-8")
            if len(payload) != item["bytes"] or hashlib.sha256(payload).hexdigest() != item["sha256"]:
                raise ValueError("embedded source identity mismatch")
            target = root/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(payload)
        source = root/"research/hcsn_free_boundary_20261214/adaptive_field_cloud.py"
        sys.argv = [str(source), "--output-dir", str(destination)]
        runpy.run_path(str(source), run_name="__main__")


if __name__ == "__main__":
    main()
'''


def main():
    payload = (ROOT/HARNESS).read_bytes()
    tree = ast.parse(payload)
    pins = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
                and any(isinstance(target, ast.Name) and target.id == "PINS" for target in node.targets))
    if pins.get(PROTOCOL) != PROTOCOL_SHA:
        raise ValueError("frozen qualification protocol changed")
    expected = dict(pins) | {HARNESS: hashlib.sha256(payload).hexdigest()}
    sources = {}
    for relative, digest in expected.items():
        raw = (ROOT/relative).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("frozen source identity mismatch: " + relative)
        if relative.endswith(".py"):
            ast.parse(raw)
        else:
            json.loads(raw)
        sources[relative] = {"sha256": digest, "bytes": len(raw), "text": raw.decode("utf-8")}
    standalone = '"""Exact embedded adaptive-field GPU qualification, prepared before execution."""\n'
    standalone += "SOURCES = " + repr(sources) + "\n" + BOOTSTRAP
    ast.parse(standalone)
    manifest = {"schema": "hcsn-adaptive-field-cloud-source-manifest-v1", "science_executed_at_packaging": False,
        "protocol_sha256": PROTOCOL_SHA, "builder_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "standalone": {"path": "adaptive_field_cloud_standalone.py", "bytes": len(standalone.encode("utf-8")),
                       "sha256": hashlib.sha256(standalone.encode("utf-8")).hexdigest()},
        "sources": {relative: {key: value for key, value in item.items() if key != "text"}
                    for relative, item in sources.items()},
        "scope": "CUDA required; exact raw arrays and JSON bundled; CPU prerequisite is an external execution admission gate."}
    outputs = {HERE/"adaptive_field_cloud_standalone.py": standalone,
               HERE/"adaptive_field_cloud_source_manifest_v1.json": json.dumps(manifest, indent=2, ensure_ascii=False)+"\n"}
    for path, text in outputs.items():
        if path.exists() and path.read_bytes() != text.encode("utf-8"):
            raise FileExistsError("prepared package differs; do not overwrite frozen source: " + path.name)
    for path, text in outputs.items():
        if not path.exists():
            with path.open("x", encoding="utf-8") as stream:
                stream.write(text)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

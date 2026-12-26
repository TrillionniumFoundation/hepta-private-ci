"""Bundle the exact frozen upstream sources without copying the media bank."""

import argparse
import json
import subprocess
from hashlib import sha256
from pathlib import Path

SOURCE = "99cbcc1219f90aea4a2cfc452483291685f869ae"
ROOT = "experiments/multimodal_output_portfolio/"
HERE = Path(__file__).resolve().parent
FILES = {
    "qvi_batch": (
        "hepta_initial_state_20261225",
        "40bb9a0d9de91a45b35a3cefd34e43e1b31c93cf9036fe9a6a2bbbad7331c7ca",
    ),
    "neural_media_codecs": (
        "natural_static_root_20261225_418/vendor/upstream",
        "434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f",
    ),
    "memory_codec": (
        "natural_memory_decoder_20261225",
        "179c91f3ebc4d64deaa11659b01780238ab3d01087a3a339fae5cb3de2d93ca3",
    ),
    "memory_inputs": (
        "natural_memory_decoder_20261225",
        "e5ba723bd183e75f0fef9a06719a6f8d141d3206fa13e9f1c2df401fb48972bb",
    ),
}


def pack(entry, names, destination):
    contents = {}
    for name in names + [entry]:
        if name in FILES:
            directory, digest = FILES[name]
            data = subprocess.check_output(
                ["git", "show", f"{SOURCE}:{ROOT}{directory}/{name}.py"], cwd=HERE
            )
            if sha256(data).hexdigest() != digest:
                raise ValueError("reference source mismatch")
        else:
            data = (HERE / (name + ".py")).read_bytes()
        contents[Path(name).name + ".py"] = data.decode("utf8")
    header = """# Generated source bundle. The output location is the invocation directory.
import tempfile, sys, runpy
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    for name, text in SOURCES.items():
        (Path(d)/name).write_text(text, encoding="utf8")
    sys.path.insert(0,d)
    runpy.run_path(str(Path(d)/ENTRY),run_name="__main__")
"""
    payload = (
        header.replace("SOURCES", json.dumps(contents, ensure_ascii=True))
        .replace("/ENTRY", "/" + repr(Path(entry).name + ".py"))
        .encode()
    )
    compile(payload, str(destination), "exec")
    destination.write_bytes(payload)
    print(destination.name, len(payload), sha256(payload).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "entry",
        choices=[
            "qualify",
            "natural",
            "certificate",
            "verify_native",
            "gate_study",
            "speech/information",
        ],
    )
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    deps = {
        "speech/information": ["qvi_torch", "policy", "speech/control"],
        "qualify": ["qvi_torch", "qvi_batch"],
        "natural": [
            "qvi_torch",
            "policy",
            "neural_media_codecs",
            "memory_inputs",
            "memory_codec",
        ],
        "certificate": ["neural_media_codecs", "memory_inputs", "memory_codec"],
        "gate_study": [
            "neural_media_codecs",
            "memory_codec",
            "memory_inputs",
            "qvi_torch",
            "policy",
            "natural",
            "hia_gate",
        ],
        "verify_native": [
            "neural_media_codecs",
            "memory_codec",
            "memory_inputs",
            "qvi_torch",
            "policy",
        ],
    }
    pack(args.entry, deps[args.entry], args.destination)

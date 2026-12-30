"""Compile unchanged Neuron, Cell and infer-core functions in a small Rust binary.

The only decision input is the previously frozen probe. No release or deployment.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from hia_cell_bridge import MODEL, need, observe, probe

HERE = Path(__file__).resolve().parent
PINS = {
    "hepta-types/src/digest.rs": "76de22474c4c4c9838bd185c23bad28e7889fa25f918deee6468e946a883abc1",
    "hepta-neuron/src/shared_encoder.rs": "95695915cc1c71ae9523d8f521e5ad40aeff450846d1d98d55b314295ab7e886",
    "hepta-neuron/src/runtime_types.rs": "aa749ffba947dc4f48f2fd5d248ceff288befccff75b6a8207d6cedc9f6bc4fb",
    "hepta-neuron/src/cell_types.rs": "424400305768215e4b1d5cf44b3fac376353f31ab785879272c4b462fd0a1232",
    "hepta-infer-core/src/stem_feature_binding.rs": "bdc90cc12b593ca62125c683face4dfbff39f211f05492e78509391d9627784c",
}
MANIFEST = """[package]
name = "hia-q24-probe"
edition = "2024"
version = "0.1.0"

[dependencies]
sha2 = "=0.10.9"
"""


def source(root):
    units = {}
    for path, expected in PINS.items():
        data = (root/"codex-rs"/path).read_bytes()
        need(sha256(data).hexdigest() == expected, "source changed: " + path)
        units[Path(path).stem] = data.decode().splitlines(keepends=True)

    def part(unit, first, last):
        return "".join(units[unit][first-1:last])

    return ("#![allow(dead_code)]\nmod digest {\n" + "".join(units["digest"]) + "}\n"
            "mod shared { use crate::digest::Digest32;\n"
            + part("shared_encoder",342,357) + "}\n"
            "mod runtime { use crate::digest::Digest32;\n"
            + part("runtime_types",307,312) + part("runtime_types",479,481)
            + part("runtime_types",630,637) + "}\n"
            "mod binding { use crate::digest::Digest32;\n"
            + part("stem_feature_binding",23,25) + part("stem_feature_binding",236,251)
            + part("stem_feature_binding",260,276) + "}\n"
            "mod cell { use crate::runtime::NeuronModelError;\n"
            + part("cell_types",117,140) + part("cell_types",349,374) + "}\n"
            + (HERE/"native_q24.rs").read_text())


def make_fixture():
    from policy import ThetaMemory
    need(probe.CASES == "37ffec956e3c030e41101a5ee60b71c86816203c376587ec2ba1210c844a3b14",
         "wrong cohort")
    for name, pin in probe.FROZEN.items():
        need(sha256((MODEL/name).read_bytes()).hexdigest() == pin, "frozen file changed")
    kernel = ThetaMemory(backend="hia")
    lines = []
    def csv(v):
        return ",".join(map(str, v))
    for case in probe.cases():
        _, packet = observe(probe.observation(case), kernel)
        if packet["kind"] != "hia":
            continue
        for row in packet["feature_rows"]:
            lines.append("\t".join(["feature", csv(row["input_q24"]), csv(row["feature_q24"]),
                                   *row["domains"]]))
        lines.append("\t".join(["cell", csv(packet["drive_q24"]), csv(packet["prediction_q24"])]))
    return ("\n".join(lines)+"\n").encode("ascii")


def run(root):
    code = source(root).encode()
    test = make_fixture()
    lock = (HERE/"native_q24.lock").read_bytes()
    with tempfile.TemporaryDirectory(prefix="hia-q24-") as path:
        work = Path(path)
        (work/"src").mkdir()
        (work/"src/main.rs").write_bytes(code)
        (work/"Cargo.toml").write_text(MANIFEST)
        (work/"Cargo.lock").write_bytes(lock)
        subprocess.run(["cargo","build","--locked","--release"], cwd=work, check=True)
        binary = work/"target/release/hia-q24-probe"
        rows, cells = map(int, subprocess.check_output([binary], input=test).split())
        corrupted = test.splitlines(keepends=True)
        first = corrupted[0].split(b"\t")
        first[3] = b"0"*64
        corrupted[0] = b"\t".join(first)
        bad = subprocess.run([binary], input=b"".join(corrupted), capture_output=True)
        need(bad.returncode != 0 and b"assertion" in bad.stderr, "bad vector accepted")
    return dict(schema="research.hcsn.q24-native-slice.v1", rustc=version("rustc"),
                cargo=version("cargo"), lock_sha256=sha256(lock).hexdigest(),
                assembled_rust_sha256=sha256(code).hexdigest(), source_sha256=PINS,
                probe_sha256=probe.CASES, input_sha256=sha256(test).hexdigest(),
                feature_rows=rows, matched_digests=4*rows, validated_cells=cells,
                boundary_acceptances=3, boundary_rejections=9, altered_digest_rejected=True,
                full_workspace_build=False, native_hia_backend=False, device_actions=0)


def version(name):
    return subprocess.check_output([name, "--version"], text=True).strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path.cwd())
    print(json.dumps(run(parser.parse_args().source), sort_keys=True, indent=2))

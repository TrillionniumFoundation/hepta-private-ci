"""Build exact retained candidate gate blocks over String/i64 transport wrappers.

This is a gate projection, not the full Rust crate. The existing Pareto consumer
gate separately compares complete original/current receipts and typed errors.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
MANIFEST = FIXTURES / "ndu_original_reference/source-manifest.json"
MANIFEST_SHA = "bcaaa965394c47b4ed9988b58a4b86940716dd5750070abf1d48ba6d2ea66cdb"
SOURCE = "codex-rs/hepta-ndu/src/evaluator.rs"
BLOCKS = {
    "REQUIRED_ORGANS": "912f39985c5728d4b660d74b30c6fdf8a425351e5c3d18fb0d70901889e147c9",
    "CEILINGS": "b1a9ef929d4ab2b79b2f3ebbab725d567e3f308176c35ccf7c1be36345b25d58",
    "ORDERED_REASONS": "7e502f139df55952ee49614ef92c80507808f2dc9ec4596d87bc402d6c8cd222",
    "CONDITIONAL_DIMENSIONS": "f528a55871cea89242fb0401c859c80c430aea1ccd0e939aa5b52a072b6f8099",
}


def require(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def frozen_projection():
    require(sha(MANIFEST) == MANIFEST_SHA, "frozen NDU source manifest changed")
    manifest = json.loads(MANIFEST.read_bytes())
    rows = [row for row in manifest["files"] if row.get("source_path") == SOURCE]
    require(len(rows) == 1, "frozen evaluator identity is missing or ambiguous")
    row = rows[0]
    path = MANIFEST.parent / row["stored"]
    raw = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(len(raw) == row["bytes"] and sha(path) == row["sha256"]
            and blob == row["git_blob"], "frozen evaluator bytes differ")
    source = raw.decode()
    first = source.index("        validate_required_organs(&candidate_id, &accumulator, &profile)?;")
    dimensions = source.index("    for (axis, _) in &profile.dimensions {",
                              source.index("fn finalize_candidate("))
    blocks = {
        "REQUIRED_ORGANS": source[source.index("fn validate_required_organs("):
                                  source.index("fn exceeds_any(")].strip(),
        "CEILINGS": source[source.index("fn exceeds_any("):
                           source.index("fn finalize_candidate(")].strip(),
        "ORDERED_REASONS": source[first:source.index("        if reasons.is_empty() {", first)],
        "CONDITIONAL_DIMENSIONS": source[dimensions:
            source.index("    accumulator.support_digests.sort();", dimensions)],
    }
    template_path = FIXTURES / "ndu_candidate_admission/original_driver.rs.txt"
    template = template_path.read_text()
    for name, block in blocks.items():
        require(hashlib.sha256(block.encode()).hexdigest() == BLOCKS[name],
                "original candidate gate block changed: " + name)
        token = "__" + name + "__"
        require(template.count(token) == 1, "ambiguous gate projection template")
        template = template.replace(token, block)
    inputs = {str(p): sha(p) for p in (MANIFEST, path, template_path, Path(__file__))}
    return template, row, inputs


def compare_original(work, payload, rustc, report):
    source, authority, inputs = frozen_projection()
    compiler = shutil.which(str(rustc))
    require(compiler is not None, "Rust compiler is unavailable")
    compiler = str(Path(compiler).absolute())
    inputs[compiler] = sha(compiler)
    work.mkdir(parents=True, exist_ok=False)
    driver = work / "original.rs"
    driver.write_text(source)
    (work / "input.bin").write_bytes(payload)
    inputs[str(driver)] = sha(driver)
    inputs[str(work / "input.bin")] = sha(work / "input.bin")
    record = {"source_authority": authority, "block_sha256": dict(BLOCKS),
              "inputs": inputs, "commands": [], "full_rust_crate_oracle": False,
              "scope": "Verbatim candidate gate functions and ordered blocks over String/i64 wrappers. Identity bounds, public typed errors and complete receipts remain separate consumer gates."}
    report["original_projection"] = record
    outputs = []
    for level in (0, 3):
        binary = work / ("original-O" + str(level))
        commands = (
            ("compile", [compiler, "--edition=2024", "-C", "opt-level=" + str(level),
                         "-C", "overflow-checks=on", str(driver), "-o", str(binary)], None),
            ("run", [str(binary)], payload),
        )
        for phase, command, data in commands:
            result = subprocess.run(command, input=data, capture_output=True, timeout=120)
            stem = work / (phase + "-O" + str(level))
            stdout, stderr = stem.with_suffix(".stdout"), stem.with_suffix(".stderr")
            stdout.write_bytes(result.stdout)
            stderr.write_bytes(result.stderr)
            record["commands"].append({"argv": command, "exit_code": result.returncode,
                "stdout": str(stdout), "stderr": str(stderr),
                "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr)})
            require(result.returncode == 0, "original candidate gate " + phase + " failed")
            if phase == "run":
                outputs.append(result.stdout)
        inputs[str(binary)] = sha(binary)
    require(outputs[0] == outputs[1], "original candidate gate O0/O3 outputs differ")
    record["optimizations"] = [0, 3]
    record["output_sha256"] = hashlib.sha256(outputs[0]).hexdigest()
    return outputs[0], inputs

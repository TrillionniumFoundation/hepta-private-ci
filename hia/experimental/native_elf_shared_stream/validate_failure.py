"""Exercise a real native second-window refusal without altering the observer."""
import argparse
import ast
import json
from pathlib import Path
import sys

from execute import CAPACITY, MAX_OBJECT, invoke, sha, unique

HERE = Path(__file__).resolve().parent
HIA = HERE.parents[1]
FIXTURE = r"""
def probe(s:readbuf, o:mutbuf, w:mutbuf) -> u32:
    if length(w) < 256 or length(o) != 1048576:
        return 4294967295
    if control(w, 16) != 0:
        return 4294967295
    fill_range(o, 0, length(o), 0)
    put(w, 32, 1048577)
    put(w, 40, 1048576)
    return 1048576

def control(w:mutbuf, at:u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(w, at + i) << (i * 8))
        i = i + 1
    return value

def put(w:mutbuf, at:u64, value:u64) -> u64:
    i = 0
    while i < 8:
        store(w, at + i, (value >> (i * 8)) & 255)
        i = i + 1
    return 0
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hepta-root", required=True, type=Path)
    parser.add_argument("--kernel-build", required=True, type=Path)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--source-object", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    args.hepta_root = args.hepta_root.resolve(strict=True)
    args.output = args.output.resolve()
    assert not args.output.is_relative_to(args.hepta_root) and not args.output.is_relative_to(HIA.parent)
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(args.hepta_root))
    from hepta.hia_agent_assembly import render_assembly
    from tools.generate_hia_selfhost import Builder, compact_authoring_cfg, total_scalar_functions
    from tools.qualify_hia_selfhost import compile_stage
    from validate_kernel import snapshot
    kernel, selected, obj = snapshot(args.hepta_root, args.kernel_build, args.kernel_build_sha256)
    nodes = ast.parse(FIXTURE).body
    names = {node.name: "f" + str(index) for index, node in enumerate(nodes)}
    signatures = {node.name: ([arg.annotation.id for arg in node.args.args], node.returns.id) for node in nodes}
    functions = []
    for node in nodes:
        builder = Builder(node, names, signatures, total_scalar_functions(nodes))
        builder.statements(node.body)
        functions.append({"name": names[node.name], "params": [builder.param(p) for p in builder.params],
                          "returns": [builder.returns], "effects": ["read", "write", "trap"],
                          "entry": "b0", "blocks": builder.blocks})
    document = compact_authoring_cfg({"schema": "hepta.hia.program.v8",
                                     "module": "codex_native_shared_protocol_refusal_fixture", "functions": functions})
    source = render_assembly(document).encode()
    (args.output / "fixture.hepta").write_bytes(source)
    report = {"schema": "codex.hia.shared-stream-failure-qualification.v1", "status": "running",
              "scope": "real native protocol refusal fixture and bounded host admission; not GNU linker equivalence",
              "kernel_build_sha256": args.kernel_build_sha256,
              "fixture_source_sha256": sha(source), "observer_sha256": sha((HERE / "child.py").read_bytes()),
              "driver_sha256": sha((HERE / "execute.py").read_bytes()), "cases": []}
    try:
        image, compilation = compile_stage(args.output, "protocol_refusal", Path(kernel["compiler_path"]), source)
        report["fixture_compilation"] = compilation
        case = args.output / "second-window-refusal"
        error = None
        try:
            invoke(image, sha(image.read_bytes()), args.source_object, case)
        except RuntimeError as failure:
            error = str(failure)
        assert error and "native stream refused or returned invalid status" in error
        driver = json.loads((case / "driver.json").read_bytes(), object_pairs_hook=unique)
        assert driver["status"] == "failed" and driver["returncode"] != 0
        assert (case / "output.partial.bin").read_bytes() == b"\0" * CAPACITY
        assert not (case / "invocation.json").exists() and not (case / "complete.so").exists()
        assert (case / "stdout").read_bytes() == b""
        report["cases"].append({"name": "second-window-native-refusal", "status": "passed",
                                "partial_bytes": CAPACITY, "complete_output_returned": False,
                                "partial_sha256": sha((case / "output.partial.bin").read_bytes()),
                                "failed_driver_sha256": sha((case / "driver.json").read_bytes()),
                                "exception": error, "native_fixture_image_sha256": sha(image.read_bytes())})
        huge = args.output / "oversized-object.o"
        with huge.open("wb") as stream:
            stream.truncate(MAX_OBJECT + 1)
        for name, selected_image, expected_hash, source_object in [
                ("source-over-bound", selected, kernel["image_sha256"], huge),
                ("selected-image-hash-differs", selected, "0" * 64, args.source_object)]:
            case = args.output / name
            try:
                invoke(selected_image, expected_hash, source_object, case)
            except ValueError as error:
                assert not case.exists()
                report["cases"].append({"name": name, "status": "passed", "refused_before_child": True,
                                        "error": str(error)})
            else:
                raise AssertionError(name + " was accepted")
        snapshot(args.hepta_root, args.kernel_build, args.kernel_build_sha256)
        report.update(status="passed", checked_cases=len(report["cases"]), skipped=0)
    except BaseException as error:
        report.update(status="failed", error=type(error).__name__ + ": " + str(error))
        raise
    finally:
        (args.output / "failure-qualification.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key not in ("fixture_compilation", "cases")}), flush=True)


if __name__ == "__main__":
    main()

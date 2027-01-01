"""Portable exact cross-validation; canonical and reference roots are explicit."""
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import importlib
import io
import json
import platform
import sys
import tarfile
import tempfile
import time
import types

sys.dont_write_bytecode = True


def load_models(canonical_root, reference_root):
    def package(name, directory):
        module = types.ModuleType(name)
        module.__path__ = [str(directory)]
        sys.modules[name] = module
        if "." in name:
            parent, child = name.rsplit(".", 1)
            setattr(sys.modules[parent], child, module)
    package("_hcsn_canonical", canonical_root / "tools/hcsn/binary_stopping_field_20261231")
    current = importlib.import_module("_hcsn_canonical.arbitrary_prior")
    solver = importlib.import_module("_hcsn_canonical.arbitrary_solver")
    for name, relative in (("tools", "tools"), ("tools.hcsn", "tools/hcsn"),
            ("tools.hcsn.binary_stopping_field_20261231", "tools/hcsn/binary_stopping_field_20261231"),
            ("tools.hcsn.arbitrary_prior_stopping_20261231", "tools/hcsn/arbitrary_prior_stopping_20261231")):
        package(name, reference_root / relative)
    frozen = importlib.import_module("tools.hcsn.arbitrary_prior_stopping_20261231.field")
    oracle = importlib.import_module("tools.hcsn.arbitrary_prior_stopping_20261231.qualify")
    return (current.ArbitraryPriorStoppingField, current.LoadedArbitraryPriorHead,
            solver.ConstructionBudgetExceeded, frozen.ArbitraryPriorHead, oracle.absorbing)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def compare(canonical_root, reference_root, protocol_path, destination, archive_info=None):
    protocol = json.loads(protocol_path.read_text())
    manifest_path = reference_root / protocol["reference_manifest"]
    if sha(manifest_path.read_bytes()) != protocol["reference_manifest_sha256"]:
        raise ValueError("reference manifest differs from frozen v3")
    frozen = json.loads(manifest_path.read_text())
    reference_protocol = json.loads((reference_root / protocol["reference_protocol"]).read_text())
    saved = reference_root / protocol["reference_heads"]
    paths = {"canonical/"+relative: canonical_root / relative for relative in protocol["canonical_sources"]}
    paths.update({"reference/"+item["path"]: reference_root / item["path"] for item in frozen["files"]})
    paths.update(validator=Path(__file__), protocol=protocol_path, reference_manifest=manifest_path)
    hashes = lambda: {label: sha(path.read_bytes()) for label, path in paths.items()}
    result = dict(schema="hepta.arbitrary-prior-portable-cross-validation-result.v1", status="running",
        protocol=protocol, python=platform.python_version(), reference_archive=archive_info,
        reference_mode="archive" if archive_info else "extracted_source_root",
        sources_before=hashes(), cases=[], schema_rejections=[])
    started, cpu = time.perf_counter(), time.process_time()
    if destination.exists():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    models = {}
    try:
        for item in frozen["files"]:
            assert sha((reference_root / item["path"]).read_bytes()) == item["sha256"]
        for relative, expected in protocol["canonical_sources"].items():
            assert sha((canonical_root / relative).read_bytes()) == expected
        result["canonical_profile_sources_verified"] = True
        (ArbitraryPriorStoppingField, LoadedArbitraryPriorHead, ConstructionBudgetExceeded,
         ArbitraryPriorHead, absorbing) = load_models(canonical_root, reference_root)
        for case in reference_protocol["cases"]:
            b, p, c = (F(*case[key]) for key in ("prior", "accuracy", "cost"))
            reference_payload = (saved / (case["name"] + ".json")).read_bytes()
            reference = json.loads(reference_payload)
            try:
                model = ArbitraryPriorStoppingField(b, p, c)
            except ConstructionBudgetExceeded as error:
                expected = protocol["expected_profile_rejection"]
                assert case["name"] == expected["name"] and error.limit == expected["canonical_limit"]
                assert len(reference["envelope"]) == expected["reference_interior_states"]
                result["cases"].append(dict(name=case["name"], expected_rejection=error.limit,
                                            reference_interior_states=len(reference["envelope"])))
                continue
            models[case["name"]] = model
            current = model.document()
            assert current["interior_indices"] == reference["envelope"]
            for key in protocol["semantic_fields"]:
                assert current[key] == reference[key], (case["name"], key)
            s = model.solution
            assert s.policy_evaluations <= len(s.interior) + 1
            additions = [k for group in s.improvement_additions for k in group]
            assert all(s.improvement_additions) and len(additions) == len(set(additions))
            assert set(additions) == {k for k, a in zip(s.indices, s.actions) if a == 2}
            head = LoadedArbitraryPriorHead(model.dumps())
            policy = {k: action == 2 for k, action in zip(s.indices, s.actions)}
            chain = absorbing(list(s.indices), b, p, policy)
            for i, (success, steps, absorption) in enumerate(chain):
                assert absorption == 1 and success == s.success_probabilities[i]
                assert steps == s.expected_steps[i] and success-c*steps == s.values[i]
                observed = head.forward(i)
                assert observed["q"] == s.weights[i] and observed["action"] == s.actions[i]
                if s.actions[i] == 2:
                    assert s.indices[head.observe(i, "negative")] == s.indices[i]-1
                    assert s.indices[head.observe(i, "positive")] == s.indices[i]+1
            result["cases"].append(dict(name=case["name"], states=len(s.indices),
                interior=len(s.interior), policy_evaluations=s.policy_evaluations,
                policy_evaluation_bound=len(s.interior)+1, exact_semantics_equal=True,
                exact_hidden_chain_error="0", canonical_artifact_sha256=sha(model.dumps()),
                reference_artifact_sha256=sha(reference_payload)))
        outside = models["external_one_step_continuation"].solution
        assert outside.actions[outside.initial_state] != 2
        assert outside.actions[outside.indices.index(1)] == 2
        assert outside.weights[outside.initial_state][2] == F(42713, 50000)
        result["external_initial_true_observe_q"] = [42713, 50000]
        original = (saved / "half_classic.json").read_bytes()
        canonical = models["half_classic"].dumps()
        assert json.loads(original)["schema"] == json.loads(canonical)["schema"] and original != canonical
        for name, loader, payload in (("canonical_loader_on_reference", LoadedArbitraryPriorHead, original),
                                      ("reference_loader_on_canonical", ArbitraryPriorHead, canonical)):
            try:
                loader(payload)
            except ValueError as error:
                result["schema_rejections"].append(dict(name=name, message=str(error)))
            else:
                raise AssertionError(name)
        result["status"] = "passed"
    except Exception as error:
        result["status"], result["error"] = "failed", repr(error)
        raise
    finally:
        result["sources_after"] = hashes()
        if result["sources_before"] != result["sources_after"]:
            result["status"] = "failed_source_change"
        result.update(wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)
        with destination.open("x") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        print(json.dumps({k: result[k] for k in ("status", "wall_seconds", "cpu_seconds")}, sort_keys=True))
    if result["status"] != "passed":
        raise RuntimeError("comparison failed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--canonical-root", type=Path, required=True)
    reference = parser.add_mutually_exclusive_group(required=True)
    reference.add_argument("--reference-root", type=Path, help="Extracted frozen_reference source root")
    reference.add_argument("--reference-archive", type=Path, help="Pinned FROZEN_REFERENCE_V3.tar.gz")
    parser.add_argument("--protocol", type=Path,
                        default=Path(__file__).with_name("CROSS_VALIDATION_PROTOCOL.json"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    canonical_root, output, protocol_path = (p.resolve() for p in (args.canonical_root, args.output, args.protocol))
    if output.exists():
        raise FileExistsError(output)
    if args.reference_root:
        compare(canonical_root, args.reference_root.resolve(), protocol_path, output)
        return
    protocol = json.loads(protocol_path.read_text())
    expected = protocol["reference_archive"]
    if args.reference_archive.stat().st_size != expected["bytes"]:
        raise ValueError("reference archive size differs from frozen v3")
    raw = args.reference_archive.read_bytes()
    if sha(raw) != expected["sha256"]:
        raise ValueError("reference archive identity differs from frozen v3")
    with tempfile.TemporaryDirectory(prefix="hcsn-reference-") as temp:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            for member in archive.getmembers():
                relative = PurePosixPath(member.name)
                if relative.is_absolute() or ".." in relative.parts or not member.isfile():
                    raise ValueError("reference archive contains an unsupported entry")
                target = Path(temp).joinpath(*relative.parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
        compare(canonical_root, Path(temp) / "frozen_reference", protocol_path, output, expected)


if __name__ == "__main__":
    main()

"""Exercise real request construction and the executor's pure identity guard.

Synthetic artifact references are data fixtures only. No MCP, oracle, prepare,
ELF, VM, proof, model, or remote process is invoked by this local precheck.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from identity_contract import STAGES, expected_identity, identity_from_documents
from identity_contract import validate_request_identity
from make_request import build_payload
from qualification_io import create_bytes, create_json, read_json


NODE_DRIVER = r"""
import fs from 'node:fs';
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
let failed = false;
for (const item of input.cases) {
  let accepted = false, error = null;
  try { checkedRequestIdentity(item.stage, item.request, item.expected); accepted = true; }
  catch (exc) { error = String(exc); }
  const row = {kind:'request', id:item.id, accepted, expected_accept:item.accept, error};
  process.stdout.write(JSON.stringify(row) + '\n');
  if (accepted !== item.accept) { failed = true; break; }
}
if (!failed) {
  for (const item of input.namespace_cases) {
    let accepted = false, actual = null, error = null;
    try { actual = requestStoreKey(...item.arguments); accepted = true; }
    catch (exc) { error = String(exc); }
    const pass = accepted === item.accept && (!accepted || actual === item.expected);
    process.stdout.write(JSON.stringify({kind:'namespace', id:item.id, accepted, actual,
      expected_accept:item.accept, pass, error}) + '\n');
    if (!pass) { failed = true; break; }
  }
}
process.exitCode = failed ? 1 : 0;
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    phase = "fixture_construction"
    try:
        source = args.source
        protocol = read_json(source / "PROTOCOL.json")
        profile = read_json(source / "CONTEXT_PROFILE.json")
        names = ("source", "workload", "objective", "cost", "candidate",
                 "native_artifact", "core_receipt", "build_receipt",
                 "encoding_receipt", "lowering_receipt")
        inputs = {"source": "posterior16.hia", "workload": "WORKLOAD.json",
                  "objective": "OBJECTIVE.json", "cost": "COST_POLICY.json"}
        references = {}
        for name in names:
            identity = hashlib.sha256(("synthetic-identity-only/" + name).encode()).hexdigest()
            digest = hashlib.sha256((source / inputs[name]).read_bytes()).hexdigest() if name in inputs else identity
            references[name] = {"id": "a-" + identity[:32], "sha256": digest,
                                "uri": "hia://synthetic-identity-only/" + identity}
        references["context"] = {"id": "ctx-synthetic-identity-only", "sha256": "a" * 64}
        cases = []
        for stage in STAGES:
            expected = expected_identity(stage, source)
            request = build_payload(stage, source, source / "WORKLOAD.json", references)
            for variant in ("valid", "old_v1_key", "old_v2_key", "old_v3_key", "catalog_mismatch", "tool_mismatch"):
                current = copy.deepcopy(request)
                if variant.startswith("old_"):
                    version = variant.removeprefix("old_").removesuffix("_key")
                    current["arguments"]["request_key"] = "ndu-hia-posterior16-29c21622-20261225-" + version + "/" + stage
                elif variant == "catalog_mismatch":
                    current["arguments"]["catalog_sha256"] = "0" * 64
                elif variant == "tool_mismatch":
                    current["tool"] = "mcp__codex_apps__h_hia_adopt"
                cases.append({"id": stage + "/" + variant, "stage": stage,
                              "request": current, "expected": expected, "accept": variant == "valid"})
        prefix = protocol["request_identity"]["prefix"]
        manifest = "b" * 64
        namespace_cases = []
        for stage in STAGES:
            namespace_cases.append({"id": stage, "arguments": [prefix, manifest, stage, 0],
                                    "accept": True, "expected": "hia_posterior_original/" + prefix + "/" + manifest + "/" + stage + "/0"})
        variants = ((prefix.rsplit("-v", 1)[0] + "-v2", manifest, "source", 0),
                    (prefix, "c" * 64, "source", 0), (prefix, manifest, "source", 1))
        for index, values in enumerate(variants):
            namespace_cases.append({"id": "distinct/" + str(index), "arguments": list(values), "accept": True,
                                    "expected": "hia_posterior_original/" + values[0] + "/" + values[1] + "/" + values[2] + "/" + str(values[3])})
        invalid = ((prefix + "\n", manifest, "source", 0), (prefix, manifest + "\n", "source", 0),
                   (prefix, manifest, "constructor", 0), (prefix, manifest, "source", -1),
                   (prefix, manifest, "source", 100), (prefix, manifest, "source", "0"))
        for index, values in enumerate(invalid):
            namespace_cases.append({"id": "reject/" + str(index), "arguments": list(values), "accept": False})
        assert len(cases) == 66 and len(namespace_cases) == 20
        assert len({x["expected"] for x in namespace_cases if x["accept"]}) == 14
        fixtures = {"scope": "synthetic request-construction and identity checks; references never submitted",
                    "cases": cases, "namespace_cases": namespace_cases}
        create_json(args.output / "INPUTS.original.json", fixtures)
        phase = "python_identity_guard"
        python_rows = []
        for case in cases:
            try:
                validate_request_identity(case["request"], case["expected"])
                accepted = True
            except ValueError:
                accepted = False
            row = {"id": case["id"], "accepted": accepted, "expected_accept": case["accept"]}
            python_rows.append(row)
            create_json(args.output / "python_rows" / (str(len(python_rows)).zfill(3) + ".json"), row)
            if accepted != case["accept"]:
                raise RuntimeError("Python identity mismatch: " + case["id"])
        phase = "protocol_format_guard"
        invalid_docs = []
        bad_prefixes = ["", "../v3", prefix + "\n", prefix.rsplit("-v", 1)[0] + "-v03",
                        "ndu-hia-posterior16-29c21622-20261225-v" + "9" * 200, 3]
        for bad in bad_prefixes:
            document = copy.deepcopy(protocol)
            document["request_identity"]["prefix"] = bad
            invalid_docs.append(("source", document, profile))
        for bad in ("g" * 64, "a" * 63, None):
            document = copy.deepcopy(profile)
            document["catalog_sha256"] = bad
            invalid_docs.append(("source", protocol, document))
        for stage in ("adopt", "constructor"):
            invalid_docs.append((stage, protocol, profile))
        create_json(args.output / "INVALID_IDENTITY_DOCUMENTS.original.json", invalid_docs)
        for values in invalid_docs:
            try:
                identity_from_documents(*values)
            except ValueError:
                continue
            raise RuntimeError("malformed protocol identity accepted")
        phase = "same_executor_javascript_guard"
        executor = (source / "mcp_execute.mjs").read_text()
        begin, end = "// BEGIN_PAIRED_IDENTITY_GUARD", "// END_PAIRED_IDENTITY_GUARD"
        assert executor.count(begin) == executor.count(end) == 1
        guard = executor.split(begin, 1)[1].split(end, 1)[0]
        assert executor.count("checkedRequestIdentity(config.stage, request, expected)") == 1
        assert executor.count("requestStoreKey(expected.prefix, config.source_manifest_sha256, config.stage, record.index)") == 1
        code = guard + NODE_DRIVER
        create_bytes(args.output / "SAME_EXECUTOR_GUARD.mjs", code.encode())
        node = shutil.which("node")
        if node is None:
            raise RuntimeError("Node is required for the real JavaScript guard precheck")
        try:
            result = subprocess.run([node, "--input-type=module", "-e", code],
                                    input=json.dumps(fixtures).encode(), capture_output=True, timeout=20)
        except subprocess.TimeoutExpired as exc:
            create_bytes(args.output / "node.stdout.original.jsonl", exc.stdout or b"")
            create_bytes(args.output / "node.stderr.original.txt", exc.stderr or b"")
            raise
        create_bytes(args.output / "node.stdout.original.jsonl", result.stdout)
        create_bytes(args.output / "node.stderr.original.txt", result.stderr)
        if result.returncode != 0:
            raise RuntimeError("same executor JavaScript guard failed")
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        assert len(rows) == 86
        for case, row in zip(cases, rows[:66], strict=True):
            assert case["id"] == row["id"] and row["accepted"] == case["accept"]
        assert all(row["pass"] for row in rows[66:])
        identities = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                      for path in (source / "make_request.py", source / "identity_contract.py",
                                   source / "mcp_execute.mjs", source / "PROTOCOL.json", source / "CONTEXT_PROFILE.json")}
        create_json(args.output / "RESULT.json", {"status": "passed", "source_identities": identities,
                    "full_builder_stages": 11, "python_request_checks": 66,
                    "same_executor_js_request_checks": 66, "namespace_checks": 20,
                    "protocol_format_rejections": 11, "remote_tools_called": 0,
                    "prepare_or_scientific_matrix_runs": 0, "model_native_vm_solver_calls": 0,
                    "guard_text_sha256": hashlib.sha256(guard.encode()).hexdigest(),
                    "synthetic_references_never_submitted": True})
    except Exception as exc:
        create_json(args.output / "FAILURE.json", {"phase": phase, "error": str(exc),
                    "remote_tools_called": 0, "source_identity_precheck_only": True})
        raise


if __name__ == "__main__":
    main()

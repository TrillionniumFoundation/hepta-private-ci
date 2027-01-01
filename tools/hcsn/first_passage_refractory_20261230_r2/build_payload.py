"""Rebuild the frozen Colab source, without executing qualification."""
import argparse
import hashlib
import json
from pathlib import Path
HASHES = {"tools/hcsn/first_passage_refractory_20261230_r2/model.py":"5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8","tools/hcsn/first_passage_refractory_20261230_r2/THEOREM_ZH.md":"35c722fda5570246c684116713dc0c3e4941fa101cfc670d8f51fbdfe0c84211","tools/hcsn/first_passage_refractory_20261230_r2/PROTOCOL_ZH.md":"8a4b28770fb59e8a81b525297ed60bf42448fa5a6f3fad063424c8320dd3fe01","tools/hcsn/first_passage_refractory_20261230_r2/qualify.py":"bbb230923ac8a1f80c4eeb446747af15ecba831e4ad4ca9b2ce9400921aad678","tools/hcsn/first_passage_reset_20261230_r2/model.py":"1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715"}
PREFIX = "\"\"\"Frozen refractory qualification transport; no dependency downloads.\"\"\"\nimport hashlib\nimport json\nimport os\nfrom pathlib import Path\nimport subprocess\nimport sys\nimport time\nSOURCE_COMMIT = \"262c60a466afea693a9f62fbd78ac3e319be8752\"\n"
SUFFIX = "\nroot = Path.cwd() / \"hcsn_first_passage_refractory_work\"\nroot.mkdir(parents=True, exist_ok=True)\nfor relative, source in FILES.items():\n    data = source.encode(\"utf-8\")\n    if hashlib.sha256(data).hexdigest() != HASHES[relative]:\n        raise RuntimeError(\"Frozen transport digest mismatch: \"+relative)\n    path = root / relative\n    path.parent.mkdir(parents=True, exist_ok=True)\n    if path.exists() and path.read_bytes() != data:\n        raise RuntimeError(\"Refusing different existing source: \"+relative)\n    path.write_bytes(data)\ndirectory = root / \"tools/hcsn/first_passage_refractory_20261230_r2\"\noutput = directory / \"RESULTS.json\"\nif output.exists():\n    raise RuntimeError(\"Refusing a repeated science execution in the same work directory\")\nenvironment = dict(os.environ)\nenvironment[\"OPENBLAS_NUM_THREADS\"] = \"1\"\nenvironment[\"OMP_NUM_THREADS\"] = \"1\"\nenvironment.setdefault(\"HCSN_EXECUTION_PROVIDER\", \"HeptaRuntime Colab CPU\")\nenvironment.setdefault(\"HCSN_EXECUTION_ID\", \"hcsn-first-passage-refractory-20261230-colab-v1\")\ncommand = [sys.executable, \"-B\", str(directory/\"qualify.py\"),\n           \"--source-commit\", SOURCE_COMMIT, \"--output\", str(output)]\nstart = time.perf_counter()\ntimed_out = False\ntry:\n    process = subprocess.run(command, cwd=directory, env=environment,\n                             capture_output=True, text=True, timeout=180)\n    returncode, stdout, stderr = process.returncode, process.stdout, process.stderr\nexcept subprocess.TimeoutExpired as error:\n    timed_out = True\n    returncode = None\n    stdout = error.stdout or \"\"\n    stderr = error.stderr or \"\"\n    if isinstance(stdout, bytes): stdout = stdout.decode(\"utf-8\", errors=\"replace\")\n    if isinstance(stderr, bytes): stderr = stderr.decode(\"utf-8\", errors=\"replace\")\nbundle = {\"schema\":\"hepta.hcsn.first-passage-refractory.transport.v1\",\n          \"source_commit\":SOURCE_COMMIT, \"source_sha256\":HASHES,\n          \"provider\":environment[\"HCSN_EXECUTION_PROVIDER\"],\n          \"execution_id\":environment[\"HCSN_EXECUTION_ID\"],\n          \"command\":command, \"science_returncode\":returncode, \"timed_out\":timed_out,\n          \"subprocess_seconds\":time.perf_counter()-start,\n          \"stdout\":stdout, \"stderr\":stderr,\n          \"result_text\":output.read_text() if output.exists() else None}\ndestination = Path.cwd()/\"hcsn_first_passage_refractory_bundle.json\"\ndestination.write_text(json.dumps(bundle, indent=2, ensure_ascii=False, allow_nan=False)+\"\\n\")\nprint(stdout, end=\"\")\nprint(json.dumps({\"bundle\":destination.name,\"science_returncode\":returncode,\n                  \"timed_out\":timed_out,\"artifact_sha256\":hashlib.sha256(destination.read_bytes()).hexdigest()}))\n"
PAYLOAD_SHA256 = "bfa0477e432f53ac2dd42bb2423d5c1d67e2f59549463eaf349f771d96f1df30"

def build(root):
    files = {}
    for relative, expected in HASHES.items():
        data = (root/relative).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError("Frozen source digest mismatch: "+relative)
        files[relative] = data.decode("utf-8")
    payload = PREFIX+"FILES = "+json.dumps(files, ensure_ascii=False, separators=(",",":"))+"\n"
    payload += "HASHES = "+json.dumps(HASHES, separators=(",",":"))+"\n"+SUFFIX
    if hashlib.sha256(payload.encode("utf-8")).hexdigest() != PAYLOAD_SHA256:
        raise RuntimeError("Rebuilt transport digest mismatch")
    return payload


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    payload = build(arguments.root)
    if arguments.output.exists() and arguments.output.read_text() != payload:
        raise RuntimeError("Refusing different existing payload")
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(payload)
    print(json.dumps({"mode":"rebuild_only_no_science",
                      "source_commit":"262c60a466afea693a9f62fbd78ac3e319be8752",
                      "payload_sha256":PAYLOAD_SHA256, "bytes":len(payload.encode("utf-8"))}))

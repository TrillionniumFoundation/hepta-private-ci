"""Build frozen plaintext transport; no model/oracle calls."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
MANIFEST_TEXT = "{\n  \"schema\": \"hepta.hcsn.window-task-edit.sources.v1\",\n  \"proof_protocol_source_commit\": \"33d684a0e5d36a184f0c4a491ccce8f6c780e7ff\",\n  \"original_window_source_commit\": \"7721f19ce27eac96b2f490326466bd2b1270a77e\",\n  \"original_window_archive_commit\": \"190ee3510770dfcc8a4cbb990c3b9193215584cc\",\n  \"legacy_arithmetic_evaluation\": {\n    \"identity\": \"legacy-fraction-task-guard-20261230-r3-v1\",\n    \"source_commit\": \"33d684a0e5d36a184f0c4a491ccce8f6c780e7ff\",\n    \"model_calls\": 0,\n    \"oracle_calls\": 0,\n    \"input\": {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/RESULTS.json\",\n      \"sha256\": \"7a5cfcec4b5c56e244423df2392984fb86806a86dce3df8de33e6a1ebc1e671f\",\n      \"transport_runtime_dependency\": false\n    }\n  },\n  \"files\": [\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/guard.py\",\n      \"bytes\": 7595,\n      \"sha256\": \"e7994e1b022552168e4611553d586a88e6f866a667dbcc30a37d69eae6229b7b\"\n    },\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/editor.py\",\n      \"bytes\": 6087,\n      \"sha256\": \"00a9e5def5eb2c6432d83690f77e687a3f8fa7b8959308cf74bb075850f09997\"\n    },\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/verify_legacy.py\",\n      \"bytes\": 2527,\n      \"sha256\": \"d7581c9f1f66ff901991dfe1bbc2e6e63d7a1e63d69d8e8211244e500edd9ae5\"\n    },\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/qualify.py\",\n      \"bytes\": 17969,\n      \"sha256\": \"a6940122e9321009c977296284cc5ecc2e19b21e023b5e80991aa566267355d5\"\n    },\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/PROTOCOL_ZH.md\",\n      \"bytes\": 4133,\n      \"sha256\": \"25efe0fcdd1e56cd3bfadae274d0ee84e9fc183d18d0b3024b88bbce23c2f3f9\"\n    },\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/THEOREM_ZH.md\",\n      \"bytes\": 3120,\n      \"sha256\": \"e4b73983bb329c7132ee8b74d0460c53f182c405a8a826747e5eff90f2e7bc86\"\n    },\n    {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/model.py\",\n      \"bytes\": 16937,\n      \"sha256\": \"7abc3efaac89f36c60213bca7476bba758da236fd7b7f0e56c5957ed8772150f\"\n    },\n    {\n      \"path\": \"tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py\",\n      \"bytes\": 11926,\n      \"sha256\": \"1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6\"\n    },\n    {\n      \"path\": \"tools/hcsn/first_passage_refractory_20261230_r2/model.py\",\n      \"bytes\": 5276,\n      \"sha256\": \"5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8\"\n    },\n    {\n      \"path\": \"tools/hcsn/first_passage_reset_20261230_r2/model.py\",\n      \"bytes\": 11197,\n      \"sha256\": \"1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715\"\n    },\n    {\n      \"path\": \"tools/hcsn/window_task_edit_20261230_r3/LEGACY_GUARD.json\",\n      \"bytes\": 8305,\n      \"sha256\": \"2fa173c736541e63fb017e27cec17345b030025f5fb740956fb2494f151675cd\"\n    }\n  ]\n}\n"
PREFIX = "\"\"\"Frozen task-aligned refractory edit; plaintext sources, no downloads.\"\"\"\nimport hashlib\nimport json\nimport os\nfrom pathlib import Path\nimport subprocess\nimport sys\nimport time\nimport zipfile\n"
SUFFIX = "\nwork = Path.cwd() / \"hcsn_window_task_edit_work\"\nwork.mkdir(parents=True, exist_ok=True)\nfor relative, source in FILES.items():\n    data = source.encode(\"utf-8\")\n    if hashlib.sha256(data).hexdigest() != HASHES[relative]:\n        raise RuntimeError(\"Frozen transport digest mismatch: \"+relative)\n    path = work/relative\n    path.parent.mkdir(parents=True, exist_ok=True)\n    if path.exists() and path.read_bytes() != data:\n        raise RuntimeError(\"Refusing different existing source: \"+relative)\n    path.write_bytes(data)\ndirectory = work/\"tools/hcsn/window_task_edit_20261230_r3\"\noutput = work/\"results\"\nif output.exists():\n    raise RuntimeError(\"Refusing a repeated scientific execution in this directory\")\nenvironment = dict(os.environ)\nenvironment[\"OPENBLAS_NUM_THREADS\"] = \"1\"\nenvironment[\"OMP_NUM_THREADS\"] = \"1\"\nenvironment[\"HCSN_EXECUTION_ID\"] = EXECUTION_ID\nenvironment[\"HCSN_EXECUTION_PROVIDER\"] = PROVIDER\ncommand = [sys.executable,\"-B\",str(directory/\"qualify.py\"),\"--source-commit\",SOURCE_COMMIT,\n           \"--output-directory\",str(output)]\nstart = time.perf_counter()\ntimed_out = False\ntry:\n    process = subprocess.run(command,cwd=directory,env=environment,\n                             capture_output=True,text=True,timeout=120)\n    returncode,stdout,stderr = process.returncode,process.stdout,process.stderr\nexcept subprocess.TimeoutExpired as error:\n    timed_out = True\n    returncode = None\n    stdout,stderr = error.stdout or \"\",error.stderr or \"\"\n    if isinstance(stdout,bytes): stdout = stdout.decode(\"utf-8\",errors=\"replace\")\n    if isinstance(stderr,bytes): stderr = stderr.decode(\"utf-8\",errors=\"replace\")\n\noutput.mkdir(parents=True,exist_ok=True)\n(output/\"SCIENCE_STDOUT.txt\").write_text(stdout)\n(output/\"SCIENCE_STDERR.txt\").write_text(stderr)\nmetadata = {\"schema\":\"hepta.hcsn.window-task-edit.transport.v1\",\"source_commit\":SOURCE_COMMIT,\n            \"source_sha256\":HASHES,\"execution_id\":EXECUTION_ID,\"provider\":PROVIDER,\n            \"science_returncode\":returncode,\"timed_out\":timed_out,\n            \"subprocess_seconds\":time.perf_counter()-start,\"command\":command}\n(output/\"RUN_METADATA.json\").write_text(json.dumps(metadata,indent=2,allow_nan=False)+\"\\n\")\ndestination = Path.cwd()/\"WINDOW_TASK_EDIT_V1.zip\"\nwith zipfile.ZipFile(destination,\"x\") as archive:\n    for path in sorted(output.rglob(\"*\")):\n        if path.is_symlink():\n            raise RuntimeError(\"Unexpected symlink in scientific output\")\n        if path.is_file():\n            info = zipfile.ZipInfo(\"results/\"+path.relative_to(output).as_posix(),date_time=(1980,1,1,0,0,0))\n            info.compress_type = zipfile.ZIP_DEFLATED\n            info.external_attr = 0o100644 << 16\n            archive.writestr(info,path.read_bytes(),compresslevel=6)\nprint(stdout,end=\"\")\nprint(json.dumps({\"archive\":destination.name,\"science_returncode\":returncode,\n                  \"timed_out\":timed_out,\"artifact_sha256\":hashlib.sha256(destination.read_bytes()).hexdigest()}))\n"
DIRECTORY = "tools/hcsn/window_task_edit_20261230_r3"

def build(root,source_commit,execution_id,provider):
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("A full published source commit is required")
    path=DIRECTORY+"/SOURCE_MANIFEST.json"
    if (root/path).read_text()!=MANIFEST_TEXT:
        raise RuntimeError("Frozen source manifest differs")
    files,hashes={},{}
    for row in json.loads(MANIFEST_TEXT)["files"]:
        data=(root/row["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise RuntimeError("Frozen source differs: "+row["path"])
        files[row["path"]]=data.decode("utf-8")
        hashes[row["path"]]=row["sha256"]
    files[path]=MANIFEST_TEXT
    hashes[path]=hashlib.sha256(MANIFEST_TEXT.encode()).hexdigest()
    text=PREFIX+"SOURCE_COMMIT = "+repr(source_commit)+"\n"
    text+="EXECUTION_ID = "+repr(execution_id)+"\nPROVIDER = "+repr(provider)+"\n"
    text+="FILES = "+json.dumps(files,ensure_ascii=False,separators=(",",":"))+"\n"
    text+="HASHES = "+json.dumps(hashes,separators=(",",":"))+"\n"+SUFFIX
    ast.parse(text)
    return text

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[3])
    parser.add_argument("--source-commit",required=True)
    parser.add_argument("--execution-id",default="hcsn-window-task-edit-20261230-colab-v1")
    parser.add_argument("--provider",default="HeptaRuntime Colab CPU")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    source=build(args.root,args.source_commit,args.execution_id,args.provider)
    if args.output.exists() and args.output.read_text()!=source:
        raise RuntimeError("Refuse replacing a different payload")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(source)
    print(json.dumps({"mode":"build and syntax only; no science","source_commit":args.source_commit,
        "source_sha256":hashlib.sha256(source.encode()).hexdigest(),
        "source_bytes":len(source.encode()),"path":str(args.output)}))

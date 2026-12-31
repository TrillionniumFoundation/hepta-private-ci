"""Build the registered plaintext transport without running a model."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
MANIFEST_TEXT = "{\n  \"schema\": \"hepta.hcsn.frozen-window-network.sources.v1\",\n  \"protocol_commit\": \"032cf1ad3445b718d21a567ad71288527edb1362\",\n  \"model_commit\": \"6de87c1e95e4fd6887ff570a3ab493b2fa11558f\",\n  \"editor_commit\": \"65abec96e68b8fc46672a5cb692fe732b97871fa\",\n  \"refractory_qualified_commit\": \"fbe765ee4e4d900b3f1d6660da056ce5e22ed1a1\",\n  \"files\": [\n    {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/model.py\",\n      \"bytes\": 16937,\n      \"sha256\": \"7abc3efaac89f36c60213bca7476bba758da236fd7b7f0e56c5957ed8772150f\"\n    },\n    {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/editor.py\",\n      \"bytes\": 6030,\n      \"sha256\": \"3e831012050ea77a91d6d382e8913bb8947b0d1888e42c40b08e15ab1e2bb8c8\"\n    },\n    {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/qualify.py\",\n      \"bytes\": 20805,\n      \"sha256\": \"221791f17b2dd00fe69067649cbd0cbe4fe9f46b074a5969487de581c67aa5c7\"\n    },\n    {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/THEOREM_ZH.md\",\n      \"bytes\": 3497,\n      \"sha256\": \"8a792cca0b36c58507a40ca2cc6750ea8e65fa3e61fa9c13e6f2401d5a607aa2\"\n    },\n    {\n      \"path\": \"tools/hcsn/free_boundary_renewal_network_20261230_r2/PROTOCOL_ZH.md\",\n      \"bytes\": 2295,\n      \"sha256\": \"5e1c381497575a2f021e66a9de2e37d0b2e2e8d149225fb6385e8a4e15b68fa7\"\n    },\n    {\n      \"path\": \"tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py\",\n      \"bytes\": 11926,\n      \"sha256\": \"1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6\"\n    },\n    {\n      \"path\": \"tools/hcsn/first_passage_refractory_20261230_r2/model.py\",\n      \"bytes\": 5276,\n      \"sha256\": \"5a7d3854c794e1d3b4ddfd019d57afd00213c09e14475ece782276a49bd904b8\"\n    },\n    {\n      \"path\": \"tools/hcsn/first_passage_reset_20261230_r2/model.py\",\n      \"bytes\": 11197,\n      \"sha256\": \"1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715\"\n    }\n  ]\n}\n"
PREFIX = "\"\"\"Frozen HCSN window qualification; plaintext sources, no downloads.\"\"\"\nimport hashlib\nimport json\nimport os\nfrom pathlib import Path\nimport subprocess\nimport sys\nimport time\nimport zipfile\n"
SUFFIX = "\nwork = Path.cwd() / \"hcsn_window_network_work\"\nwork.mkdir(parents=True, exist_ok=True)\nfor relative, source in FILES.items():\n    data = source.encode(\"utf-8\")\n    if hashlib.sha256(data).hexdigest() != HASHES[relative]:\n        raise RuntimeError(\"Frozen transport digest mismatch: \"+relative)\n    path = work/relative\n    path.parent.mkdir(parents=True, exist_ok=True)\n    if path.exists() and path.read_bytes() != data:\n        raise RuntimeError(\"Refusing different existing source: \"+relative)\n    path.write_bytes(data)\ndirectory = work/\"tools/hcsn/free_boundary_renewal_network_20261230_r2\"\noutput = work/\"results\"\nif output.exists():\n    raise RuntimeError(\"Refusing a repeated scientific execution in this directory\")\nenvironment = dict(os.environ)\nenvironment[\"OPENBLAS_NUM_THREADS\"] = \"1\"\nenvironment[\"OMP_NUM_THREADS\"] = \"1\"\nenvironment[\"HCSN_EXECUTION_ID\"] = EXECUTION_ID\nenvironment[\"HCSN_EXECUTION_PROVIDER\"] = PROVIDER\ncommand = [sys.executable,\"-B\",str(directory/\"qualify.py\"),\"--source-commit\",SOURCE_COMMIT,\n           \"--output-directory\",str(output)]\nstart = time.perf_counter()\ntimed_out = False\ntry:\n    process = subprocess.run(command,cwd=directory,env=environment,\n                             capture_output=True,text=True,timeout=240)\n    returncode,stdout,stderr = process.returncode,process.stdout,process.stderr\nexcept subprocess.TimeoutExpired as error:\n    timed_out = True\n    returncode = None\n    stdout,stderr = error.stdout or \"\",error.stderr or \"\"\n    if isinstance(stdout,bytes): stdout = stdout.decode(\"utf-8\",errors=\"replace\")\n    if isinstance(stderr,bytes): stderr = stderr.decode(\"utf-8\",errors=\"replace\")\n\noutput.mkdir(parents=True,exist_ok=True)\n(output/\"SCIENCE_STDOUT.txt\").write_text(stdout)\n(output/\"SCIENCE_STDERR.txt\").write_text(stderr)\nmetadata = {\"schema\":\"hepta.hcsn.window-network.transport.v1\",\"source_commit\":SOURCE_COMMIT,\n            \"source_sha256\":HASHES,\"execution_id\":EXECUTION_ID,\"provider\":PROVIDER,\n            \"science_returncode\":returncode,\"timed_out\":timed_out,\n            \"subprocess_seconds\":time.perf_counter()-start,\"command\":command}\n(output/\"RUN_METADATA.json\").write_text(json.dumps(metadata,indent=2,allow_nan=False)+\"\\n\")\ndestination = Path.cwd()/\"WINDOW_NETWORK_V1.zip\"\nwith zipfile.ZipFile(destination,\"x\") as archive:\n    for path in sorted(output.rglob(\"*\")):\n        if path.is_symlink():\n            raise RuntimeError(\"Unexpected symlink in scientific output\")\n        if path.is_file():\n            info = zipfile.ZipInfo(\"results/\"+path.relative_to(output).as_posix(),date_time=(1980,1,1,0,0,0))\n            info.compress_type = zipfile.ZIP_DEFLATED\n            info.external_attr = 0o100644 << 16\n            archive.writestr(info,path.read_bytes(),compresslevel=6)\nprint(stdout,end=\"\")\nprint(json.dumps({\"archive\":destination.name,\"science_returncode\":returncode,\n                  \"timed_out\":timed_out,\"artifact_sha256\":hashlib.sha256(destination.read_bytes()).hexdigest()}))\n"

DIRECTORY = "tools/hcsn/free_boundary_renewal_network_20261230_r2"

def build(root,source_commit,execution_id,provider):
    if len(source_commit)!=40 or any(c not in "0123456789abcdef" for c in source_commit):
        raise ValueError("Full published source commit required")
    manifest_path=DIRECTORY+"/SOURCE_MANIFEST.json"
    if (root/manifest_path).read_text()!=MANIFEST_TEXT:
        raise RuntimeError("Source manifest bytes differ")
    files,hashes={},{}
    for row in json.loads(MANIFEST_TEXT)["files"]:
        data=(root/row["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise RuntimeError("Frozen source differs: "+row["path"])
        files[row["path"]]=data.decode("utf-8")
        hashes[row["path"]]=row["sha256"]
    files[manifest_path]=MANIFEST_TEXT
    hashes[manifest_path]=hashlib.sha256(MANIFEST_TEXT.encode()).hexdigest()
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
    parser.add_argument("--execution-id",default="hcsn-window-renewal-network-20261230-colab-v1")
    parser.add_argument("--provider",default="HeptaRuntime Colab CPU")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    source=build(args.root,args.source_commit,args.execution_id,args.provider)
    if args.output.exists() and args.output.read_text()!=source:
        raise RuntimeError("Refusing a different existing payload")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(source)
    print(json.dumps({"mode":"build_and_syntax_only_no_science","source_commit":args.source_commit,
        "source_sha256":hashlib.sha256(source.encode()).hexdigest(),"source_bytes":len(source.encode()),
        "path":str(args.output)}))

"""Build a fixed cloud source with stdlib only; never starts scientific work."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import platform
import time

SOURCE_COMMIT = "eec4948988c72c1082fa271c636d99f59db68a72"
REQUEST_ID = "hcsn-ctmc-uniform-r7-20261231-v1"
FIXED_HASHES = {'tools/hcsn/ctmc_uniform_bound_20261231_r7/arithmetic.py': 'a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/model.py': '71c5010277e2cdb28af3aae144869d6042e0d378a43157f1d8aae849c72ddb46', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/qualify.py': 'bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/THEORY_ZH.md': '7975af3856ed6506cdee91018db171f377195dbe35ab1e16135311a178e8598f', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/PROTOCOL_ZH.md': 'ab77a500db629509bf6394ca6063e8c3f001d5790aaaed5eb36b9811afa82a92', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/README.md': 'f23316e47b212606706373f1de8227693fcb915ee4a879051d3d9cb0b69df0d3', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/STATUS.json': 'fb9694ba9f9b6f9b8d5cf14d466d140104c0cfa203fb7c976b7b12652c56e8b8', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/SOURCE_MANIFEST.json': '90bac3cc6f6ec6a5b9efe372ee7eeed8403eb51424ce84eea29a82b0a995b6fc', 'tools/hcsn/ctmc_uniform_bound_20261231_r7/STATIC_CHECK.json': 'bf3756d89c9088bfc374e4ad638fd050b233ef24e040528cb76da76d0f2b9325'}
COMPONENT_HASHES = {'child.py': '8681db23672cb3dade8d5a872af2e15e28aec93568b9765369e98ce19a770fe1', 'controller.py': '18c485ca043bc14ac555c3461bdc24537a4df4437c4e65b9402ea5cffc2691c3'}

def main(source_root, output):
    started=time.perf_counter()
    here=Path(__file__).resolve().parent
    source_root=Path(source_root).resolve()
    output=Path(output)
    receipt_path=output.with_suffix(".STATIC.json")
    if output.exists() or receipt_path.exists():
        raise FileExistsError("Use a new output path; no prepared payload is overwritten")
    files={}
    parsed=[]
    source_bytes=0
    for relative,expected in FIXED_HASHES.items():
        path=source_root/relative
        raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:
            raise ValueError("Frozen source mismatch: "+relative)
        text=raw.decode("utf-8")
        if relative.endswith(".py"):
            ast.parse(text,filename=relative)
            parsed.append(relative)
        files[relative]=text
        source_bytes+=len(raw)
    components={}
    for name,expected in COMPONENT_HASHES.items():
        raw=(here/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=expected:
            raise ValueError("Frozen runner component mismatch: "+name)
        components[name]=raw.decode("utf-8")
        ast.parse(components[name],filename=name)
    def literal(value):
        return repr(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")))
    source=(
        '"""Frozen CTMC uniform-bound CPU payload; execute only after independent approval."""\n'
        'import json\n'
        'import time\n'
        'PAYLOAD_STARTED=time.perf_counter()\n'
        f"SOURCE_COMMIT={SOURCE_COMMIT!r}\n"
        f"REQUEST_ID={REQUEST_ID!r}\n"
        f"FILES=json.loads({literal(files)})\n"
        f"FILE_SHA256=json.loads({literal(FIXED_HASHES)})\n"
        f"DECLARED_SOURCE_BYTES={source_bytes}\n"
        f"CHILD_CODE={components['child.py']!r}\n"
        f"CHILD_SHA256={COMPONENT_HASHES['child.py']!r}\n"
        +components["controller.py"])
    raw=source.encode("utf-8")
    if len(raw)>262144:
        raise ValueError("Prepared source exceeds the 256 KiB profile precheck")
    ast.parse(source,filename=str(output))
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("xb") as handle:
        handle.write(raw)
    if output.read_bytes()!=raw:
        raise IOError("Prepared source byte readback mismatch")
    receipt={"schema":"hepta.hcsn.ctmc-uniform.payload-preparation.v1",
        "scientific_source_commit":SOURCE_COMMIT,"proposed_request_id":REQUEST_ID,
        "execution_status":"prepared_not_dispatched",
        "provider_accounts_selected":0,"provider_plan_calls":0,"provider_execute_calls":0,
        "scientific_modules_imported":0,"new_scientific_evaluations":0,
        "python":platform.python_version(),"preparation_seconds":time.perf_counter()-started,
        "source_file_count":len(files),"source_bytes":source_bytes,
        "source_python_files_ast_parsed":parsed,
        "runner_component_sha256":COMPONENT_HASHES,
        "builder_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "payload_sha256":hashlib.sha256(raw).hexdigest(),"payload_bytes":len(raw),
        "payload_ast_parsed":True,"source_profile_precheck_bytes":262144,
        "actual_plan_admission":"Not requested; provider admission remains authoritative",
        "artifact_names":["CTMC_UNIFORM_RESULTS.zip","CTMC_UNIFORM_RECEIPT.json"]}
    with receipt_path.open("x",encoding="utf-8") as handle:
        json.dump(receipt,handle,ensure_ascii=False,indent=2)
        handle.write("\n")
    print(json.dumps(receipt,ensure_ascii=False),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--source-root",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    main(args.source_root,args.output)

"""Build a fixed cloud source with stdlib only; never starts scientific work."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import platform
import time

SOURCE_COMMIT = "fbbbf511ddacd43750ce9a0f9e725f3c6130258a"
REQUEST_ID = "hcsn-ctmc-uniform-r7r2-20261231-v2-durable"
FIXED_HASHES = {'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/arithmetic.py': 'a055db0870d8cb0f7413bd7a6619ecb1b3301b8adcb7ba62c78e8b49014ab149', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/model.py': '43cd3e8a817d8b51642a63309744fbcf2d9decff6e60af7ab5ce140cb09154c5', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/qualify.py': 'bdf780b9fec26b777e91fe6b9611a875769a1c93087f5a04042f81d149ea3ef8', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/THEORY_ZH.md': '3fd19555cbd98986a3edcf96e61f48b746fe3a2f459e123cbf88d59654da6761', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/PROTOCOL_ZH.md': '5ecbadc1c939d614c5af18e8438e2a14b847e48c51c776eb5f340c0a1b0f5602', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/README.md': '936589add08ddb9c44cfbbe837c82ec062d7c7b957693dec43ab93533a81a695', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/STATUS.json': '6c35ea3d2be872c00c1ac2b4e53e6065cb3795b29f71e2c6e52981167f26b972', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/SOURCE_MANIFEST.json': '3b48c49fba010d3d137e89bc2476fcbbd358f7f902cf134fb684ea1a09d9733c', 'tools/hcsn/ctmc_uniform_bound_20261231_r7_r2/STATIC_CHECK.json': 'c50fd9c4d75d447361b0120a050cca039760ede3184e9cefbc59fe557830f4ca'}
COMPONENT_HASHES = {'child.py': 'efcf4ac5ae6e5e464a1507e47112a5b342f7a25cdea50e7b6766bdf8eaf1c595', 'controller.py': 'fb2c7415214cbf1ff8f0661b6c254795055505f033fde4a0a345e03e25c66bb5'}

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

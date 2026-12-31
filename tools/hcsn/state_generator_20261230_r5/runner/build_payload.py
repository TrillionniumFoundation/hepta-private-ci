"""Build a fixed cloud source with stdlib only; never starts scientific work."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import platform
import time

SOURCE_COMMIT = "91a95f434195d249c56f75e8a0da54df0572452d"
REQUEST_ID = "hcsn-state-generator-r5-20261230-v1"
FIXED_HASHES = {
  "tools/hcsn/state_generator_20261230_r5/arithmetic.py": "18856699c5f4fc15ca1cc1c423a22f8fdc3b0fd276e4cddb467e025c36622d2f",
  "tools/hcsn/state_generator_20261230_r5/model.py": "8d4ad36875b1af0d83e6b732e1704c2347cb47ef4d19aa1fe3416fe1dff573b7",
  "tools/hcsn/state_generator_20261230_r5/qualify.py": "db99a300a12e67b3c6f7aff7cfed82111416175be62eba5d5393eca62710a797",
  "tools/hcsn/state_generator_20261230_r5/NUMERICS_ZH.md": "27d92a905fb901a688801fe727d889a2387dd60ee82bba3025871b765c4d3aaa",
  "tools/hcsn/state_generator_20261230_r5/EXECUTION_PROTOCOL_ZH.md": "6e99267ddc82715ca23345d6f0ba352a114b7a5b9a4dcd7993779acbc863fe08",
  "tools/hcsn/state_generator_20261230_r5/REFERENCE_INPUTS.json": "7afa43f15c90b5c9976d15e2957df78ea3f51b0f27d6c0f42e3c22fcf7f194ee",
  "tools/hcsn/state_generator_20261230_r5/SOURCE_MANIFEST.json": "a697ad5ac779d6d78ba52b38ef9e5ee782384d4a997da67bac0df4e1222b77ec",
  "tools/hcsn/state_generator_20261230_r5/STATIC_CHECK.json": "aab1b28db52d487b5c5b518db6c47adf2a6fcac1b7f6f160618f7654da674193",
  "tools/hcsn/state_generator_20261230_r5/README.md": "49305c74b4584417328409125ff1e12b516aee152ef7b6c706d017ae1f2bc23e",
  "tools/hcsn/state_generator_20261230_r5/STATUS.json": "c9f8fb98e7010471468c62d70d534eb6e75d09e200408150501f74ffaba5de7b"
}
COMPONENT_HASHES = {
  "child.py": "0c9180ef5f13c7171665eebbaae1e2e2e66c71983c51510f3877e0202b2a5918",
  "controller.py": "17f021fb12516ee9120f7074c385837cef7e4c14a43866bcb823e6db190f8234"
}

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
        '"""Frozen ctmc CPU payload; execute only after independent approval."""\n'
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
    receipt={"schema":"hepta.hcsn.ctmc.payload-preparation.v1",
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
        "artifact_names":["CTMC_CLOUD_RESULTS.zip","CTMC_CLOUD_RECEIPT.json"]}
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

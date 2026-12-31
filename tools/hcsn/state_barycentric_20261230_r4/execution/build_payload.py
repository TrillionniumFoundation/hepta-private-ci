"""Build a fixed cloud source with stdlib only; never starts scientific work."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import platform
import time

SOURCE_COMMIT = "c55e33d0433666cfbec1573bfe14aba8e971b7a1"
REQUEST_ID = "hcsn-state-barycentric-c55e33-20261230-v1"
FIXED_HASHES = {
  "tools/hcsn/state_projection_20261230_r3/primitive.py": "9ec03d25c32e1606d4e316be5472121e0ee67c4bdeb122c501c97d6215f86a69",
  "tools/hcsn/state_projection_20261230_r3/model.py": "529651ceaa69d238b3e4313814fc9db7f1996b896518551c6658eae1c8415c53",
  "tools/hcsn/state_projection_20261230_r3/arith.py": "a04e7d5e0b1133b3d28013d13e114dea59a6fc6fe0b6cc217590c81f174ddd47",
  "tools/hcsn/hia_gaussian_fixed_20261230_r2/coefficients.py": "7341ce96a37a467c6812dabec7d6970cec450bc67286878223e0b4e4b40f1bdf",
  "tools/hcsn/hia_gaussian_fixed_20261230_r2/COEFFICIENTS.json": "06b5bdcf59cdf32beabce1785dadaa282a6f0a3b1623ebd657de81e26e1298bc",
  "tools/hcsn/state_barycentric_20261230_r4/primitive.py": "17d496086bb96154ab6a368ef8afb3387b761709056a609caf872f5cc1be8a03",
  "tools/hcsn/state_barycentric_20261230_r4/model.py": "0cf892e5d71f678297177848d770e0490c1e82c41f6f9aab930f5a7cdacd01e7",
  "tools/hcsn/state_barycentric_20261230_r4/arith.py": "79fa8577e13365c874ce7e744bb307ec435fbaca20a1efd3ee03ffcbf00b2496",
  "tools/hcsn/state_barycentric_20261230_r4/qualify.py": "6abe16d769b171aeb152680c3265ffad4e9823ddc3a710d95bae09b78a8ec6f8",
  "tools/hcsn/state_barycentric_20261230_r4/THEOREM_ZH.md": "315410f28f223d3344fe1a8a97d11e86bda5285bc33d22b66567f60f31ed9d25",
  "tools/hcsn/state_barycentric_20261230_r4/PROTOCOL_ZH.md": "b5e7c23932ea0620326607e3b06ee13c975e3b7f671806dffe508deba46f5707",
  "tools/hcsn/state_barycentric_20261230_r4/README.md": "0656759c5bf101fac18c8146d80e6358ed3e2e69b577cce80d5927c2879f2d59",
  "tools/hcsn/state_barycentric_20261230_r4/IMPLEMENTATION_ZH.md": "00a3756f8ffe1971b2247ce0bb3a82344fa3a65abe18af6671bc4011b0cd1768",
  "tools/hcsn/state_barycentric_20261230_r4/STATIC_CHECK.json": "ec6f25ec28b3895aea5acd9dfad9064da1cdda345099842cf65caf48228aa4df",
  "tools/hcsn/state_barycentric_20261230_r4/SOURCE_MANIFEST.json": "7132eede58e17be340de94ddf6c60c55d47f1d9d73f2a4e0ba7e873b241d52d0"
}
COMPONENT_HASHES = {
  "child.py": "e5ca2c1ca5202c46ca1234f86697639abb807b0405cf79aec938e2ef63d3e8b9",
  "controller.py": "f78c8f7485589585a977df5da1d9db995e19f4847642bad9119eab4225710c67"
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
        '"""Frozen barycentric CPU payload; execute only after independent approval."""\n'
        'import json\n'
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
    receipt={"schema":"hepta.hcsn.barycentric.payload-preparation.v1",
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
        "artifact_names":["BARYCENTRIC_CLOUD_RESULTS.zip","BARYCENTRIC_CLOUD_RECEIPT.json"]}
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

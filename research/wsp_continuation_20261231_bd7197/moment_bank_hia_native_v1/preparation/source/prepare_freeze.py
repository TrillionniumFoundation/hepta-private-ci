"""Metadata-only closure freeze; no ELF load, head, reference or model call."""
import ast, hashlib, json, os, runpy, struct
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def desc(p):
    b=p.read_bytes();return dict(path=str(p.relative_to(ROOT)),bytes=len(b),sha256=sha(b))
def main():
    if (ROOT/"actual_once").exists() or (ROOT/"SOURCE_FREEZE.json").exists():raise FileExistsError("Freeze must precede science, once")
    for p in ROOT.rglob("*.py"):ast.parse(p.read_bytes(),filename=str(p))
    ns=runpy.run_path(str(ROOT/"source/generate_core.py"))
    generated=(json.dumps(ns["generate"](),sort_keys=True,separators=(",",":"))+"\n").encode()
    assert generated==(ROOT/"source/moment_bank_q29.core.json").read_bytes()
    build=json.loads((ROOT/"build_prepare_r5/BUILD_PREPARATION.json").read_bytes())
    assert build["status"]=="built_not_executed" and build["target_elf_load_attempts"]==0
    assert build["source_input"]["sha256"]==sha(generated)
    assert sha((ROOT/"build_prepare_r5/moment_bank_q29.so").read_bytes())=="54cd889b766c76ffc805cd70355ee73adc568010ab7128c0d835e04822e06f6e"
    bank=(ROOT/"inputs/MOMENT_HEADS_F32LE.bin").read_bytes()
    assert len(bank)==69408 and sha(bank)=="c65a91c5422ce5a301a1168fba1c6d5b5468cbf874a24b5dbf59a884302c01b8"
    assert bank==bytes.fromhex((ROOT/"inputs/MOMENT_HEADS_F32LE.hex").read_text().strip())
    old=json.loads((ROOT/"inputs/V8_RESULT.json").read_bytes())
    features=(ROOT/"inputs/FEATURES_I64_DIV4.bin").read_bytes()
    assert len(features)==192 and sha(features)=="c1bfc5fbf6af37884bc163b6562be3eca3fd51dc05f6912ca4ee2bb791c938cc"
    for li,summary in enumerate(old["law_summaries"]):
        row=struct.unpack_from("<6q",features,li*48)
        assert all(x*int(q["denominator"])==4*int(q["numerator"]) for x,q in zip(row,summary["input_features"]))
    original=json.loads((ROOT/"inputs/V8_MANIFEST.json").read_bytes())
    mapping={"RESULT.json":"V8_RESULT.json","WEIGHT_MEMORY_IDENTITY.json":"WEIGHT_MEMORY_IDENTITY.json",
             "ACTUAL_RETURN_RECEIPT.json":"V8_ACTUAL_RETURN_RECEIPT.json","MOMENT_HEADS_F32LE.hex":"MOMENT_HEADS_F32LE.hex"}
    verified=0
    for item in original["files"]:
        name=item["path"]
        if name in mapping or name.startswith("laws/"):
            p=ROOT/"inputs"/mapping.get(name,name);d=desc(p)
            assert d["bytes"]==item["bytes"] and d["sha256"]==item["sha256"]
            verified+=1
    assert verified==16
    files=[]
    for p in sorted(ROOT.rglob("*")):
        if p.is_symlink():raise ValueError("Symlink in freeze closure")
        if p.is_file():
            with p.open("rb") as f:os.fsync(f.fileno())
            files.append(desc(p))
    document=dict(schema="hepta.moment-bank-q29.source-input-freeze.v1",files=files,
        original_manifest_consumed_files_verified=verified,generated_core_exact_match=True,
        source_parse_pass=True,built_not_executed=True,scientific_execution_admitted=False,
        model_calls=0,reference_calls=0,head_calls=0,native_calls=0,training_steps=0,
        complete_original_35_file_delivery_materialized=False,
        original_scope="All current original consumers match original manifest; original full-delivery qualification comes from its immutable full independent review")
    raw=(json.dumps(document,indent=2,sort_keys=True)+"\n").encode()
    with (ROOT/"SOURCE_FREEZE.json").open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(str(ROOT),os.O_RDONLY|os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print(json.dumps(dict(status="source_input_frozen_not_executed",files=len(files),bytes=len(raw),sha256=sha(raw),native_calls=0,head_calls=0)))
if __name__=="__main__":main()

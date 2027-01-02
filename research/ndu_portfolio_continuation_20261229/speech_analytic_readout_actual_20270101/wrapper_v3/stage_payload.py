"""Restore exact source and original input bytes; never import scientific modules."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import zipfile


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--wrapper-freeze-sha256",required=True)
    p.add_argument("--original-input-zip",required=True)
    args = p.parse_args()
    here = Path(__file__).resolve().parent
    sys.path.insert(0,str(here))
    from run_local_once import verify_bundle,bare_read,strict,digest
    verify_bundle(here,args.wrapper_freeze_sha256)
    from runner_common import source_expected,regular,write_once,document
    plan = strict(bare_read(here/"LOCAL_PLAN.private.json"))
    pins = strict(bare_read(here/"INPUT_PINS.json"))["files"]
    source_origin = here/"frozen_payload"
    freeze = regular(source_origin/"SOURCE_FREEZE.json")
    _,expected = source_expected(freeze)
    archive = Path(args.original_input_zip)
    body = regular(archive,cap=3*1024**2)
    if digest(body)!=plan["input_library_archive_identity"]:
        raise ValueError("exact original Library input ZIP")
    destination = Path(plan["payload"])
    destination.mkdir(mode=0o700,parents=False,exist_ok=False)
    for name,pin in sorted(expected.items()):
        raw = regular(source_origin/name,pin)
        write_once(destination/name,raw)
        (destination/name).chmod(0o444)
    input_root = Path(plan["input_root"])
    input_root.mkdir(mode=0o700,parents=False,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        if len(z.infolist())!=17 or len(set(z.namelist()))!=17:
            raise ValueError("original ZIP member namespace")
        for name,pin in sorted(pins.items()):
            member = z.getinfo("inputs/"+name)
            if (member.file_size!=pin["bytes"] or member.is_dir()
                    or ((member.external_attr>>16)&0o170000)!=0o100000):
                raise ValueError("original regular ZIP member")
            raw = z.read(member)
            if digest(raw)!=pin:
                raise ValueError("original input member bytes/CRC")
            write_once(input_root/name,raw)
            (input_root/name).chmod(0o444)
    receipt = dict(schema="hepta.local-exact-readout-stage.v1",
        source_freeze_sha256=digest(freeze)["sha256"],source_files=36,source_bytes=227917,
        input_files=14,input_bytes=3248049,original_zip=digest(body),
        original_source_compressed_archive_bytes_not_claimed_restored=True,
        original_inputs_copied_read_only=True,scientific_runs=0,model_forward_calls=0)
    document(destination/"STAGE_RECEIPT.private.json",receipt)
    print(json.dumps(receipt,sort_keys=True))


if __name__=="__main__":
    main()

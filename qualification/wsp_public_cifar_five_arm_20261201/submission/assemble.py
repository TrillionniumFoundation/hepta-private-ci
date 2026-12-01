"""Data-only DRAFT/frozen inline preparation; never imports scientific modules.
An existing configured account is a required private argument, with no public
default. Public preparation output redacts that alias while retaining full pins.
"""
import argparse
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import os
import stat
import zipfile

REQUEST_ID="wsp-public-cifar-five-arm-20261201-4cbd-v1"
INPUT_PIN={"bytes":208112,"sha256":"55de610bfab6d1f7c9c7753b93a2daa295cfc6e339e63767ebb2836ba63bce17"}
ADAPTER_PINS={
 "kaggle_jobs.py":{"bytes":66760,"sha256":"5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef"},
 "kaggle_transport.py":{"bytes":23691,"sha256":"99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c"},
 "kaggle_create_only.py":{"bytes":20433,"sha256":"f13ec37599606245c8563b1e538f4575ea6299e1d5e081fd7092d59d339434e0"}}
def pin(b): return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def js(o): return (json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def write(p,b):
    with p.open("xb") as out: out.write(b);out.flush();os.fsync(out.fileno())
def read(p):
    st=p.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_size>2*1024*1024: raise ValueError("bounded source/input")
    return p.read_bytes()
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source-root",required=True)
    ap.add_argument("--endpoint-zip",required=True)
    ap.add_argument("--output",required=True)
    ap.add_argument("--configured-account",required=True)
    ap.add_argument("--allow-draft",action="store_true")
    args=ap.parse_args()
    root=Path(args.source_root)
    science_raw=read(root/"PROTOCOL.json")
    owner_raw=read(root/"execution/OWNER_PROTOCOL.json")
    transfer_raw=read(root/"preparation/TRANSFER_PROTOCOL.json")
    request_raw=read(root/"execution/REQUEST.json")
    science,owner,transfer,request=map(json.loads,(science_raw,owner_raw,transfer_raw,request_raw))
    frozen=(science["status"]=="FROZEN_FOR_ONE_PUBLIC_CIFAR_FIVE_ARM_REPLAY"
            and owner["status"]=="FROZEN_FOR_ONE_PUBLIC_CIFAR_ORDINARY_EXECUTION"
            and transfer["status"]=="FROZEN_FOR_ONE_PUBLIC_CIFAR_TRANSFER")
    if not frozen and not args.allow_draft: raise ValueError("DRAFT is non-dispatchable")
    if (request["request_id"]!=REQUEST_ID or owner["request_id"]!=REQUEST_ID
            or request["scientific_protocol"]!=pin(science_raw)
            or request["owner_protocol"]!=pin(owner_raw)
            or request["transfer_protocol"]!=pin(transfer_raw)
            or owner["scientific_protocol"]!=pin(science_raw)
            or owner["transfer_protocol"]!=pin(transfer_raw)):
        raise ValueError("exact protocol/request closure")
    files={}
    for name,expected in {**science["source_files"],**owner["source_files"]}.items():
        raw=read(root/name)
        if pin(raw)!=expected: raise ValueError("source pin: "+name)
        ast.parse(raw,filename=name)
        files[name]=raw
    for name,raw in (("PROTOCOL.json",science_raw),("OWNER_PROTOCOL.json",owner_raw),
                     ("TRANSFER_PROTOCOL.json",transfer_raw),("REQUEST.json",request_raw),
                     ("author/LICENSE",read(root/"author/LICENSE"))):
        if name in files: raise ValueError("source/member duplicate")
        files[name]=raw
    if len(files)!=18: raise ValueError("exact eighteen source/config members")
    source_pins={n:pin(b) for n,b in files.items()}
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for n,b in sorted({**files,"MEMBERS.json":js(source_pins)}.items()):
            i=zipfile.ZipInfo(n,(2026,12,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100600<<16
            z.writestr(i,b)
    source_zip=stream.getvalue()
    with zipfile.ZipFile(io.BytesIO(source_zip)) as z:
        if z.testzip() is not None or len(z.infolist())!=19: raise ValueError("source ZIP CRC/census")
        for n,b in files.items():
            if z.read(n)!=b: raise ValueError("source ZIP original bytes")
    input_zip=read(Path(args.endpoint_zip))
    if pin(input_zip)!=INPUT_PIN: raise ValueError("completed endpoint ZIP")
    input_pins={**science["endpoint_files"],"ENDPOINTS.json":science["endpoints_manifest"]}
    with zipfile.ZipFile(io.BytesIO(input_zip)) as z:
        if z.testzip() is not None or len(z.infolist())!=6 or set(z.namelist())!=set(input_pins):
            raise ValueError("six original endpoint records/manifest")
        for n,p in input_pins.items():
            if pin(z.read(n))!=p: raise ValueError("endpoint member identity")
    descriptor={"schema":"hepta.cifar5.inline-bindings.v1","request_id":REQUEST_ID,
                "source_bundle":pin(source_zip),"source_members":source_pins,
                "input_bundle":pin(input_zip),"input_members":input_pins}
    template=read(root/"submission/notebook_loader.py.in").decode()
    values={"__SOURCE_B64_LITERAL__":repr(base64.b64encode(source_zip).decode()),
            "__INPUT_B64_LITERAL__":repr(base64.b64encode(input_zip).decode()),
            "__DESCRIPTOR_LITERAL__":repr(descriptor)}
    payload=template
    for old,new in values.items():
        if payload.count(old)!=1: raise ValueError("one loader literal")
        payload=payload.replace(old,new)
    tree=ast.parse(payload,filename="payload.py")
    assigned={n.targets[0].id:ast.literal_eval(n.value) for n in tree.body
              if isinstance(n,ast.Assign) and len(n.targets)==1
              and isinstance(n.targets[0],ast.Name) and n.targets[0].id in ("SOURCE_B64","INPUT_B64","DESCRIPTOR")}
    if (base64.b64decode(assigned["SOURCE_B64"],validate=True)!=source_zip
            or base64.b64decode(assigned["INPUT_B64"],validate=True)!=input_zip
            or assigned["DESCRIPTOR"]!=descriptor or len(payload.encode())>2*1024*1024):
        raise ValueError("literal AST whole bindings")
    # Replacing the three complete assignment RHSs with the original placeholder
    # names gives the identical parsed template, without executing either.
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            key={"SOURCE_B64":"__SOURCE_B64_LITERAL__","INPUT_B64":"__INPUT_B64_LITERAL__","DESCRIPTOR":"__DESCRIPTOR_LITERAL__"}.get(n.targets[0].id)
            if key:n.value=ast.Name(id=key,ctx=ast.Load())
    if ast.dump(tree,include_attributes=False)!=ast.dump(ast.parse(template),include_attributes=False):
        raise ValueError("three literal substitutions only")
    account_files={}
    for name in ("account_run.py","kaggle_jobs.py","kaggle_transport.py","kaggle_create_only.py"):
        raw=read(root/"submission"/name)
        if name in ADAPTER_PINS and pin(raw)!=ADAPTER_PINS[name]: raise ValueError("original adapter byte identity")
        ast.parse(raw,filename=name)
        account_files[name]=raw
    private_protocol={"schema":"hepta-cifar-five-arm-kaggle-entry-v1",
       "status":"FROZEN_FOR_ONE_PUBLIC_CIFAR_KAGGLE_REQUEST" if frozen else "DRAFT",
       "request_id":REQUEST_ID,"configured_account":args.configured_account,
       "original_account_sha256":"0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70",
       "source_files":{n:pin(b) for n,b in account_files.items()},"payload":pin(payload.encode()),
       "remote":{"accelerator":"cpu","internet":True,"kernel_type":"script","timeout_seconds":1200,
         "dataset_sources":[],"kernel_sources":[],"model_sources":[],"competition_sources":[],"is_private":True},
       "http_timeout_seconds":45,"artifact_byte_limit":335544320,
       "artifact_manifest":"hepta_public_cifar5_evidence_v1/EXECUTION_MANIFEST.json",
       "server_enforcement_of_requested_timeout_verified":False,
       "scientific_protocol":pin(science_raw),"owner_protocol":pin(owner_raw),"transfer_protocol":pin(transfer_raw)}
    out=Path(args.output);out.mkdir(mode=0o700,exist_ok=False)
    for name,b in account_files.items():write(out/name,b)
    write(out/"PROTOCOL.private.json",js(private_protocol))
    # account_run reads PROTOCOL.json; the complete alias-bearing copy stays private.
    write(out/"PROTOCOL.json",js(private_protocol))
    write(out/"payload.py",payload.encode())
    write(out/"SOURCE_BUNDLE.zip",source_zip)
    write(out/"SAVED_ENDPOINTS.zip",input_zip)
    safe={**private_protocol,"configured_account":"existing configured account selected privately",
          "projection_of_private_protocol":pin(js(private_protocol)),
          "projection_is_not_original_protocol_bytes":True}
    write(out/"ENTRY_PROTOCOL.safe.json",js(safe))
    assembly={"schema":"hepta.cifar5.source-only-assembly.v1","status":"FROZEN_PREPARED" if frozen else "DRAFT_PREPARED",
       "descriptor":descriptor,"source_members":19,"endpoint_members":6,"payload":pin(payload.encode()),
       "loader_template":pin(template.encode()),"assembler":pin(Path(__file__).read_bytes()),
       "entry_protocol":pin(js(private_protocol)),"private_account_alias_published":False,
       "source_AST_only":True,"source_execution":0,"dataset_requests":0,"endpoint_array_decodes":0,"model_forwards":0}
    write(out/"ASSEMBLY.safe.json",js(assembly))
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    print(json.dumps({"status":assembly["status"],"payload":assembly["payload"],"source_bundle":descriptor["source_bundle"],"entry_protocol":assembly["entry_protocol"]},sort_keys=True))
if __name__=="__main__":main()

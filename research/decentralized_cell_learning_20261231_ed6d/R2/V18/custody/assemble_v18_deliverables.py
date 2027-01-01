from pathlib import Path, PurePosixPath
from zipfile import ZipFile, ZIP_DEFLATED
import json, hashlib, base64, gzip, os
D=Path("/workspace/scratch/ed6d7ac40131/deliverables")
source=json.loads((D/"V18_Final_Source_Bundle.json").read_text())
payloads={}
with ZipFile(D/"Hepta_V17_Complete_Deliverables_20270101.zip") as z:
    for n in z.namelist():
        if not n.endswith("/"): payloads[n]=z.read(n)
for f in source["files"]:
    p=PurePosixPath(f["path"]); assert not p.is_absolute() and ".." not in p.parts
    b=base64.b64decode(f["content"],validate=True) if f.get("encoding")=="base64" else f["content"].encode()
    assert len(b)==f["bytes"] and hashlib.sha256(b).hexdigest()==f["sha256"]
    assert hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()==f["sha"]
    if "decoded_original" in f:
        u=gzip.decompress(b); original=f["decoded_original"]
        assert len(u)==original["bytes"] and hashlib.sha256(u).hexdigest()==original["sha256"]
        assert hashlib.sha1(("blob "+str(len(u))+"\0").encode()+u).hexdigest()==original["sha"]
    if "decoded_bytes" in f:
        u=gzip.decompress(b)
        assert len(u)==f["decoded_bytes"] and hashlib.sha256(u).hexdigest()==f["decoded_sha256"]
    payloads[str(p)]=b
payloads["R2/V18/PUBLICATION_RECEIPT.json"]=(D/"Hepta_V18_Publication_Receipt_20270101.json").read_bytes()
extras=[
D/"Hepta_EM003_Complete_Originals_20270101.zip",
D/"PoUW_Anytime_Mixture_Control001_Complete_Originals_20270101.zip",
D/"Hepta_C35_Metadata_And_Selected_Sources_20270101.zip",
D/"recovered_packages/Hepta_C35_to_7026_Complete_Metadata_20270101.zip",
D/"recovered_packages/Hepta_Main7026_Rust_Content_Audit_20270101.zip",
D/"preserved_packages/PR8937_Fixed_C35_Draft_Publication_20270101.zip",
D/"recovered_packages/n2b59-gate001-complete-evidence.zip"]
ep=D/"V18_Extra_Packages.json"
extra_metadata = json.loads(ep.read_text()) if ep.exists() else {"paths": [], "expected": {}}
extras.extend(Path(p) for p in extra_metadata["paths"])
for p in extras:
    key="preserved_packages/"+p.name; b=p.read_bytes()
    if p.name in extra_metadata.get("expected", {}):
        expected = extra_metadata["expected"][p.name]
        assert len(b) == expected["bytes"] and hashlib.sha256(b).hexdigest() == expected["sha256"]
    if key in payloads: assert payloads[key]==b
    payloads[key]=b
payloads["README_ZH.md"]=("""# Hepta / Trillionnium 去中心化学习：R2 V18 完整交付

先读根目录 Hepta_Decentralized_Learning_Audit_20261231_ZH.md：它是本轮V18报告，文件名保留初始任务日期。
R2/CURRENT_STATUS.json记录实际截点及未闭合项，all_blockers_closed=false。
R2/V17保留前一证据版本，R2/V18包含新增理论、实际运行、最新源码审读和发布回读。
preserved_packages包含完整模型实验原件、仓库清单、源码候选与失败门日志；保留原压缩包字节，不计新增执行。
JSON container的files/content保存独立原文件，按各自bytes/SHA256/Git身份恢复。
本包不包含整个数GB仓库副本；完整对象枚举不等于全部blob语义审读。Git及Library位置见各回执。
未知请求没有重复派发，旧失败没有删除，新静态推导不计为运行通过。
PACKAGED_FILES.json记录所有载荷成员的字节和SHA256，自身明确排除。
""").encode()
idx={"schema":"hepta.r2.v18.combined-delivery-members.v1","self_excluded":"PACKAGED_FILES.json","scientific_or_project_execution":0,
"files":[{"path":n,"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for n,b in sorted(payloads.items())]}
payloads["PACKAGED_FILES.json"]=(json.dumps(idx,ensure_ascii=False,indent=2)+"\n").encode()
output_directory=Path(os.environ.get("HEPTA_V18_OUTPUT_DIR", str(D)))
output_directory.mkdir(parents=True, exist_ok=True)
out=output_directory/"Hepta_Decentralized_Learning_R2_V18_Deliverables_20270101.zip"
with ZipFile(out,"w",compression=ZIP_DEFLATED,compresslevel=6) as z:
    for n,b in sorted(payloads.items()): z.writestr(n,b)
with ZipFile(out) as z:
    assert len(z.namelist())==len(set(z.namelist()))==len(payloads)
    assert z.testzip() is None
    for n,b in payloads.items(): assert z.read(n)==b
result={"schema":"hepta.v18.combined-package-readback.v1","path":str(out),"bytes":out.stat().st_size,
"sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"members":len(payloads),"uncompressed_bytes":sum(map(len,payloads.values())),
"all_member_bytes_readback_equal":True,"all_crc_passed":True,"scientific_or_project_execution":0}
(D/"Hepta_V18_Deliverables_Readback_20270101.json").write_text(json.dumps(result,indent=2)+"\n")
print(json.dumps(result))

import collections,hashlib,json,pathlib,sys,zipfile
root=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-recovery-29c21622-20261225")
out=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-audit-29c21622-20261225")
out.mkdir(exist_ok=False)
archive=root/"Hepta_Optional_Query_First_Qualification_ba1e0b5b_Original.zip"
def digest(data):return hashlib.sha256(data).hexdigest()
def readj(path):return json.loads(path.read_bytes())
def write(name,obj):
    with (out/name).open("x") as f:json.dump(obj,f,ensure_ascii=False,sort_keys=True,indent=2);f.write("\n")
raw=archive.read_bytes()
archive_info={"bytes":len(raw),"sha256":digest(raw)}
assert archive_info=={"bytes":21326230,"sha256":"82b7d14f56a9a3473bc66c3a13d10df6b6539f05c67478b14b68849b5376d29d"}
outer=readj(root/"originals/FILE_MANIFEST.json")
inner=readj(root/"originals/science/FILE_MANIFEST.json")
summary={"archive":archive_info,"outer_manifest_keys":list(outer),"inner_manifest_keys":list(inner),"outer_count":len(outer.get("files",{})),"inner_count":len(inner.get("files",{}))}
mismatches=[];checked=[];inner_checked=[]
with zipfile.ZipFile(archive) as z:
    names=z.namelist();summary["archive_members"]=len(names)
    assert len(names)==len(set(names))
    summary["archive_first_names"]=names[:8]
    summary["crc_first_bad"]=z.testzip()
    for name,want in outer["files"].items():
        data=z.read(name)
        local=(root/"originals"/name)
        assert local.resolve().is_relative_to((root/"originals").resolve())
        row={"path":name,"bytes":len(data),"sha256":digest(data),"local_equal":local.read_bytes()==data}
        if row["bytes"]!=want["bytes"] or row["sha256"]!=want["sha256"] or not row["local_equal"]:mismatches.append({"row":row,"expected":want})
        checked.append(row)
    summary["archive_unlisted"]=sorted(set(names)-set(outer["files"]))
for name,want in inner["files"].items():
    data=(root/"originals/science"/name).read_bytes()
    row={"path":name,"bytes":len(data),"sha256":digest(data)}
    if row["bytes"]!=want["bytes"] or row["sha256"]!=want["sha256"]:mismatches.append({"inner":row,"expected":want})
    inner_checked.append(row)
pub=readj(root/"public_handoff/PUBLIC_HANDOFF_MANIFEST.json")
pub_checked=[]
for name,want in pub["files"].items():
    data=(root/"public_handoff"/name).read_bytes()
    row={"path":name,"bytes":len(data),"sha256":digest(data)}
    if row["bytes"]!=want["bytes"] or row["sha256"]!=want["sha256"]:mismatches.append({"public":row,"expected":want})
    pub_checked.append(row)
assert (root/"public_handoff/RESULT.json").read_bytes()==(root/"originals/science/data/RESULT.json").read_bytes()
summary.update({"mismatches":mismatches,"checked_outer_payload":len(checked),"checked_inner_payload":len(inner_checked),"checked_public_handoff":len(pub_checked),"suffix_counts":dict(collections.Counter(pathlib.Path(n).suffix for n in inner["files"])),"top_data_names":[n for n in inner["files"] if n.startswith("data/") and n.count("/")<=2],"source_names":[n for n in inner["files"] if n.endswith(".py")],"audit_kind":"read-only original ZIP/manifest/CRC/SHA/local-byte reconciliation; zero model/scientific-source imports"})
write("FULL_ARCHIVE_READBACK.json",{"summary":summary,"outer_payload":checked,"inner_payload":inner_checked,"public_handoff":pub_checked})
write("ARCHIVE_SUMMARY.json",summary)
print(json.dumps(summary,ensure_ascii=False,sort_keys=True))
assert not mismatches and summary["crc_first_bad"] is None

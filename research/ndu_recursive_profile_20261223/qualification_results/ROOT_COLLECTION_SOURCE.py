import hashlib,json,os,stat,sys,zipfile
from fractions import Fraction as Q
from pathlib import Path
os.umask(0o077)
spec=json.load(sys.stdin);root=Path(spec["root"]);observed={}
def ident(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def stamp(s):return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns"))
def read(p,cap=16777216):
    p=Path(p);s=p.lstat();assert p.resolve()==p and stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=cap
    with p.open("rb") as f:
        assert stamp(os.fstat(f.fileno()))==stamp(s);b=f.read(cap+1)
        assert stamp(os.fstat(f.fileno()))==stamp(s)
    assert len(b)==s.st_size and stamp(p.lstat())==stamp(s)
    observed[str(p)]={**ident(b),"stat":stamp(s)};return b
def document(p):return json.loads(read(p))
def pinread(p,pin):
    b=read(p);assert ident(b)==pin;return b
terminal_raw=pinread(root/"CONTROL_TERMINAL.json",spec["terminal"])
terminal=json.loads(terminal_raw)
assert spec["native_status"]["exit_code"]==0 and spec["native_status"]["output_complete"] is True
assert json.loads(spec["native_stdout"])==terminal and spec["native_stderr"]==""
assert terminal["passed"] is True and terminal["finalization_complete"] is True and terminal["process_absence_established"] is True
assert terminal["child_real_exit_code"]==0 and terminal["completed_cases"]==11 and not terminal["hold_runtime"]
assert terminal["source_manifest_sha256"]==spec["source_manifest"] and terminal["control_manifest_sha256"]==spec["control_manifest"]
archive=root/"QUALIFICATION_ORIGINALS.private.zip";archive_raw=pinread(archive,spec["archive"])
manifest_raw=pinread(root/"CONTROL_FILE_MANIFEST.json",spec["manifest"]);manifest=json.loads(manifest_raw)
members=dict(manifest["files"]);members["CONTROL_FILE_MANIFEST.json"]=ident(manifest_raw)
assert len(members)==48 and sum(x["bytes"] for x in members.values())==200234
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist())==len(set(z.namelist()))==48 and set(z.namelist())==set(members) and z.testzip() is None
    for n,pin in members.items():
        assert not n.startswith("/") and all(k not in ("",".","..") for k in n.split("/"))
        b=z.read(n);assert ident(b)==pin and pinread(root/n,pin)==b
paths=set();directories=set()
for parent,children,names in os.walk(root,followlinks=False):
    parent=Path(parent);assert stat.S_ISDIR(parent.lstat().st_mode)
    for n in children:assert stat.S_ISDIR((parent/n).lstat().st_mode)
    for n in names:paths.add((parent/n).relative_to(root).as_posix())
assert paths==set(members)|{"QUALIFICATION_ORIGINALS.private.zip","CONTROL_TERMINAL.json"}
for prefix in ("ORIGINAL_SOURCE","STAGED_SOURCE","CONTROLLER_SOURCE"):
    before=document(root/(prefix+"_IDENTITIES_BEFORE.json"));after=document(root/(prefix+"_IDENTITIES_AFTER.json"));assert before==after
for n,pin in spec["candidate_files"].items():
    pinread(Path(spec["candidate"])/n,pin)
    assert members["stage/research/"+n]==pin and members["CHILD_OUTPUT/source_"+n]==pin
for n,pin in spec["controller_files"].items():
    pinread(Path(spec["controller"])/n,pin);assert members["controller_source/"+n]==pin
child=root/"CHILD_OUTPUT";q=document(child/"QUALIFICATION.json")
assert q["passed"] is True and q["case_count"]==11 and q["failures"]==[]
assert document(child/"SOURCE_BEFORE.json")==document(child/"SOURCE_AFTER.json")==spec["candidate_files"]
cases=[document(child/("CASE_%02d.json"%i)) for i in range(11)]
assert [c["name"] for c in cases]==q["completed_cases"] and all(c["passed"] is True for c in cases)
def ratio(x):assert type(x) is list and len(x)==2;return Q(int(x[0]),int(x[1]))
a=cases[8]["observations"];p=list(map(ratio,a["p"]));mom=list(map(ratio,a["moments"]))
assert p==[Q(1,16),Q(1,8),Q(3,16)] and mom==[1-v/2+v*v/8 for v in p]
assert (mom[0]+mom[2])/2-mom[1]==ratio(a["defect"])==Q(1,2048)
assert ratio(a["reveal_moment"])==Q(5,8) and ratio(a["unresolved_moment"])==Q(9,16)
b=cases[9]["observations"];table=b["integer"];assert table["denominator"]==48
assert table["rows"]==[["a",[29,3,3,3,10]],["b",[3,3,3,3,36]]]
for _,counts in table["rows"]:assert sum(counts)==48 and min(counts)>=3
assert sum(Q(counts[0],96) for _,counts in table["rows"])==ratio(b["first_action_mass"])==Q(1,3)
reject=cases[10]["observations"];assert len(reject)==10
for r in reject:assert r["type"]=="ValueError" and r["trace"].rstrip().splitlines()[-1]=="ValueError: "+r["message"]
assert b["expected_rejection"]["trace"].rstrip().splitlines()[-1]=="ValueError: Exact common denominator exceeds declared uint32 ABI"
process=document(root/"CHILD_PROCESS_RECEIPT.json")
assert process["actual_exit_code"]==0 and process["leader_and_group_absent"] is True and not process["timed_out"]
content=document(root/"CONTROL_CONTENT.private.json")
assert content["verification_passed"] is True and content["failures"]==[] and content["child_launches"]==1
snapshot=dict(observed)
for path,v in snapshot.items():read(path);assert observed[path]==v
report=dict(schema="recursive-profile-root-original-review-v1",passed=True,archive=ident(archive_raw),members=48,raw_bytes=200234,all_CRC_SHA_current_raw_and_namespace_checked=True,all_candidate_stage_controller_sources_unchanged=True,native_exit0_directly_observed=True,groups=11,rejections=11,saved_moment_and_M48_arithmetic_recomputed=True,nonaffine_defect="1/2048",M48_first_action_mass="1/3",candidate_or_qualifier_or_CE_or_model_or_HIA_rerun=False,cases=[c["name"] for c in cases],rejection_messages=[dict(name=r["name"],message=r["message"]) for r in reject],original_terminal=terminal,source_files_read=len(observed))
out=Path(spec["output"]);assert out.resolve()==out and not out.exists();out.mkdir(mode=0o700)
files={"ROOT_COLLECTION.json":(json.dumps(report,sort_keys=True,indent=2)+"\n").encode(),"ROOT_COLLECTION_SOURCE.py":spec["source"].encode(),"ALL_MEMBER_IDENTITIES.json":(json.dumps(members,sort_keys=True,indent=2)+"\n").encode(),"NATIVE_STATUS.observed.json":(json.dumps(spec["native_status"],sort_keys=True,indent=2)+"\n").encode(),"NATIVE_STDOUT.original.txt":spec["native_stdout"].encode(),"NATIVE_STDERR.original.txt":spec["native_stderr"].encode()}
result={}
for n,b in files.items():
    with (out/n).open("xb") as f:assert f.write(b)==len(b);f.flush();os.fsync(f.fileno())
    assert (out/n).read_bytes()==b
    result[n]={**ident(b),"git_blob_sha1":hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()}
print(json.dumps(dict(passed=True,files=result,members=48,no_qualifier_rerun=True),sort_keys=True))

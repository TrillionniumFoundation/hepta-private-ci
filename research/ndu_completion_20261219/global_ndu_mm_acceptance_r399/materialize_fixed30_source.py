"""Create-only exact source preparation; parse AST, never import candidates."""
import ast, hashlib, json, os
from pathlib import Path
PACKET = Path("/workspace/scratch/282018167c22/ndu-r399-root-v10/FIXED30_OWNER_SOURCE.packet.json")
ROOT = Path("/home/agent/ndu-r399-fixed-hia-embedding-source-v2")
ACTUAL = Path("/home/agent/ndu-r399-fixed-hia-embedding-actual-v1")
raw = PACKET.read_bytes()
assert len(raw) == 319504 and hashlib.sha256(raw).hexdigest() == "20169f6cf46c269829c2b84dca52ef6da8fca6556d5128aa444352011c788ab6"
packet = json.loads(raw); members = {}
for item in packet["members"]:
    name = item["name"]; data = item["text"].encode()
    assert name not in members and len(data) == item["pin"]["bytes"] and hashlib.sha256(data).hexdigest() == item["pin"]["sha256"]
    members[name] = data
assert len(members) == 32
freeze = json.loads(members["RUN_FREEZE.json"])
assert freeze["source_root"] == str(ROOT) and freeze["execution_root"] == str(ACTUAL)
assert not os.path.lexists(ROOT) and not os.path.lexists(ACTUAL)
exe = Path(freeze["interpreter"]["path"]); st = exe.stat()
keys = ("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size","st_mtime_ns","st_ctime_ns")
assert {k[3:]:str(getattr(st,k)) for k in keys} == freeze["interpreter"]["metadata_decimal"]
assert len(exe.read_bytes()) == freeze["interpreter"]["pin"]["bytes"]
assert hashlib.sha256(exe.read_bytes()).hexdigest() == freeze["interpreter"]["pin"]["sha256"]
selected = {}
parsed = []
for item in freeze["files"]:
    name = item["name"]; data = members[name]
    assert item["pin"] == {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
    selected[name] = data
    if name.endswith(".py"):
        ast.parse(data, filename=name); parsed.append(name)
assert len(selected) == 11 and sum(map(len,selected.values())) == 134445
selected.update({k:members[k] for k in ("RUN_FREEZE.json","NORMAL_REQUEST.SOURCE_ONLY.json")})
ROOT.mkdir(mode=0o700)
(ROOT/"runtime").mkdir(mode=0o700)
rows = []
for name,data in selected.items():
    target = ROOT/name
    with target.open("xb") as output:
        os.fchmod(output.fileno(),0o600)
        output.write(data);output.flush();os.fsync(output.fileno())
    assert target.read_bytes() == data
    rows.append({"name":name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()})
for directory in (ROOT/"runtime",ROOT):
    fd = os.open(directory,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try: os.fsync(fd)
    finally: os.close(fd)
report = {"schema":"hepta.ndu.fixed30.source-preparation.v1","status":"COMPLETE","packet_bytes":len(raw),
          "packet_sha256":hashlib.sha256(raw).hexdigest(),"all_members_verified":32,
          "ast_only":parsed,"materialized":rows,"candidate_imports":0,"candidate_calls":0,
          "actual_root_exists":os.path.lexists(ACTUAL),"interpreter_matches_freeze":True}
with (PACKET.parent/"FIXED30_SOURCE_PREPARATION.actual.json").open("x") as output:
    json.dump(report,output,indent=2);output.write("\n");output.flush();os.fsync(output.fileno())
print(json.dumps(report))

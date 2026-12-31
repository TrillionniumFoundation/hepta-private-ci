"""Complete CPU600 originals collector; no mathematical or carrier-source imports."""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import time
import zipfile
import zlib

TASK = "ndu-q4-joint-policy-parameter-29c21622-v3"
MF = "27e7e98ca147004fddfbd748a436093b05eb564f3559d665c4725dc1c8b53e98"
PART, COUNT = 3 << 20, 24
RECORD = 256 << 10
ARTIFACTS = {"JOINT.part%02d" % i for i in range(COUNT)} | {
    "JOINT.manifest.json", "JOINT.STATE.json",
    "hepta-input-attestation.json", "hepta-process-resources.json"}


def require(ok, code):
    if ok is not True:
        raise ValueError(code)


def same(a, b):
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    if type(a) is list:
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) in (str, int, bool, type(None), float) and a == b


def decode(raw, floats=False):
    def pairs(items):
        out = {}
        for k, v in items:
            require(k not in out, "duplicate key"); out[k] = v
        return out
    def number(s):
        require(floats, "float outside integer metadata")
        value = float(s)
        require(math.isfinite(value), "nonfinite number")
        return value
    def reject(_):
        raise ValueError("nonfinite constant")
    return json.loads(raw, object_pairs_hook=pairs, parse_float=number, parse_constant=reject)


def fingerprint(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    require(path.is_absolute() and path == path.resolve(), "canonical input path")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        s = os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and 0 <= s.st_size <= cap, "regular input cap")
        chunks, left = [], cap + 1
        while left:
            b = os.read(fd, min(left, 65536))
            if not b:
                break
            chunks.append(b); left -= len(b)
        raw = b"".join(chunks)
        f = lambda z: [z.st_dev, z.st_ino, z.st_size, z.st_mtime_ns, z.st_ctime_ns, z.st_nlink]
        require(len(raw) == s.st_size and len(raw) <= cap and f(s) == f(os.fstat(fd)) == f(path.lstat()),
                "complete input EOF and token")
        return raw, f(s)
    finally:
        os.close(fd)


def unpack(raw, maximum):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        names = [x.filename for x in entries]
        require(len(entries) <= maximum and len(names) == len(set(names)) and not z.comment,
                "complete archive names")
        out = {}
        for item in entries:
            require(item.compress_type == zipfile.ZIP_STORED and not item.flag_bits & 1
                    and not item.is_dir() and stat.S_ISREG(item.external_attr >> 16)
                    and not item.filename.startswith("/") and "\\" not in item.filename
                    and all(x not in ("", ".", "..") for x in item.filename.split("/"))
                    and len(item.filename.encode()) <= 256 and item.file_size <= PART,
                    "bounded ordinary member")
            b = z.read(item)
            require(len(b) == item.file_size, "member EOF/CRC")
            out[item.filename] = b
        return out


def source_zip(raw, expected):
    bodies = unpack(raw, 64)
    mf = bodies["SOURCE_MANIFEST.json"]
    require(fingerprint(mf)["sha256"] == expected, "frozen manifest")
    manifest = decode(mf)
    require(type(manifest["files"]) is dict
            and set(bodies) == set(manifest["files"]) | {"SOURCE_MANIFEST.json"}, "source closure")
    for name, p in manifest["files"].items():
        require(same(fingerprint(bodies[name]), p), "source member full pin")
    return bodies


def current_source():
    root = Path(__file__).resolve().parent
    manifest, state = read(root / "SOURCE_MANIFEST.json", 65536)
    mf = decode(manifest)
    require(type(mf["files"]) is dict and len(mf["files"]) <= 63, "current source manifest")
    wanted = set(mf["files"]) | {"SOURCE_MANIFEST.json"}
    found = set()
    for p in root.rglob("*"):
        require(not p.is_symlink(), "no source symlink")
        if p.is_file():
            found.add(p.relative_to(root).as_posix())
        else:
            require(p.is_dir(), "source path type")
    require(found == wanted, "current complete source namespace")
    rows = {"SOURCE_MANIFEST.json": {"pin": fingerprint(manifest), "token": state}}
    for name, expected in mf["files"].items():
        b, t = read(root / name, 1 << 20)
        require(same(fingerprint(b), expected), "current complete source byte pin")
        rows[name] = {"pin": fingerprint(b), "token": t}
    return rows


def logical_originals(bodies, prefix, index):
    fields = {"schema", "files", "codec", "raw_chunk_bytes", "part_file_cap", "logical_cap",
              "total_cap", "encoded_total_cap", "reserved_logical_bytes", "reservation_refunds", "complete"}
    require(type(index) is dict and set(index) == fields
        and index["schema"] == "ndu.q4.joint-policy-parameter-logical-parts.v1"
        and index["codec"] == "zlib-level1-per-raw-chunk" and same(index["raw_chunk_bytes"], 2 << 20)
        and same(index["part_file_cap"], PART) and same(index["logical_cap"], 32 << 20)
        and same(index["total_cap"], 512 << 20) and same(index["encoded_total_cap"], 48 << 20)
        and same(index["reservation_refunds"], 0) and index["complete"] is True
        and type(index["files"]) is dict, "Complete logical compression contract")
    wanted = {"INPUT.original.json", "DURATION_INPUT.original.json", "PHYSICAL_INPUT.original.json",
        "STATE_BEFORE.json", "BASELINE_FIXED_OWN.json", "BASELINE_FIXED_DECOMPOSITION.json",
        "FRESH_CALLS.json", "CANDIDATE_RECORD.json", "STATE_PENDING.json", "SUMMARY.json",
        "MATH_INDEX.json", "NEGATIVE_INDEX.json"} | {
        "P%02d.%s.json" % (i,k) for i in range(13) for k in
        ("GRAPH", "CHARGES", "OPTIMAL", "SELECTED_OWN", "DECOMPOSITION", "MOMENT", "REVERSE")} | {
        "N%02d.json" % i for i in range(1,17)}
    require(set(index["files"]) == wanted, "All 119 full mathematical originals")
    kept, physical, pins, total, encoded_total = {}, set(), {}, 0, 0
    retain = {"INPUT.original.json", "DURATION_INPUT.original.json", "PHYSICAL_INPUT.original.json",
              "MATH_INDEX.json", "NEGATIVE_INDEX.json", "SUMMARY.json", "CANDIDATE_RECORD.json",
              "STATE_BEFORE.json", "STATE_PENDING.json"}
    for name, row in index["files"].items():
        require(type(row) is dict and set(row) == {"pin", "parts"} and type(row["parts"]) is list
            and type(row["pin"]) is dict and set(row["pin"]) == {"bytes", "sha256"}, "Full logical row")
        size = row["pin"]["bytes"]
        require(type(size) is int and 0 < size <= 32 << 20 and
                len(row["parts"]) == (size + (2 << 20) - 1) // (2 << 20), "Complete finite chunk count")
        digest = hashlib.sha256(); pieces = []
        for j, part in enumerate(row["parts"]):
            local = "math/" + name + ".part%02d" % j
            require(type(part) is dict and set(part) == {"file", "offset", "raw_pin", "pin"}
                    and part["file"] == local and same(part["offset"], j * (2 << 20))
                    and local not in physical, "Complete chunk order without aliases")
            physical.add(local); raw = bodies[prefix + local]
            require(len(raw) <= PART and same(fingerprint(raw), part["pin"]), "Encoded whole chunk")
            expected = min(2 << 20, size - j * (2 << 20))
            dec = zlib.decompressobj()
            body = dec.decompress(raw, expected + 1)
            require(len(body) == expected and dec.eof and not dec.unused_data and not dec.unconsumed_tail
                    and same(fingerprint(body), part["raw_pin"]), "Independent bounded decoding and exact raw pin")
            digest.update(body); encoded_total += len(raw)
            if name in retain: pieces.append(body)
        require(digest.hexdigest() == row["pin"]["sha256"], "Complete raw logical SHA")
        pins[name] = row["pin"]; total += size
        if name in retain: kept[name] = b"".join(pieces)
    require(total <= 512 << 20 and encoded_total <= 48 << 20
            and same(index["reserved_logical_bytes"], total), "Full nonrefundable raw and encoded totals")
    positive = decode(kept["MATH_INDEX.json"])
    require(set(positive) == {"schema", "files", "logical_positive_files", "fresh_points", "actual_inherited"}
            and positive["schema"] == "ndu.q4.joint-math-index.v1"
            and same(positive["logical_positive_files"], 102) and same(positive["fresh_points"], 13)
            and positive["actual_inherited"] is False and type(positive["files"]) is list,
            "Complete positive index scope")
    expected_positive = wanted - {"MATH_INDEX.json", "NEGATIVE_INDEX.json"} - {"N%02d.json" % i for i in range(1,17)}
    require(len(positive["files"]) == 101 and {x["file"] for x in positive["files"]} == expected_positive,
            "All positive original rows")
    for row in positive["files"]:
        require(set(row) == {"file", "pin"} and same(row["pin"], pins[row["file"]]), "Full positive byte join")
    return kept, physical, pins, total, encoded_total


def check(artifacts, router_path, stdout_path, stderr_path):
    own_before = current_source()
    require({p.name for p in artifacts.iterdir()} == ARTIFACTS, "All 28 collected artifacts")
    raw, saved = {}, {}
    for name in sorted(ARTIFACTS):
        body, tok = read(artifacts / name, PART if ".part" in name else RECORD)
        raw[name] = body; saved[name] = {"pin": fingerprint(body), "token": tok}
    m, state = decode(raw["JOINT.manifest.json"]), decode(raw["JOINT.STATE.json"])
    require(m["schema"] == "ndu.q4.joint-cloud-parts.v1" and m["complete"] is True
        and same(m["split_bytes"], PART) and same(m["split_count"], COUNT)
        and same(m["logical_cap"], PART * COUNT) and m["zip_codec"] == "STORED"
        and m["math_inner_codec"] == "zlib-level1-per-raw-chunk"
        and same(m["uncompressed_math_cap"], 512 << 20) and same(m["encoded_math_cap"], 48 << 20)
        and m["third_full_archive_file_created"] is False
        and type(m["parts"]) is list and len(m["parts"]) == COUNT, "Full fixed split contract")
    length = m["logical"]["bytes"]
    require(type(length) is int and 0 < length <= PART * COUNT, "Complete archive length")
    logical = bytearray()
    for i, row in enumerate(m["parts"]):
        name = "JOINT.part%02d" % i
        require(set(row) == {"ordinal", "name", "offset", "pin", "token"}
                and same(row["ordinal"], i) and row["name"] == name and same(row["offset"], i * PART)
                and same(fingerprint(raw[name]), row["pin"])
                and len(raw[name]) == min(PART, max(0, length - i * PART))
                and type(row["token"]) is list and len(row["token"]) == 6
                and all(type(x) is int and x >= 0 for x in row["token"]), "Every full and empty part")
        logical.extend(raw[name])
    require(same(fingerprint(logical), m["logical"]), "Whole original archive bytes")
    bodies = unpack(logical, 640)
    require(set(bodies) == set(m["members"]) and sum(map(len,bodies.values())) <= 66 << 20
            and same(m["raw_total_bytes"], sum(map(len,bodies.values()))), "Complete bounded member set")
    for name, body in bodies.items():
        row = m["members"][name]
        require(set(row) == {"pin", "token"} and same(fingerprint(body), row["pin"])
                and type(row["token"]) is list and len(row["token"]) == 6
                and all(type(x) is int and x >= 0 for x in row["token"]), "Every original member byte/token")
    require(state["schema"] == "ndu.q4.joint-cloud-state.v1" and state["task"] == TASK
            and state["passed"] is True and state["owner_passed"] is True
            and state["math_manifest_sha256"] == MF and state["errors"] == []
            and state["archive_errors"] == [] and state["cloud_release_claimed"] is False
            and state["root_actual_admission"] is None and state["all_originals_preserved"] is True
            and state["failed_prefix_only"] is False
            and same(state["archive"], {"manifest": fingerprint(raw["JOINT.manifest.json"]), "logical": m["logical"]}),
            "Complete successful owner/archive state")
    get = lambda n: decode(bodies[n])
    plan = get("raw/inputs/ROOT_PLAN.json")
    carrier_mf = own_before["SOURCE_MANIFEST.json"]["pin"]["sha256"]
    require(plan["carrier_manifest_sha256"] == carrier_mf == state["carrier_manifest_sha256"],
            "Collector and actual carrier identical frozen source")
    carrier = source_zip(bodies["raw/inputs/CARRIER_SOURCE.zip"], carrier_mf)
    require(set(carrier) == set(own_before) and all(same(fingerprint(b),own_before[n]["pin"])
            and bodies["carrier_source/"+n] == b for n,b in carrier.items()), "Full actual/current carrier bytes")
    mathematics = source_zip(carrier["provenance/MATH_SOURCE.zip"], MF)
    require(len(mathematics) == 39 and all(bodies["raw/math_source/"+n] == b
            for n,b in mathematics.items()), "Complete recovered mathematical source bytes")
    inputs = unpack(carrier["provenance/INPUTS.zip"], 3)
    require(set(inputs) == {"JOINT_INPUT.json", "FIXED_INPUTS.json", "PHYSICAL_INPUT.original.json"}
            and all(b == mathematics[n] == bodies["raw/parent_inputs/"+n] for n,b in inputs.items()),
            "All three frozen original inputs")
    flags = ("exact_sources_and_inputs_reviewed", "mechanical_reader_binding_authorized",
             "full_preservation_and_resources_reviewed", "explicit_runtime_profile_reviewed")
    require(same(plan, {"schema":"ndu.q4.joint-policy-parameter-local-root-plan.v1","task":TASK,
        "runtime_kind":"colab_private_cpu600","approved":True,"flags":{k:True for k in flags},
        "carrier_manifest_sha256":carrier_mf,"carrier_source_archive":fingerprint(bodies["raw/inputs/CARRIER_SOURCE.zip"]),
        "entry":fingerprint(carrier["COLAB_ENTRY.py"]),"math_manifest_sha256":MF,
        "math_source_archive":fingerprint(carrier["provenance/MATH_SOURCE.zip"]),
        "parent_inputs_archive":fingerprint(carrier["provenance/INPUTS.zip"]),
        "output_directory":"work/experiment","provider":"colab","account":"qiqian",
        "resource_profile":"private-ml-cpu600-as16g-art96m-v1","future_actual":None}), "Full prior root authorization")
    require(same(get("raw/meta/OWNER_SOURCE_BEFORE.json"),get("raw/meta/OWNER_SOURCE_AFTER.json"))
        and same(get("raw/meta/OWNER_INPUTS_BEFORE.json"),get("raw/meta/OWNER_INPUTS_AFTER.json"))
        and same(get("raw/meta/INSTALLED_SOURCE_BEFORE.json"),get("raw/meta/INSTALLED_SOURCE_AFTER.json")),
        "Complete source/input before-after records")
    original_source=get("raw/meta/OWNER_SOURCE_BEFORE.json")
    require(set(original_source)==set(carrier),"Original owner source closure")
    for n,b in carrier.items():
        require(same(original_source[n]["pin"],fingerprint(b)),"Original owner source pin")
    installed=get("raw/meta/INSTALLED_SOURCE_BEFORE.json")
    require(set(installed)=={"carrier","mathematics"},"Two installed source namespaces")
    for kind, src, prefix in (("carrier",carrier,"carrier_source/"),("mathematics",mathematics,"raw/math_source/")):
        require(set(installed[kind])==set(src),"Installed source completeness")
        for n,b in src.items():
            require(same(installed[kind][n],m["members"][prefix+n]),"Installed source actual archive token and pin")
    platform=get("raw/meta/PLATFORM_BEFORE.json")
    require(same(platform,get("raw/meta/PLATFORM_AFTER.json"))
        and same(platform["input_attestation"]["original"],get("raw/meta/PLATFORM_INPUT.before.original.json"))
        and same(platform["input_attestation"]["pin"],fingerprint(bodies["raw/meta/PLATFORM_INPUT.before.original.json"]))
        and same(platform["process_resources"]["original"],get("raw/meta/PLATFORM_RESOURCE.original.json"))
        and same(platform["process_resources"]["pin"],fingerprint(bodies["raw/meta/PLATFORM_RESOURCE.original.json"]))
        and same(platform["entry"]["pin"],plan["entry"]),"Actual platform originals and unchanged observations")
    original_resource=get("raw/meta/PLATFORM_RESOURCE.original.json")
    pg,rg=get("raw/meta/PRODUCER_MECHANICAL_GATE.json"),get("raw/meta/READER_MECHANICAL_GATE.json")
    out_path=str(Path(pg["path"]).parent.parent)
    work=str(Path(out_path).parent)
    require(Path(out_path).name=="experiment" and work.startswith("/content/"),"Official output path")
    original_inputs=get("raw/meta/OWNER_INPUTS_BEFORE.json")
    private=get("raw/meta/PLATFORM_INPUT.before.original.json")["input_root"]
    require(set(original_inputs)=={"archive","review"} and Path(private).parent==Path(work).parent,
        "Complete two-input source scope")
    for kind,name in (("archive","CARRIER_SOURCE.zip"),("review","ROOT_PLAN.json")):
        row=original_inputs[kind]
        require(set(row)=={"path","pin","token"} and row["path"]==private+"/"+name
            and same(row["pin"],fingerprint(bodies["raw/inputs/"+name]))
            and type(row["token"]) is list and len(row["token"])==6
            and all(type(x)is int and x>=0 for x in row["token"]),"Exact original private input")
    parent_input_rows={n:m["members"]["raw/parent_inputs/"+n] for n in inputs}
    role_meta={"REQUEST.json","BINDING.original.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
        "INPUTS_BEFORE.json","INPUTS_AFTER.json","INPUT_JOIN.json","SPEC.json","RESULT.json","PROCESS.json"}
    pids=[];results={};all_role_rows={}
    for role,gate in (("producer",pg),("reader",rg)):
        prefix="raw/"+role+"/"
        names={n[len(prefix):] for n in bodies if n.startswith(prefix)}
        rows={n:m["members"][prefix+n] for n in names}
        all_role_rows[role]=rows
        roleget=lambda n:decode(bodies[prefix+n])
        require(gate["role"]==role and gate["path"]==out_path+"/raw/"+role
            and same(gate["inventory"],rows),"Full role gate archive relation")
        index,receipt,result,process=(roleget(n) for n in ("INDEX.json","RECEIPT.json","RESULT.json","PROCESS.json"))
        require(set(index)=={"schema","files","reserved_before_index"}
            and index["schema"]=="ndu.q4.joint-policy-parameter-role-index.v1"
            and set(index["files"])|{"INDEX.json","RECEIPT.json"}==names,"Exact role index")
        for n,p in index["files"].items():require(same(p,rows[n]["pin"]),"Every role body")
        for key,n in (("index","INDEX.json"),("receipt","RECEIPT.json"),("process","PROCESS.json"),("result","RESULT.json")):
            require(same(gate[key],rows[n]["pin"]),"Gate role original pin")
        require(same(receipt,{"schema":"ndu.q4.joint-policy-parameter-role-receipt.v1","task":TASK,
            "role":role,"passed":True,"carrier_manifest_sha256":carrier_mf,"math_manifest_sha256":MF,
            "index":rows["INDEX.json"]["pin"],"process":rows["PROCESS.json"]["pin"],"result":rows["RESULT.json"]["pin"],
            "external_exit_and_full_logs_required":True}),"Complete role receipt")
        for when in ("BEFORE","AFTER"):
            require(same(roleget("SOURCE_"+when+".json"),installed)
                and same(roleget("INPUTS_"+when+".json"),parent_input_rows),"Complete role source/input linkage")
        binding_raw=bodies["raw/meta/"+role.upper()+"_BINDING.json"]
        require(bodies[prefix+"BINDING.original.json"]==binding_raw,"Original role binding bytes")
        binding=decode(binding_raw)
        expected_parent=None if role=="producer" else {k:pg[k] for k in
            ("path","index","receipt","process","result","lifecycle","stdout","stderr")}
        require(same(binding,{"schema":"ndu.q4.joint-policy-parameter-role-binding.v1","task":TASK,"role":role,
            "carrier_manifest_sha256":carrier_mf,"math_manifest_sha256":MF,
            "math_root":out_path+"/raw/math_source","inputs_root":out_path+"/raw/parent_inputs",
            "out":gate["path"],"root_plan":fingerprint(bodies["raw/inputs/ROOT_PLAN.json"]),
            "producer":expected_parent,"runtime_kind":"colab_private_cpu600"}),"Complete derived role binding")
        normal=get("raw/meta/"+role+".NORMAL.json");life=get("raw/meta/"+role+".LIFECYCLE.json")
        argv=[original_resource["python_executable"],"-E","-s","-S","-B","-u",
            out_path+"/carrier_source/JOINT_CHILD.py","--role",role,"--binding",
            out_path+"/raw/meta/"+role.upper()+"_BINDING.json","--binding-sha",fingerprint(binding_raw)["sha256"]]
        require(same(normal,{"role":role,"argv":argv,"cwd":out_path,"shell":False,"new_session":True,
            "timeout_seconds":240 if role=="producer" else 300,"term_to_kill_seconds":5,
            "runtime_kind":"colab_private_cpu600","math_manifest_sha256":MF})
            and same(life["normal"],normal),"Exact original child invocation")
        require(life["schema"]=="ndu.q4.joint-policy-parameter-child-lifecycle.v1"
            and life["complete"] is True and same(life["returncode"],0)
            and life["term_sent"] is False and life["kill_sent"] is False and life["error"] is None
            and life["h_scheduler_observation_claimed"] is False
            and type(life["pid"])is int and life["pid"]>0
            and type(life["started_ns"])is int and type(life["ended_ns"])is int
            and life["ended_ns"]>=life["started_ns"],"Actual child successful lifecycle")
        pids.append(life["pid"])
        require(same(gate["lifecycle"],fingerprint(bodies["raw/meta/"+role+".LIFECYCLE.json"]))
            and set(life["streams"])=={"stdout","stderr"},"Actual lifecycle original")
        for stream in ("stdout","stderr"):
            body=bodies["raw/logs/"+role+"."+stream]
            require(len(body)<=512<<10 and same(gate[stream],fingerprint(body))
                and same(life["streams"][stream],{"seen":len(body),"stored":len(body),"eof":True,"pin":fingerprint(body)}),
                "Whole stream EOF and byte pin")
        require(bodies["raw/logs/"+role+".stderr"]==b""
            and same(decode(bodies["raw/logs/"+role+".stdout"]),receipt),"Full successful role streams")
        request=roleget("REQUEST.json")
        require(type(request["started_ns"])is int and life["started_ns"]<=request["started_ns"]<=life["ended_ns"]
            and same(request,{"schema":"ndu.q4.joint-policy-parameter-role-request.v1","role":role,
                "argv":argv[6:],"cwd":out_path,"python_executable":argv[0],"binding":fingerprint(binding_raw),
                "source_manifest_sha256":carrier_mf,"math_manifest_sha256":MF,
                "pid":life["pid"],"started_ns":request["started_ns"]}),"Actual complete argv/request")
        require(process["schema"]=="ndu.q4.joint-policy-parameter-role-process.v1"
            and process["task"]==TASK and process["runtime_kind"]=="colab_private_cpu600"
            and process["role"]==role and process["status"]=="COMPLETE"
            and process["carrier_manifest_sha256"]==carrier_mf and process["math_manifest_sha256"]==MF
            and same(process["pid"],life["pid"]) and same(process["started_ns"],request["started_ns"])
            and process["first_work_alarm"] is None and process["preservation_errors"]==[]
            and process["root_actual_admission"] is None,"Complete original role process")
        require(type(process["elapsed_ns"])is int and 0<=process["elapsed_ns"]<(240 if role=="producer" else 300)*10**9
            and type(process["close_deadline_ns"])is int
            and process["started_ns"]+process["elapsed_ns"]<=process["close_deadline_ns"]
            <=process["started_ns"]+(240 if role=="producer" else 300)*10**9,"Original absolute role clock")
        observation=process["resource_observation"]
        limits={"cpu":[150,180] if role=="producer" else [210,240],
                "as":[768<<20]*2,"fsize":[4<<20]*2,"nofile":[64,64]}
        for k,v in limits.items():require(same(observation[k],v),"Actual child tighter resource limits")
        require(type(observation["nice"])is int and observation["nice"]>=15
            and type(observation["affinity"])is list and len(observation["affinity"])==1
            and type(observation["affinity"][0])is int and observation["affinity"][0]>=0,"One CPU and niceness")
        expected_names=role_meta|{"INDEX.json","RECEIPT.json"}
        if role=="producer":
            kept,parts,math_pins,raw_math_bytes,encoded_math_bytes=logical_originals(bodies,prefix,roleget("LOGICAL_INDEX.json"))
            expected_names|=parts|{"LOGICAL_INDEX.json"}
            summary=decode(kept["SUMMARY.json"])
            roots=5616+summary["direction_root_constructions"]
            require(type(roots)is int and 5616<=roots<=8320 and (roots-5616)%4==0,"All finite roots accounted")
            expected={"schema":"ndu.q4.joint-policy-parameter-producer-result.v1","passed":True,
                "math_manifest_sha256":MF,"logical_files":119,"logical_index":rows["LOGICAL_INDEX.json"]["pin"],
                "summary":math_pins["SUMMARY.json"],"fresh_graph_calls":13,"full_nodes":7332,"value_tables":27,
                "point_calls":5616,"root_constructions":roots,"complete_negatives":16,
                "parameter_state_committed":False,"selection_status":summary["selection_status"],"root_actual_admission":None}
            for logical_name,input_name in (("INPUT.original.json","JOINT_INPUT.json"),
                    ("DURATION_INPUT.original.json","FIXED_INPUTS.json"),("PHYSICAL_INPUT.original.json","PHYSICAL_INPUT.original.json")):
                require(kept[logical_name]==inputs[input_name],"Exact input content through full producer output")
            require(same(process["logical_reserved_bytes"],raw_math_bytes),"Actual complete logical reservation")
        else:
            expected_names|={"PRODUCER_ORIGINALS.json","INDEPENDENT_REVIEW.json","NEGATIVE_REVIEW.json","JOINT_STATE_COMMIT.json"}
            review=roleget("INDEPENDENT_REVIEW.json");negative=roleget("NEGATIVE_REVIEW.json")
            commit=roleget("JOINT_STATE_COMMIT.json")
            require(review["schema"]=="ndu.q4.joint-independent-review.v1"
                and same(review["complete_graphs"],13) and same(review["value_tables"],27)
                and same(review["frozen_policy_direction_pairs"],13) and same(review["logical_positive_files"],102)
                and same(review["value_kernel_relations"]["root_pairs"],5616)
                and same(review["direction_square_pairs"],summary["direction_root_constructions"])
                and same(review["total_square_pairs"],roots) and same(review["new_root_constructions"],0)
                and same(review["builder_or_producer_imports"],0) and review["actual"] is None,
                "Complete independent mathematical evidence, not a recomputation")
            for k in ("selection_status","selected_id","parameter_status"):
                require(same(review[k],summary[k]),"Independent selection relationship")
            require(negative["schema"]=="ndu.q4.joint-negative-review.v1"
                and same(negative["count"],16) and len(negative["cases"])==16
                and negative["all_full_non_noop_rejected"] is True
                and negative["exact_code_and_path_preregistered"] is True
                and same(negative["new_root_constructions"],0)
                and negative["producer_negative_module_imported"] is False,"All complete independent negatives")
            negindex=decode(kept["NEGATIVE_INDEX.json"])
            require(len(negindex["cases"])==16,"Complete producer negative registry")
            for i,item in enumerate(negative["cases"]):
                require(item["id"]=="N%02d"%(i+1) and item["rejected"] is True
                    and item["full_original_mutation"] is True and item["non_noop"] is True
                    and same(item["expected"],item["observed"])
                    and same({k:v for k,v in item.items() if k not in ("rejected","observed")},negindex["cases"][i])
                    and same(item["pin"],math_pins[item["file"]])
                    and same(item["base_pin"],math_pins[item["base"]]),"Every preregistered full non-no-op negative")
            require(commit["schema"]=="ndu.q4.joint-verified-state.v1"
                and commit["actual"] is None and commit["project_weights_modified"] is False
                and commit["valid_only_after_all_negative_relations_and_reader_lifecycle"] is True
                and same(commit["before"],decode(kept["STATE_BEFORE.json"]))
                and same(commit["after"],decode(kept["STATE_PENDING.json"])["candidate"])
                and same(commit["selected_id"],review["selected_id"])
                and same(commit["parameter_status"],review["parameter_status"])
                and same(commit["joint_improvement_kind"],review["selection_status"])
                and commit["status"]==("HOLD_REFERENCE_STATE" if review["selection_status"]=="HOLD" else "COMMITTED_REFERENCE_STATE")
                and same(commit["state_committed"],review["selection_status"]!="HOLD"),"Full conditional verified state")
            expected={"schema":"ndu.q4.joint-policy-parameter-reader-result.v1","passed":True,
                "math_manifest_sha256":MF,"complete_math_files":119,"complete_graphs":13,"full_nodes":7332,
                "value_tables":27,"total_square_pairs":roots,"complete_negatives_rejected":16,
                "new_root_constructions":0,"producer_mathematics_imported":False,
                "independent_review":rows["INDEPENDENT_REVIEW.json"]["pin"],
                "negative_review":rows["NEGATIVE_REVIEW.json"]["pin"],
                "joint_state_commit":rows["JOINT_STATE_COMMIT.json"]["pin"],
                "joint_state_status":commit["status"],"selection_status":review["selection_status"],
                "parameter_status":review["parameter_status"],"root_actual_admission":None}
        require(same(result,expected) and names==expected_names,"Exact complete role result and namespace")
        results[role]=result
    require(len(set(pids))==2,"Two distinct original processes")
    producer_read=get("raw/reader/PRODUCER_ORIGINALS.json")
    require(producer_read["path"]==pg["path"] and same(producer_read["before"],all_role_rows["producer"])
        and same(producer_read["after"],all_role_rows["producer"]),"Reader consumed all producer originals")
    require(bodies["raw/producer/SPEC.json"]==bodies["raw/reader/SPEC.json"]
        and bodies["raw/producer/INPUT_JOIN.json"]==bodies["raw/reader/INPUT_JOIN.json"],"Same complete role input/specification")
    owner_request=get("raw/meta/OWNER_REQUEST.json");owner_process=get("raw/meta/OWNER_PROCESS.json")
    require(owner_request["schema"]=="ndu.q4.joint-policy-parameter-owner-request.v1"
        and owner_request["task"]==TASK and owner_request["runtime_kind"]=="colab_private_cpu600"
        and owner_request["cwd"]==work and owner_request["source_manifest_sha256"]==carrier_mf
        and owner_request["python_executable"]==original_resource["python_executable"]
        and same(owner_request["root_plan"],fingerprint(bodies["raw/inputs/ROOT_PLAN.json"]))
        and owner_request["self_reported_identity_requires_external_exec_join"] is True
        and owner_request["h_or_cloud_actual_claimed"] is False,"Actual owner source/plan/request")
    identity=owner_request["local_identity"]
    require(set(identity)=={"hostname","pid","start_ticks","boot_id","pid_namespace"}
        and type(identity["pid"])is int and identity["pid"]>0
        and type(identity["start_ticks"])is int and identity["start_ticks"]>0
        and all(type(identity[k])is str and identity[k] for k in ("hostname","boot_id","pid_namespace"))
        and type(owner_request["argv"])is list and owner_request["argv"]
        and owner_request["argv"][0]==platform["entry"]["path"],"Preserved self-reported process identity")
    require(owner_process["schema"]=="ndu.q4.joint-policy-parameter-owner-process.v1"
        and owner_process["task"]==TASK and owner_process["runtime_kind"]=="colab_private_cpu600"
        and owner_process["passed"] is True and owner_process["source_manifest_sha256"]==carrier_mf
        and owner_process["math_manifest_sha256"]==MF and owner_process["errors"]==[]
        and owner_process["alarm"] is None and same(owner_process["roles"],{"producer":pg,"reader":rg})
        and same(owner_process["work_seconds"],550) and same(owner_process["close_seconds"],20)
        and same(owner_process["absolute_seconds"],570) and same(owner_process["cpu"],[90,240])
        and same(owner_process["as"],[768<<20]*2) and owner_process["root_actual_admission"] is None
        and owner_process["h_or_cloud_qualification"] is None
        and owner_process["mechanical_rule_preapproved_not_future_human_observation"] is True,
        "Complete owner work/close/source/result contract")
    require(type(owner_process["started_ns"])is int and same(owner_process["started_ns"],owner_request["started_ns"])
        and type(owner_process["elapsed_ns"])is int and 0<=owner_process["elapsed_ns"]<570*10**9
        and type(owner_process["close_deadline_ns"])is int
        and owner_process["started_ns"]+owner_process["elapsed_ns"]<=owner_process["close_deadline_ns"]
        <=owner_process["started_ns"]+570*10**9,"One nonextended owner absolute clock")
    final=get("FINAL_OUTPUT_MANIFEST.json");owner_receipt=get("RECEIPT.json")
    wanted=set(bodies)-{"FINAL_OUTPUT_MANIFEST.json","RECEIPT.json"}
    require(final["schema"]=="ndu.q4.joint-policy-parameter-local-whole.v1" and final["task"]==TASK
        and final["runtime_kind"]=="colab_private_cpu600" and final["passed"] is True
        and final["complete_prefix_preserved"] is True and final["root_actual_admission"] is None
        and set(final["files"])==wanted
        and same(final["total_bytes"],sum(len(bodies[n])for n in wanted)),"Complete owner original inventory")
    for n in wanted:require(same(final["files"][n],m["members"][n]),"Every whole original token/pin")
    require(same(owner_receipt,{"schema":"ndu.q4.joint-policy-parameter-local-receipt.v1","task":TASK,
        "runtime_kind":"colab_private_cpu600","passed":True,"source_manifest_sha256":carrier_mf,
        "math_manifest_sha256":MF,"manifest":fingerprint(bodies["FINAL_OUTPUT_MANIFEST.json"]),
        "owner_process":fingerprint(bodies["raw/meta/OWNER_PROCESS.json"]),
        "external_exec_and_full_logs_required":True,"root_actual_admission":None}),"Complete owner receipt")
    process_profile={"name":"private-cpu-process-600-as16g-v1","wall_seconds":600,
        "cpu_soft_seconds":550,"cpu_hard_seconds":560,"address_space_bytes":16<<30,
        "file_bytes":4<<20,"nofile":64,"core_bytes":0,"nice":15,"affinity_count":1,
        "scope":"scientific-child-process","cgroup_enforced":False,"aggregate_memory_or_CPU_quota_claimed":False}
    require(original_resource["schema"]=="hepta-colab-private-process-resource-cpu600-v1"
        and same(original_resource["profile"],process_profile) and original_resource["cgroup_enforced"] is False
        and original_resource["code_sha256"]==plan["entry"]["sha256"],"Official process profile and actual entry")
    caps={"CPU":(550,560),"AS":(16<<30,16<<30),"FSIZE":(4<<20,4<<20),"NOFILE":(64,64),"CORE":(0,0)}
    require(set(original_resource["actual_rlimits"])==set(caps),"All actual official rlimits")
    for k,cap in caps.items():
        v=original_resource["actual_rlimits"][k]
        require(type(v)is list and len(v)==2 and all(type(x)is int and 0<=x<=y for x,y in zip(v,cap)),
            "Typed observed platform limits")
    require(type(original_resource["nice"])is int and original_resource["nice"]>=15
        and type(original_resource["affinity"])is list and len(original_resource["affinity"])==1
        and type(original_resource["affinity"][0])is int and original_resource["affinity"][0]>=0,
        "One platform CPU")
    router_raw, router_token = read(router_path, 4 << 20)
    router = decode(router_raw, floats=True)
    require(router["schema"] == "hepta-compute-job-v1" and router["request_id"] == TASK
            and router["provider"] == "colab" and router["account"] == "qiqian"
            and router["account_identity_sha256"] == "ad812df8ce0e1564a43d5ce91cb722553bf080b4934e844cecbb7d5a0adfef01"
            and router["state"] == "COLLECTED" and router["outcome"]["compute_succeeded"] is True
            and router["outcome"]["provider_terminal_state"] == "succeeded",
            "actual collected successful router record")
    require(router["provision_key"] == "hc-" + hashlib.sha256(TASK.encode()).hexdigest()[:40],
            "original provision key")
    allocation, release = router["receipts"]["allocate"], router["receipts"]["release"]
    require(allocation["key"] == router["provision_key"] and allocation["owned_runtime"] is True
            and same(allocation["runtime_submit_attempts"], 1)
            and allocation["phase"] in ("runtime_ready", "kernel_ready", "bound")
            and release["key"] == router["provision_key"] and release["phase"] == "released"
            and all(router["effects"][x]["status"] == "confirmed" for x in
                    ("allocate", "bind", "submit_local", "run", "release")), "one owned allocation and original release")
    observation = router["receipts"]["observation"]
    require(observation["state"] == "succeeded" and observation["cloud_execution_stopped"] is True,
            "stopped actual cloud child")
    intent, execution = router["intent"], router["private_input_execution"]
    require(intent["requested_provider"] == "colab" and intent["requested_account"] == "qiqian"
            and intent["accelerator"] == "cpu" and same(intent["timeout"], 600)
            and intent["colab_resource_profile"] == "private-ml-cpu600-as16g-art96m-v1"
            and set(intent["artifacts"]) == ARTIFACTS and len(intent["artifacts"]) == 28
            and intent["source_sha256"] == fingerprint(carrier["COLAB_ENTRY.py"])["sha256"],
            "exact actual private CPU600 plan")
    require(type(router["outputs"]["files"]) is list
            and len(router["outputs"]["files"]) == 28 and router["outputs"]["missing_expected_artifacts"] == [],
            "all expected fetched artifacts")
    mapped = {}
    for row in router["outputs"]["files"]:
        require(row["name"] not in mapped and row["name"] in ARTIFACTS
                and type(row["bytes"]) is int
                and same({"bytes": row["bytes"], "sha256": row["sha256"]}, fingerprint(raw[row["name"]])),
                "router whole artifact pin")
        mapped[row["name"]] = row
    att = decode(raw["hepta-input-attestation.json"])
    res = decode(raw["hepta-process-resources.json"])
    require(same(res, original_resource), "original resource attestation unchanged")
    att_before = decode(bodies["raw/meta/PLATFORM_INPUT.before.original.json"])
    require(same(att, {**att_before, "all_file_bytes_unchanged_after_child": True})
            and att["all_file_bytes_verified_before_child"] is True
            and att["router_binding"]["task_id"] == TASK
            and att["router_binding"]["intent_sha256"] == router["digest"]
            and att["router_binding"]["account_identity_sha256"] == router["account_identity_sha256"]
            and att["manifest_sha256"] == intent["private_input_manifest_sha256"]
            and all(att[k] == execution[k] == res["identity"][k] for k in
                    ("job_id", "payload_sha256", "endpoint", "kernel_id", "session_id")),
            "exact private input/owner attestations")
    require(router["input_verification"]["state"] == "all_private_bytes_verified_before_and_after_child"
            and router["input_verification"]["sha256"] == fingerprint(raw["hepta-input-attestation.json"])["sha256"]
            and router["input_verification"]["resource_receipt_sha256"] ==
                fingerprint(raw["hepta-process-resources.json"])["sha256"], "official final input verification")
    expected_files=sorted([{"name":"CARRIER_SOURCE.zip",**fingerprint(bodies["raw/inputs/CARRIER_SOURCE.zip"])},
                           {"name":"ROOT_PLAN.json",**fingerprint(bodies["raw/inputs/ROOT_PLAN.json"])}],key=lambda x:x["name"])
    require(att["schema"]=="hepta-colab-private-input-attestation-cpu600-v1"
        and same(sorted(att["files"],key=lambda x:x["name"]),expected_files)
        and same(att["total_bytes"],sum(x["bytes"]for x in expected_files))
        and att["input_root"]==private,"Complete official private input file identities")
    external = {}
    external_raw = {}
    for stream, path in (("stdout", stdout_path), ("stderr", stderr_path)):
        b, t = read(path, 8 << 20)
        row = router["outputs"]["logs"][stream]
        require(row["complete"] is True and type(row["bytes"]) is int
                and same({"bytes": row["bytes"], "sha256": row["sha256"]}, fingerprint(b)),
                "full external cloud stream")
        external[stream] = {"pin": fingerprint(b), "token": t}
        external_raw[stream] = b
    require(external_raw["stderr"]==b"" and same(decode(external_raw["stdout"]),
        {"schema":"ndu.q4.joint-cloud-exit.v1","task":TASK,"passed":True,"root_actual_admission":None}),
        "Actual full cloud stdout success and empty stderr")
    for name, old in saved.items():
        body,tok=read(artifacts/name,PART if ".part" in name else RECORD)
        require(same(old,{"pin":fingerprint(body),"token":tok}),"All downloaded artifacts stable")
    require(read(router_path,4<<20)==(router_raw,router_token),"Router original stable")
    for stream,path in (("stdout",stdout_path),("stderr",stderr_path)):
        body,tok=read(path,8<<20)
        require(same(external[stream],{"pin":fingerprint(body),"token":tok}),"Full external streams stable")
    own_after=current_source()
    require(same(own_before,own_after),"Full collector source unchanged")
    return {"schema":"ndu.q4.joint-collected-readback.v1","passed":True,"task":TASK,
        "logical_archive":m["logical"],"member_count":len(bodies),"artifact_count":28,
        "source_manifest_sha256":MF,"carrier_manifest_sha256":carrier_mf,"router":fingerprint(router_raw),
        "external_streams":external,"all_members":{n:fingerprint(b)for n,b in bodies.items()},
        "logical_originals":math_pins,"logical_original_bytes":raw_math_bytes,"encoded_original_bytes":encoded_math_bytes,
        "complete_math_files":119,"complete_graphs":13,"value_tables":27,"complete_negative_rejections":16,
        "fresh_saved_math_evidence":fingerprint(bodies["raw/reader/RESULT.json"]),
        "selection_status":review["selection_status"],"selected_id":review["selected_id"],
        "verified_state":fingerprint(bodies["raw/reader/JOINT_STATE_COMMIT.json"]),
        "byte_and_lineage_only":True,"new_math_calls":0,"new_root_calls":0,
        "collector_source_before":own_before,"collector_source_after":own_after,
        "root_h_process_admission":None,"root_actual_admission":None}


def main():
    started = time.monotonic_ns()
    deadline = [started + 150 * 10**9]
    def hard(_s, _f):
        os._exit(124)
    def close():
        mask = {signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ}
        old = signal.pthread_sigmask(signal.SIG_BLOCK, mask)
        try:
            deadline[0] = min(deadline[0], started + 150 * 10**9, time.monotonic_ns() + 30 * 10**9)
            for s in mask:
                signal.signal(s, hard)
            left = deadline[0] - time.monotonic_ns()
            if left <= 0:
                hard(None, None)
            signal.setitimer(signal.ITIMER_REAL, left / 10**9)
        finally:
            signal.pthread_sigmask(signal.SIG_SETMASK, old)
    def alarm(s, f):
        close()
        raise TimeoutError("Saved structural readback work deadline")
    for s in (signal.SIGALRM, signal.SIGXCPU, signal.SIGXFSZ):
        signal.signal(s, alarm)
    left = started + 120 * 10**9 - time.monotonic_ns()
    if left <= 0:
        alarm(None, None)
    signal.setitimer(signal.ITIMER_REAL, left / 10**9)
    resource.setrlimit(resource.RLIMIT_CPU, (90, 120))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    cpus=os.sched_getaffinity(0)
    require(bool(cpus),"Available CPU")
    os.sched_setaffinity(0,{min(cpus)})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.setpriority(os.PRIO_PROCESS,0,15)
    p = argparse.ArgumentParser()
    for n in ("artifacts", "router", "stdout", "stderr", "out"):
        p.add_argument("--" + n, required=True)
    args = p.parse_args()
    out = Path(args.out)
    require(out.is_absolute() and out == out.resolve(), "canonical create-only output")
    for raw_path in (args.artifacts,args.router,args.stdout,args.stderr,str(Path(__file__).resolve().parent)):
        path=Path(raw_path)
        require(path.is_absolute() and path==path.resolve() and out!=path
                and out not in path.parents and path not in out.parents,"Output/input/source bidirectional isolation")
    out.mkdir(mode=0o700)
    report, exitcode = None, 1
    try:
        report = check(Path(args.artifacts), Path(args.router), Path(args.stdout), Path(args.stderr))
        exitcode = 0
    except Exception as exc:
        close()
        report = {"schema": "ndu.q4.joint-collected-readback.v1", "passed": False,
                  "error_type": type(exc).__name__, "message": str(exc)[:4000],
                  "root_actual_admission": None}
    finally:
        close()
        raw = (json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        require(len(raw) <= 512 << 10, "bounded report")
        fd = os.open(out / "RESULT.json", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            view = memoryview(raw)
            while view:
                n = os.write(fd, view); require(n > 0, "whole report"); view = view[n:]
            os.fsync(fd)
        finally:
            os.close(fd)
        for path in (out, out.parent):
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        print(json.dumps({"passed": exitcode == 0, "result": fingerprint(raw)}, sort_keys=True), flush=True)
    return exitcode


if __name__ == "__main__":
    raise SystemExit(main())



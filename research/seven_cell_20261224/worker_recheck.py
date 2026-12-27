"""Independent offline validation. Reads only retained engineering records, no agent imports."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from xml.etree import ElementTree

Q = 1 << 24
LIB = {"quarter":"aeeeaf8824a93a13626c59d3bc26d91c7485c9111919a6049e0f19c052830571",
       "memory":"22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8",
       "trace":"160c7044eadcf84925ee2488e5bfd1042c8e76558ddfb5d340e07f60ce1a9668"}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def matches(data, pin):
    return len(data)==pin["bytes"] and sha256(data).hexdigest()==pin["sha256"]


def word(raw, offset):
    return int.from_bytes(raw[offset:offset+8], "little", signed=True)


def inventory(root):
    return {p.relative_to(root).as_posix(): (p.stat().st_size,digest(p))
            for p in root.rglob("*") if p.is_file() and not p.is_symlink()}


def frame(path, kind):
    q, p = path/"REQUEST.json", path/"PORT_RETURN.json"
    req, port = load(q), load(p)
    end = load(path/"HOST_VERIFIED_RETURN.json")
    term = load(path/"HOST_TERMINAL.json")
    original = port["original_record"]
    require(req["kind"] == port["kind"] == kind and not req["automatic_retry"]
            and term["leader_code"] == 0 and term["leader_reaped"] is True
            and end["request_sha256"] == port["request_sha256"] == digest(q)
            and end["port_return_sha256"] == digest(p), "host transport")
    require(original["library"]["sha256"] == original["library_after"]["sha256"] == LIB[kind]
            and original["return_confirmed"] is True and original["native_calls"] == 1
            and port["identity_verified"] is True and port["native_calls"] == [1,1]
            and port["captured_monotonic_ns"] < req["deadline_ns"] == port["original_deadline_ns"],
            "returned frame")
    size = {"quarter":128,"trace":832,"memory":88}[kind]
    require(size == original["return_u32" if kind=="trace" else "status_u32"] == port["status"], "capacity")
    lens = (68,88,68) if kind=="memory" else (size,size,0)
    payload = {}
    for name,n,guard in zip(("input","output","workspace"),lens,(211,165,199),strict=True):
        for side in ("before","after"):
            raw = bytes(port[f"{name}_{side}"])
            require(len(raw)==n+32 and raw[:16]==raw[-16:]==bytes([guard])*16
                    and matches(raw,port["buffer_pins"][f"{name}.{side}.bin"]), "pinned guard")
            payload[name,side] = raw[16:-16]
        if name!="output":
            require(payload[name,"before"]==payload[name,"after"], "modified input")
    require(payload["input","before"]==bytes(req["input"])
            and payload["output","before"]==bytes([165])*size, "original caller data")
    duration = original["native_elapsed_ns" if kind=="memory" else "wall_ns_around_f0"]
    return (payload["input","before"],payload["workspace","before"],payload["output","after"],
            duration,term["host_transport_wall_ns"])


def linked(start, advance, settle):
    return (advance[0][256:]==start[2][192:768] and settle[0][256:]==advance[2][192:768]
            and settle[0][96:128]==advance[2][96:128]==advance[0][96:128]
            ==start[2][96:128]==start[0][96:128])


def verify(ordinary, execution, suite_sha, run_sha):
    require(digest(ordinary)==suite_sha, "wrong ordinary attempt")
    suite = load(ordinary)
    require(suite["original_exit"]==0 and suite["source_all_equal"]
            and suite["counts"]["passed"]==197 and suite["counts"]["native_member_ignored_once"]
            and suite["counts"]["skipped_not_represented_in_xml"]==1, "ordinary result")
    xml = suite["attribution"]["retained_report"]
    raw = Path(xml["path"]).read_bytes()
    require(matches(raw,xml), "retained JUnit")
    tests = ElementTree.fromstring(raw).findall(".//testcase")
    require(len(tests)==197 and all(t.find(k) is None for t in tests
            for k in ("skipped","error","failure")), "JUnit results")
    original = execution/"EXECUTION_RESULT.json"
    require(digest(original)==run_sha,
            "unknown execution")
    ex = load(original)
    elf = suite["binary_seal"]["retained"]
    require(matches(Path(elf["path"]).read_bytes(),elf)
            and elf["sha256"]==ex["binary_before"]["sha256"]==ex["binary_after"]["sha256"]
            and ex["source_before"]["manifest_sha256"]==suite["source_manifest"]["sha256"]
            ==ex["source_after"]["manifest_sha256"], "same test binary and sources")
    require(ex["status"]=="PASS" and not ex["automatic_retry"]
            and ex["reported_counts"]==dict(transport_begun=21,complete_raw_returns=21,
                                            transport_unknown_upper=0), "raw returns")
    first = load(execution/"ARTIFACT_CHECK_V1.json")
    second = load(execution/"ARTIFACT_CHECK_V2.json")
    require(first["status"]=="FAIL" and second["status"]=="PASS_ARTIFACT_ONLY"
            and second["execution_sha256"]==digest(original) and second["native_calls"]==0, "history")
    root = execution/"episode"
    entries = inventory(root)
    require(entries == {r["path"]:(r["bytes"],r["sha256"]) for r in second["episode_artifacts"]}
            and len(entries)==len(second["episode_artifacts"])==618, "episode files")
    order = (["quarter","trace","trace"]+["memory"]*5)*2+["memory"]*3+["trace"]*2
    frames = [frame(root/"native-calls"/f"c{i:02}-{kind}",kind)
              for i,kind in enumerate(order,1)]
    require([word(f[0],192) for f,k in zip(frames,order,strict=True) if k=="trace"]==
            [1,2,1,2,3,3], "trace opcodes")
    require([word(f[1],8) for f,k in zip(frames,order,strict=True) if k=="memory"]==
            [1,4,1,3,3,4,1]+[3]*6, "memory opcodes")
    require(frames[2][0][96:128]!=frames[10][0][96:128], "contexts mixed")
    result = load(root/"EPISODE_RESULT.json")["result"]
    require(result["status"]=="PASS" and result["candidate_adoptions"]==0
            and result["independent_task_benefit_evaluation"] is False
            and result["cold_reopens"]==2 and result["duplicates"]==6
            and result["cold_and_duplicate_new_native_calls"]==0, "scope")
    checked, origins, parents, uses = [],set(),set(),set()
    for index, (letter, readname, theta, target) in enumerate(
            (("a","read-first-a",Q//2,0), ("b","read-latest-b",-Q//2,Q//16))):
        written = root/f"write-{letter}"
        head = load(written/"origin/HEAD.raw")
        claim = load(written/"WRITE.json")
        read = load(root/readname/"READ.json")
        credit = load(root/f"credit-{letter}/CREDIT.json")
        new = root/f"credit-{letter}/CANDIDATE_HEAD.raw"
        require(head["bias_q24"]==word(frames[index*8][0],16)==theta
                and word(frames[index*8][2],24)==read["value_q24"]==theta//4
                and claim["origin"]==read["origin"]
                and read["parameter_identity"]==credit["parent"]==result[f"{letter}_parent"]
                and read["outcome_source"]==credit["outcome_source"]
                and read["use_id"]==credit["use_id"], "source or read")
        settle = frames[19+index]
        start, advance = frames[1+index*8:3+index*8]
        require(linked(start,advance,settle), "wrong saved trace")
        other = 1-index
        # The numeric states coincide in these two parents. Mixing different
        # saved contexts must fail even when every numeric state word agrees.
        wrong = frames[2+other*8]
        require(wrong[2][192:768]==advance[2][192:768], "equal-state control")
        corrupted = bytearray(settle[0])
        corrupted[257] ^= 1
        for a, b, c in ((start,start,settle), (start,wrong,settle),
                        (start,advance,frames[19+other]), (start,advance,(bytes(corrupted),*settle[1:]))):
            require(not linked(a,b,c), "negative control accepted")
        derivative = (theta//4-target)//2
        candidate = theta-derivative//2
        require(credit["target_q24"]==target and credit["credit_q24"]==derivative
                and word(settle[2],768)==derivative and credit["trace"]["credits_q24"]==[derivative]+[0]*7
                and credit["consumed"]==credit["accepted"]==[credit["consumption_key"]]
                and not credit["expired"] and credit["abandoned"]==0
                and credit["candidate_is_not_adopted"] and digest(new)==credit["candidate_sha256"]
                and load(new)==dict(head,bias_q24=candidate), "credit or next bias")
        origins.add(read["origin"])
        parents.add(credit["parent"])
        uses.add(credit["consumption_key"])
        checked.append({"parent_bias":theta,"read":theta//4,"target":target,
                        "credit":derivative,"candidate_bias":candidate})
    require(len(origins)==len(parents)==len(uses)==2 and entries==inventory(root), "identity or mutation")
    return {"scope":"read-only check of retained test records, no new model/native calls",
            "same_test_executable":True, "passed_junit":len(tests),"default_skipped":1,
            "native_wall_ns":sum(f[3] for f in frames),
            "transport_wall_ns":sum(f[4] for f in frames), "checker_history":[first["status"],second["status"]],
            "artifact_count":len(entries),"artifact_bytes":sum(n for n,_ in entries.values()),
            "trace_negative_controls":8, "checked_frames":dict(Counter(order)),"credit":checked,
            "cold":"two same-process reopens","duplicates":6,"adoptions":0,
            "independent_task_evaluation":False}


if __name__=="__main__":
    print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4]),indent=2,sort_keys=True))

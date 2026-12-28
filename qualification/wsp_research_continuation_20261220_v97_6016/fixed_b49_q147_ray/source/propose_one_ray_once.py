"""One fixed exact-rational Q147 ray proposal; no model, BLAS, LP, or PMF."""
import os
import resource
import signal
import sys
import time

CPU, WALL = time.process_time(), time.monotonic()
os.umask(0o077)
resource.setrlimit(resource.RLIMIT_CPU, (40, 41))
resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 * 1024**2, 4 * 1024**2))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
if os.getpriority(os.PRIO_PROCESS, 0) < 15:
    os.setpriority(os.PRIO_PROCESS, 0, 15)


def expired(*_):
    raise TimeoutError("fixed proposal process budget")


signal.signal(signal.SIGALRM, expired)
signal.signal(signal.SIGXCPU, expired)
signal.alarm(55)
import ast
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import stat
import struct
import traceback
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "actual_exact_proposal_v1"
READS, OUTPUTS = {}, {}
COUNTS = dict(input_bytes=0, output_bytes=0, exact_affine_rows=0, affine_constraints=0,
              stored_row_checks=0, primary_candidates=0, Actor_calls=0, cached_producer_calls=0,
              BLAS_calls=0, PMF_calls=0, solver_calls=0, gradient_steps=0,
              native_calls=0, new_worlds=0, production_writes=0)
CORE = None
OWN_OUTPUT = False


def need(ok, text):
    if not ok:
        raise ValueError(text)


def budget():
    need(time.process_time() < 38 and time.monotonic()-WALL < 52,
         "proposal complete before reserved finalization margin")


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def token(s):
    return tuple(getattr(s,k) for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_nlink"))


def read_bound(path, identity):
    path = Path(path)
    before = path.lstat()
    need(path.is_absolute() and stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "absolute unique regular source/input")
    need(before.st_size == identity["bytes"] <= 8*1024**2, "bounded fixed input")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        need(token(os.fstat(f.fileno())) == token(before), "opened original identity")
        raw = f.read(before.st_size+1)
        need(token(os.fstat(f.fileno())) == token(before), "original identity stable while read")
    need(token(path.lstat()) == token(before) and pin(raw) == {k:identity[k] for k in ("bytes", "sha256")},
         "complete source/input bytes")
    COUNTS["input_bytes"] += len(raw)
    need(COUNTS["input_bytes"] <= 24*1024**2, "total fixed input read budget")
    old = READS.get(str(path))
    item = dict(pin(raw), token=list(token(before)))
    need(old is None or old == item, "same original between reads")
    READS[str(path)] = item
    return raw


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def save(name, value):
    need(Path(name).name == name and len(OUTPUTS) < 24, "bounded flat output namespace")
    raw = value if type(value) is bytes else encoded(value)
    need(len(raw) <= 4*1024**2 and COUNTS["output_bytes"]+len(raw) <= 8*1024**2, "bounded output bytes")
    fd = os.open(OUT/name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,"wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need((OUT/name).read_bytes() == raw, "output complete byte readback")
    COUNTS["output_bytes"] += len(raw)
    item = dict(pin(raw), file=name)
    OUTPUTS[name] = item
    return item


def finite_json(raw):
    def reject(value):
        raise ValueError("nonfinite JSON: "+value)
    return json.loads(raw, parse_constant=reject)


def npy_row(raw, rows, index):
    need(raw[:6] == b"\x93NUMPY" and raw[6:8] in (b"\x01\x00", b"\x02\x00"), "fixed ordinary NPY header")
    width = 2 if raw[6] == 1 else 4
    length = int.from_bytes(raw[8:8+width], "little")
    need(length <= 4096, "bounded NPY header")
    start = 8+width+length
    header = ast.literal_eval(raw[8+width:start].decode("latin1"))
    need(set(header) == {"descr", "fortran_order", "shape"} and header["descr"] == "<f8"
         and header["fortran_order"] is False and header["shape"] == (rows,49), "original H49 shape and order")
    need(len(raw) == start+rows*49*8 and 0 <= index < rows, "complete fixed NPY extent/index")
    row = raw[start+index*392:start+(index+1)*392]
    values = CORE.words64(row,49)
    need(values[-1] == 1 and all(abs(v) <= 1 for v in values), "original bounded H49 row")
    return values


def first_legal(values, mask):
    need(len(values) == len(mask) == 6 and all(type(x) is bool for x in mask) and any(mask), "legal saved score axis")
    action = next(i for i in range(6) if mask[i])
    for i in range(action+1,6):
        if mask[i] and values[i] > values[action]:
            action = i
    return action


def head_bytes(model):
    need(model["schema"] == "joint-policy-v1" and model["head_dimensions"] == [85,48,4], "original complete model schema")
    n = model["network"]
    need(set(n) == {"w1","b1","w2","b2"} and len(n["w2"]) == 4
         and all(len(row) == 48 for row in n["w2"]) and len(n["b2"]) == 4, "original head shape")
    raw = b"".join(struct.pack("<d",x) for row in n["w2"] for x in row)+b"".join(struct.pack("<d",x) for x in n["b2"])
    CORE.words64(raw,196)
    return raw


def attach_body(parent, raw):
    values = [struct.unpack_from("<d",raw,8*i)[0] for i in range(196)]
    model = copy.deepcopy(parent)
    model["network"]["w2"] = [values[48*r:48*(r+1)] for r in range(4)]
    model["network"]["b2"] = values[192:]
    need(head_bytes(model) == raw, "complete serialized head words")
    inverse = copy.deepcopy(model)
    inverse["network"]["w2"] = parent["network"]["w2"]
    inverse["network"]["b2"] = parent["network"]["b2"]
    need(encoded(inverse) == encoded(parent), "all non-head fields protected and canonical inverse exact")
    return model


def main():
    global CORE, OWN_OUTPUT
    need(len(sys.argv) == 3, "protocol path and external SHA")
    protocol_path = Path(sys.argv[1])
    need(protocol_path == ROOT/"PROTOCOL.json", "fixed protocol path")
    raw = protocol_path.read_bytes()
    need(len(raw) <= 128*1024 and hashlib.sha256(raw).hexdigest() == sys.argv[2], "external protocol identity")
    cfg = finite_json(raw)
    need(cfg["schema"] == "fixed-B49-Q147-exact-ray-proposal-v1" and str(ROOT) == cfg["source_root"], "new isolated proposal namespace")
    sources = {name:read_bound(ROOT/name, ident) for name,ident in cfg["sources"].items()}
    need(sources[Path(__file__).name] == Path(__file__).read_bytes(), "executed frozen source")
    read_bound(Path(sys.executable).resolve(),cfg["python"])
    OUT.mkdir(mode=0o700)
    OWN_OUTPUT = True
    save("PROTOCOL.original.json",raw)
    sys.path.insert(0,str(ROOT))
    import ray_exact
    need(Path(ray_exact.__file__).resolve() == ROOT/"ray_exact.py", "only pinned arithmetic helper")
    CORE = ray_exact
    payload = {name:read_bound(v["path"],v) for name,v in cfg["inputs"].items()}
    parent_body, fixed_b, endpoint = payload["parent_body"],payload["b_body"],payload["q147"]
    parent_q = CORE.body_to_q147(parent_body)
    need(pin(parent_q) == cfg["parent_q147"], "original E6 Q147 center")
    need(all(parent_body[i*8:(i+1)*8] == fixed_b[i*8:(i+1)*8] for i in CORE.Q_INDICES), "B endpoint preserves every Q word")
    qbody = CORE.replace_q147(parent_body,endpoint)
    qb = CORE.replace_q147(fixed_b,endpoint)
    factorial_cfg = finite_json(payload["factorial_protocol"])
    need(pin(qbody) == {k:factorial_cfg["endpoints"]["q"][k] for k in ("bytes","sha256")}
         and pin(qb) == {k:factorial_cfg["endpoints"]["qb"][k] for k in ("bytes","sha256")}, "same prior Q and QB endpoint bodies")
    norms = {"Q":CORE.squared_distance(parent_q,endpoint),"B":CORE.squared_distance(parent_body,fixed_b)}
    radii = tuple(F(v) for v in cfg["original_squared_radii"])
    need(norms["Q"] == F(factorial_cfg["endpoints"]["q"]["norm2"])
         and norms["B"] == F(factorial_cfg["endpoints"]["b"]["norm2"])
         and all(norms["Q"]+norms["B"] <= r for r in radii), "original joint endpoint norm/radii")
    parent_expanded = gzip.decompress(payload["full_parent"])
    need(len(parent_expanded) <= 1024**2, "bounded complete parent expansion")
    parent_model = finite_json(parent_expanded)
    need(head_bytes(parent_model) == parent_body and pin(encoded(parent_model)) == cfg["parent_canonical"], "complete E6 checkpoint and head binding")
    data = finite_json(payload["dataset"])
    need(data["worlds"] == 177 and data["states"] == 76984 and data["confirmation_data_used"] is False, "retained development scope")
    masks = payload["masks"]
    need(len(masks) == 76984*6 and all(v in (0,1) for v in masks), "whole original legal mask bytes")
    teacher = finite_json(payload["teacher_axis"])
    need(len(teacher) == 1236 and len(payload["teacher_hidden"]) == 1236*48*8
         and len(payload["teacher_b_scores"]) == len(payload["teacher_qb_scores"]) == 1236*6*8, "whole fixed teacher axis")
    records = []
    for i,axis in enumerate(teacher):
        budget()
        h = CORE.words64(payload["teacher_hidden"][i*384:(i+1)*384],48)+(F(1),)
        b_scores = payload["teacher_b_scores"][i*48:(i+1)*48]
        qb_scores = payload["teacher_qb_scores"][i*48:(i+1)*48]
        need(b_scores[32:] == qb_scores[32:], "original fixed B terminal score bytes")
        desired, legal = axis["teacher"],axis["mask"]
        need(first_legal(CORE.words64(b_scores,6),legal) == desired, "original B teacher preservation")
        records.append(("teacher",str(i),h,b_scores,qb_scores,desired,legal))
    cases = {c["name"]:c for c in data["cases"]}
    for point in cfg["first_divergence_points"]:
        name, local, global_index, desired = (point[k] for k in ("name","local_index","global_index","desired"))
        case = cases[name]
        need(case["start"]+local == global_index and 0 <= local < case["states"], "fixed original state indices")
        features = payload["features_"+name]
        need(pin(features) == {k:case["features"][k] for k in ("bytes","sha256")}, "dataset binds complete original feature file")
        h = npy_row(features,case["states"],local)
        cause = finite_json(payload["causal_"+name])
        need(cause["name"] == name and cause["states"] == case["states"], "fixed causal world")
        hits = [row for law in cause["laws"].values() for row in law["negative_contributors"]
                if row["state_index"] == local and row["global_state_index"] == global_index]
        need(bool(hits), "original saved negative first divergence")
        def score_raw(row,role):
            return b"".join(struct.pack("<d",x) for x in row["scores"][role])
        for row in hits:
            need(all(row["actions"][r] == desired for r in ("parent","q","b"))
                 and row["actions"]["qb"] != desired, "same fixed common decision target")
            need(all(score_raw(row,r) == score_raw(hits[0],r) for r in ("parent","q","b","qb")), "law-independent retained returned score words")
        legal = [bool(v) for v in masks[global_index*6:(global_index+1)*6]]
        need(all(first_legal(CORE.words64(score_raw(hits[0],r),6),legal) == hits[0]["actions"][r]
                 for r in ("parent","q","b","qb")), "original legal masks and actual endpoint actions")
        records.append(("first_five",name+":"+str(local),h,score_raw(hits[0],"b"),score_raw(hits[0],"qb"),desired,legal))
        need(score_raw(hits[0],"b")[32:] == score_raw(hits[0],"qb")[32:], "fixed B terminal words on first divergence")
    need(len(records) == 1241, "fixed 1236+5 state rows")
    intervals = {name:CORE.Interval() for name in ("teacher","first_five","joint")}
    all_rows, state_rows = [], []
    max_chord_intercept_error, max_chord_slope_error = F(0),F(0)
    for family,source_id,h,b_scores,qb_scores,desired,legal in records:
        budget()
        lines = CORE.affine_scores(CORE.affine_q(parent_q,endpoint,h),b_scores)
        COUNTS["exact_affine_rows"] += 1
        old_b,old_qb = CORE.words64(b_scores,6),CORE.words64(qb_scores,6)
        for action in (1,2,3):
            max_chord_intercept_error = max(max_chord_intercept_error,abs(lines[action][0]-old_b[action]))
            max_chord_slope_error = max(max_chord_slope_error,abs(lines[action][1]-(old_qb[action]-old_b[action])))
        rows = CORE.constraints(lines,desired,legal,family+":"+source_id)
        for row in rows:
            intervals[family].add(row)
            intervals["joint"].add(row)
            all_rows.append(CORE.row_record(row))
        COUNTS["affine_constraints"] += len(rows)
        state_rows.append((lines,h,b_scores,desired,legal,family,source_id))
    need(COUNTS["affine_constraints"] <= 6205, "fixed finite half-line budget")
    raw_certificate = encoded(all_rows)
    need(len(raw_certificate) <= 16*1024**2, "bounded logical affine certificate")
    save("AFFINE_CONSTRAINTS.private.json.gz",gzip.compress(raw_certificate,mtime=0))
    record = dict(analysis_complete=True,classification="NO_POSITIVE_EXACT_SURROGATE_INTERVAL",
        eligible_for_separately_reviewed_original_producer_check=False,
        intervals={k:v.record() for k,v in intervals.items()},
        original_center_norm2={k:str(v) for k,v in norms.items()},
        original_squared_radii=[str(r) for r in radii],
        max_endpoint_chord_intercept_error=str(max_chord_intercept_error),
        max_endpoint_chord_slope_error=str(max_chord_slope_error),
        endpoint_score_chord_used_for_candidate_selection=False,
        fixed_terminal_source="original B returned F64 score words; not exact-real sigmoid",
        certificate_logical=pin(raw_certificate),
        new_Actor_quality_verified=False,full_177_protection_verified=False,
        first_five_constraints_do_not_prove_unchanged_trajectories=True)
    if not intervals["joint"].empty() and intervals["joint"].upper > 0:
        lam = intervals["joint"].midpoint()
        need(all(F(row["alpha"])+F(row["beta"])*lam > 0 if row["strict"] else
                 F(row["alpha"])+F(row["beta"])*lam >= 0 for row in all_rows), "single exact midpoint satisfies every row")
        q64,ideal,rounding = CORE.primary_and_storage_diagnostics(parent_q,endpoint,lam)
        COUNTS["primary_candidates"] += 1
        body = CORE.replace_q147(fixed_b,q64)
        stored_norm2 = CORE.squared_distance(parent_body,body)
        ideal_norm2 = norms["B"]+lam*lam*norms["Q"]
        saved_rows, failures = [], []
        stored_q = CORE.words64(q64,147)
        for lines,h,b_scores,desired,legal,family,source_id in state_rows:
            budget()
            exact_q = [sum((stored_q[49*r+j]*h[j] for j in range(49)),F(0)) for r in range(3)]
            bs = CORE.words64(b_scores,6)
            values = [F(0),*exact_q,bs[4],bs[5]]
            action = first_legal(values,legal)
            if action != desired:
                failures.append(dict(family=family,source=source_id,desired=desired,stored_surrogate_action=action))
            bound = CORE.stored_score_error_bound(q64,ideal,h)
            need(all(abs(exact_q[r]-(lines[r+1][0]+lam*lines[r+1][1])) <= bound[r] for r in range(3)), "exact primary storage-error certificate")
            saved_rows.append(dict(family=family,source=source_id,desired=desired,
                stored_surrogate_action=action,storage_error_upper=[str(v) for v in bound]))
            COUNTS["stored_row_checks"] += 1
        model = attach_body(parent_model,body)
        candidate_expanded = encoded(model)
        candidate_raw = gzip.compress(candidate_expanded,mtime=0)
        need(head_bytes(finite_json(gzip.decompress(candidate_raw))) == body, "actual complete stored candidate readback words")
        save("CANDIDATE_Q147.f64le",q64)
        save("CANDIDATE_BODY196.f64le",body)
        save("CANDIDATE.private.json.gz",candidate_raw)
        save("ROUNDING_AND_ROW_CERTIFICATE.private.json.gz",gzip.compress(encoded(dict(rounding=rounding,rows=saved_rows)),mtime=0))
        radius_ok = all(stored_norm2 <= r for r in radii)
        ok = radius_ok and not failures
        record.update(classification="ONE_F64_PROPOSAL_REQUIRES_ACTUAL_PRODUCER" if ok else "ONE_PRIMARY_STORAGE_GATE_REJECTED",
            eligible_for_separately_reviewed_original_producer_check=ok,lambda_exact=str(lam),
            selection_rule="exact rational midpoint of the single frozen teacher+five intersection",
            ideal_joint_norm2=str(ideal_norm2),stored_joint_norm2=str(stored_norm2),
            original_radius_storage_pass=radius_ok,stored_surrogate_failures=failures,
            complete_model=pin(candidate_raw),complete_model_canonical=pin(candidate_expanded),
            head_body=pin(body),q147=pin(q64),rounding=rounding,
            all_49_B_words_exact=True,all_non_head_fields_exact_parent=True,
            actual_machine_teacher_or_first_five_verified=False,
            no_second_candidate_on_storage_or_machine_failure=True)
    for name,identity in cfg["inputs"].items():
        need(read_bound(identity["path"],identity) == payload[name], "original input unchanged")
    for name,identity in cfg["sources"].items():
        need(read_bound(ROOT/name,identity) == sources[name], "source unchanged")
    for path,item in READS.items():
        need(list(token(Path(path).lstat())) == item["token"], "all observed identities stable at completion")
    budget()
    record["all_inputs_sources_rechecked"] = True
    return record


result = dict(analysis_complete=False,classification="UNRESOLVED",eligible_for_separately_reviewed_original_producer_check=False)
try:
    result = main()
except BaseException as exc:
    result.update(analysis_complete=False,eligible_for_separately_reviewed_original_producer_check=False,
                  error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
result.update(schema="fixed-B49-Q147-exact-ray-proposal-result-v1",counts=dict(COUNTS),
    counts_scope="before final INPUT_READS/RESULT/TERMINAL writes; stdout carries through-finalization resources",
    CPU_seconds=time.process_time()-CPU,whole_process_CPU_seconds=time.process_time(),
    wall_seconds=time.monotonic()-WALL,outputs=dict(OUTPUTS))
within = lambda: time.process_time() < 40 and time.monotonic()-WALL < 55
if not within():
    result.update(analysis_complete=False,eligible_for_separately_reviewed_original_producer_check=False,finalization_budget_failure=True)
if OWN_OUTPUT:
    save("INPUT_READS.json",READS)
    receipt = save("RESULT.json",result)
    terminal = dict(result=receipt,completed=bool(result["analysis_complete"] and within()),
                    whole_process_CPU_seconds=time.process_time(),wall_seconds=time.monotonic()-WALL,
                    science_after_result=False)
    save("TERMINAL.json",terminal)
    fd = os.open(OUT,os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    if not within():
        terminal["completed"] = False
        save("LATE_COMPLETION_FAILURE.json",dict(completed=False,reason="final durable receipt exceeded original budget"))
else:
    terminal = dict(completed=False,reason="original failure before create-only output namespace",result=result)
signal.alarm(0)
print(json.dumps(terminal,sort_keys=True,allow_nan=False),flush=True)
raise SystemExit(0 if terminal["completed"] else 2)

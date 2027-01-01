"""Read-only exact parameter analysis; no score, forward, fit or candidate write."""
import time as _time
_ENTRY = _time.monotonic()
import resource as _early_resource, signal as _early_signal
def _early_alarm(_s,_f):
    raise TimeoutError("Absolute entry deadline")
for _kind,_cap in ((_early_resource.RLIMIT_CPU,20),(_early_resource.RLIMIT_AS,512<<20),
                   (_early_resource.RLIMIT_FSIZE,4<<20),(_early_resource.RLIMIT_CORE,0)):
    _soft,_hard=_early_resource.getrlimit(_kind)
    _lim=min([_cap]+[x for x in (_soft,_hard) if x!=_early_resource.RLIM_INFINITY])
    _early_resource.setrlimit(_kind,(_lim,_lim))
_early_signal.signal(_early_signal.SIGALRM,_early_alarm)
_early_signal.signal(_early_signal.SIGTERM,_early_alarm)
_early_signal.setitimer(_early_signal.ITIMER_REAL,max(0.001,_ENTRY+25-_time.monotonic()))
import argparse, gzip, hashlib, importlib.metadata, io, json, math, os
from pathlib import Path
import resource, signal, struct, sys, traceback, types
from fractions import Fraction

ROOT = Path(__file__).resolve().parent
EXPECTED_OUTPUT = ROOT / "actual_once"
WALL_SECONDS, OUTER_SECONDS, CPU_SECONDS = 25, 30, 20
AS_BYTES, MAX_OUTPUT_BYTES = 512 << 20, 8 << 20
EXECUTION_ID = "bd719729-high-hazard-ray-training-analysis-rog-v2-once"
HELPER_SHA = "4583b45a3a7c856880ff6abf2af8634ad8badaf08273b40ba11e1957f52d4f88"
PINS = {
 "TRAIN_EPISODES.jsonl.gz":"4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea",
 "TRAIN_FIELDS.npz":"4c0ebc1168033f79994a5dafa733b144a79ce05af2444027c3cdfbc3073f0c06",
 "ORIGINAL_CONSTRAINTS.json":"9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4",
 "ORIGINAL_FIELDS.npz":"e74696c55170d88fe2bbf6de8f4940ef2e6dedb7f22a44fbf0e123bf9d8c5ec5",
 "POSTERIOR_FIT_RESULT.json":"2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718",
 "POSTERIOR_FIELDS.npz":"b8b2231e129099fe51d1b8320aa10b37bef7b3b32fd7faf8a6a9b8973c9c5ade",
 "POSTERIOR_JOINT.npy":"d3cd33ec3d5aeb726b67a1b59d3289c70b98925156cb44878460880c31949358",
 "HCSN_FIELDS.npz":"2a688d9d69d057ec253fb463a53f78b13e4acbc901ac25621c754c309b2797ee",
 "EWMA_FIELDS.npz":"22be685859e7083ba52e1b1249a5eb13367a005aeeef067a2d070cab119d9261"
}
CANDIDATE = {
 "hcsn":"3dfc665db84401ec4be1fa951dea92995fb979526baad6a189a269b7d065b4ff",
 "ewma":"8bbe7ec9ea32734e398ac07b72245404aad479d8d9bb73e0c20f7aa3d4da8a2e"
}
PARENT = {
 "hcsn":"e003236f2fa032efb1db42c48a240243e7f4369ff77161ad1554c90fae6f87f5",
 "ewma":"34ab9a89305be149b0f6ef73bc2b65a68261d66ffa68f72c11f96aa89fb22e6c"
}
Q_PAYLOAD_SHA = "e6807c20d377c5b8417056df2a90205b1be6e2219e8d7146f6c83d89b59c3b2d"
COUNTS = dict(training_json_rows_decoded=0, npz_containers_opened=0,
 npz_arrays_decoded=0, standalone_npy_arrays_decoded=0,
 q_f64_fraction_decodes=0, feature_f64_fraction_decodes=0,
 field_f32_fraction_decodes=0, rms_fraction_decodes=0, margin_fraction_decodes=0,
 protected_rows_constructed=0, exact_c_products=0, exact_A_products=0,
 protected_interval_calls_attempted=0, protected_interval_calls_completed=0,
 independent_original_slack_rows=0, independent_interval_reductions=0,
 endpoint_parameter_fraction_decodes=0, helper_source_executions=0,
 numpy_import_attempts=0, numpy_imports_completed=0,
 original_guard_calls=0, score_calls=0, head_calls=0, model_calls=0,
 fit_calls=0, optimizer_calls=0, candidate_materializations=0,
 exposed_1536_rows_decoded=0, new_seeds=0, explicit_scientific_RNG_calls=0,
 target_ELF_loads=0, target_native_calls=0, production_adoptions=0)
DEADLINE = _ENTRY + WALL_SECONDS

def need(ok, message):
    if not ok:
        raise ValueError(message)

def deadline():
    if _time.monotonic() >= DEADLINE:
        raise TimeoutError("Absolute analysis deadline")

def alarm(_signum, _frame):
    raise TimeoutError("Absolute analysis timer")

def sha(b):
    return hashlib.sha256(b).hexdigest()

def parse_json(raw):
    def invalid_constant(s):
        raise ValueError("Nonfinite JSON constant " + s)
    return json.loads(raw, parse_constant=invalid_constant)

def desc_bytes(path):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink() and path.is_file(), "Regular absolute input")
    b = path.read_bytes()
    return b, dict(path=str(path.resolve()), bytes=len(b), sha256=sha(b))

def read_bound(d):
    need(set(d) == {"path", "bytes", "sha256"}, "Exact descriptor keys")
    b, got = desc_bytes(d["path"])
    need(got == d, "Input descriptor mismatch: " + d["path"])
    deadline()
    return b

def f64_fraction(value):
    need(type(value) in (int, float) and not isinstance(value, bool), "Original numeric scalar")
    v = float(value)
    need(math.isfinite(v), "Finite original F64 scalar")
    return Fraction.from_float(v)

def ieee(word, exponent_bits, fraction_bits, bias):
    sign = -1 if word >> (exponent_bits + fraction_bits) else 1
    exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
    mantissa = word & ((1 << fraction_bits) - 1)
    need(exponent != (1 << exponent_bits) - 1, "Finite IEEE payload")
    if exponent:
        mantissa |= 1 << fraction_bits
        power = exponent - bias - fraction_bits
    else:
        power = 1 - bias - fraction_bits
    v = (Fraction(mantissa << power) if power >= 0
         else Fraction(mantissa, 1 << -power))
    return sign * v

def f32_matrix(raw):
    need(len(raw) == 384, "Two by 48 original F32 bytes")
    words = list(struct.unpack("<96I", raw))
    values = [ieee(w, 8, 23, 127) for w in words]
    COUNTS["field_f32_fraction_decodes"] += 96
    return [values[:48], values[48:]], [words[:48], words[48:]]

def array(np, container, key, shape, dtype):
    a = container[key]
    need(isinstance(a, np.ndarray) and a.shape == shape and a.dtype.str == dtype,
         "Original array shape/dtype: " + key)
    need(a.flags.c_contiguous and not a.dtype.hasobject, "Original C-order nonobject array")
    a.flags.writeable = False
    COUNTS["npz_arrays_decoded"] += 1
    return a

def freeze_check(freeze_raw):
    f = parse_json(freeze_raw)
    need(f["schema"] == "hepta.posterior-ray-training-analysis.freeze.v1", "Freeze schema")
    need(f["scientific_dispatch_authorized"] is False, "Freeze is not dispatch authority")
    paths = set()
    for entry in f["files"]:
        d = entry["descriptor"]
        need(d["path"] not in paths, "Unique frozen path")
        paths.add(d["path"])
        read_bound(d)
    for name in ("analyze_training_rays.py", "INPUT_BINDINGS.json",
                 "ENVIRONMENT_BINDING.json", "PROTOCOL_ZH.md", "ray_interval.py"):
        need(str((ROOT / name).resolve()) in paths, "Consumer source closure: " + name)
    return f, paths

def env_check(environment):
    need(sys.version == environment["python_version"], "Python version")
    need(list(sys.version_info[:3]) == environment["python_version_info"], "Python tuple")
    need(sys.byteorder == environment["sys_byteorder"] == "little", "Little endian")
    got = dict(zip(("sysname", "nodename", "release", "version", "machine"), os.uname()))
    need(got == environment["uname"] and got["machine"] == "x86_64", "Frozen Linux host identity")
    need(str(Path(sys.executable).resolve()) == environment["python_executable"]["path"], "Python executable")
    for key in ("python_executable", "numpy_init", "numpy_core", "supervisor_source"):
        read_bound(environment[key])
    need(importlib.metadata.version("numpy") == environment["numpy_distribution_version"],
         "NumPy distribution identity")
    cpu = environment["selected_cpu"]
    need(type(cpu) is int and cpu in os.sched_getaffinity(0), "Frozen CPU available")
    os.sched_setaffinity(0, {cpu})
    ppid = os.getppid()
    parent_exe = str(Path("/proc/" + str(ppid) + "/exe").resolve())
    parent_cmd = Path("/proc/" + str(ppid) + "/cmdline").read_bytes().split(b"\0")
    parent_cmd = [x.decode() for x in parent_cmd if x]
    expected = [environment["python_executable"]["path"], "-I", "-B",
                environment["supervisor_source"]["path"]] + sys.argv[1:]
    need(parent_exe == environment["python_executable"]["path"] and parent_cmd == expected,
         "Hash-bound Python process-group owner and complete argv")
    need(os.getsid(0) == os.getpid() == os.getpgrp(),
         "Worker is the unique new-session process-group leader")
    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:"))) * 1024
    need(available >= 1 << 30, "One GiB available before array decode")
    fs = os.statvfs(ROOT)
    need(fs.f_bavail * fs.f_frsize >= 64 << 20, "64 MiB free for bounded artifacts")
    return dict(python=sys.version, numpy_distribution=environment["numpy_distribution_version"],
                selected_cpu=cpu, parent_pid=ppid, parent_executable=parent_exe,
                parent_argv=parent_cmd, mem_available_bytes=available,
                free_disk_bytes=fs.f_bavail * fs.f_frsize)

def write_once(out, name, value, written):
    need(Path(name).name == name and "/" not in name, "Flat artifact name")
    raw = (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    need(len(raw) <= 4 << 20 and sum(written.values()) + len(raw) <= MAX_OUTPUT_BYTES,
         "Bounded artifact bytes")
    dst = out / name
    need(not dst.exists(), "No artifact overwrite")
    with dst.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fd = os.open(out, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    written[name] = len(raw)
    return dict(bytes=len(raw), sha256=sha(raw))

def check_structure(w, p, words):
    need(all(w[0][j] == -w[1][j] and p[0][j] == -p[1][j] for j in range(48)),
         "Numerically centered finite candidate and parent")
    need(all(p[k][j] == 0 for k in (0, 1) for j in range(24, 48)), "Zero parent q columns")
    for j in range(12):
        u, v = 24 + 2*j, 25 + 2*j
        x = w[1][u]
        need(x >= 0 and w[0][u] == -x and w[1][v] == -x and w[0][v] == x,
             "Stored nonnegative antisymmetric q pair")
    word = words[1][46]
    need(word == 0x80000000 or 0 <= word <= 0x7f7fffff, "Actual finite nonnegative half word")
    return word

def endpoint(helper, word):
    if word is None:
        return None
    COUNTS["endpoint_parameter_fraction_decodes"] += 1
    return dict(half_word="0x%08x" % word, effective_a_exact=str(helper.coefficient(word)),
                materialized=False)

def consume_npz(np, raw, name):
    z = np.load(io.BytesIO(raw[name]), allow_pickle=False)
    COUNTS["npz_containers_opened"] += 1
    return z

def analyze(np, helper, raw, out, written):
    from contextlib import ExitStack
    expanded = gzip.decompress(raw["TRAIN_EPISODES.jsonl.gz"])
    need(len(expanded) <= 4 << 20, "Bounded original training JSONL")
    records = [parse_json(line) for line in expanded.splitlines()]
    COUNTS["training_json_rows_decoded"] = len(records)
    need(len(records) == 384 and all(r["split"] == "train" for r in records), "384 original TRAIN rows")
    need(all(type(r["row_id"]) is int for r in records) and
         len({r["row_id"] for r in records}) == 384, "Original unique integer row IDs")
    old = parse_json(raw["ORIGINAL_CONSTRAINTS.json"])
    fit = parse_json(raw["POSTERIOR_FIT_RESULT.json"])
    q = np.load(io.BytesIO(raw["POSTERIOR_JOINT.npy"]), allow_pickle=False)
    COUNTS["standalone_npy_arrays_decoded"] = 1
    need(isinstance(q, np.ndarray) and q.shape == (384,24) and q.dtype.str == "<f8"
         and q.flags.c_contiguous and not q.dtype.hasobject, "Original joint F64 array")
    q.flags.writeable = False
    qb = q.tobytes(order="C")
    need(sha(qb) == Q_PAYLOAD_SHA, "Original posterior payload identity")
    qflat = [ieee(w,11,52,1023) for (w,) in struct.iter_unpack("<Q", qb)]
    COUNTS["q_f64_fraction_decodes"] = len(qflat)
    bound = Fraction.from_float(1 + 2e-12)
    need(len(qflat) == 9216 and all(0 < x <= bound for x in qflat), "Interior bounded stored q")
    qexact = [qflat[24*i:24*i+24] for i in range(384)]
    q_rms = fit["probes"]["hcsn"]["rms"][24:]
    need(len(q_rms) == 24 and q_rms == fit["probes"]["ewma"]["rms"][24:],
         "Shared original posterior RMS")
    probes = {}
    with ExitStack() as stack:
        z = {name:stack.enter_context(consume_npz(np,raw,name)) for name in
             ("TRAIN_FIELDS.npz","ORIGINAL_FIELDS.npz","POSTERIOR_FIELDS.npz",
              "HCSN_FIELDS.npz","EWMA_FIELDS.npz")}
        for rep in ("hcsn","ewma"):
            deadline()
            plan, saved = old["probes"][rep], fit["probes"][rep]
            ids, signs = plan["constraint_row_indices"], plan["constraint_signs"]
            row_ids, roles = plan["constraint_row_ids"], plan["constraint_roles"]
            mu_values = plan["required_margins"]
            need(all(isinstance(x,list) and len(x)==354 for x in (ids,signs,row_ids,roles,mu_values)),
                 "Exactly 354 original protected rows")
            need(all(type(i) is int and 0 <= i < 384 for i in ids) and len(set(ids))==354,
                 "Unique original row indices")
            need(all(type(s) is int and s in (-1,1) for s in signs), "Original binary signs")
            need(all(type(r) is int for r in row_ids) and len(set(row_ids))==354,
                 "Unique original protected IDs")
            need([records[i]["row_id"] for i in ids] == row_ids, "Protected source row order")
            need(all(r in row_ids for r in (24220104,24220105)), "Retain original wrong-sign rows")
            need(plan["selected_seeds"] == [12010000,12010004,12010007,12010010],
                 "Original selected target identities")
            for left,right in (("constraint_row_indices","old_constraint_row_indices"),
                               ("constraint_row_ids","old_constraint_row_ids"),
                               ("constraint_signs","constraint_signs"),
                               ("constraint_roles","constraint_roles"),
                               ("required_margins","required_margins")):
                need(plan[left] == saved[right], "Original unchanged constraint " + left)
            need(len(plan["rms"]) == 24 and len(saved["rms"]) == 48, "Original RMS dimensions")
            rms_values = plan["rms"] + q_rms
            rms_array = np.asarray(rms_values, dtype="<f8")
            saved_rms = np.asarray(saved["rms"], dtype="<f8")
            need(rms_array.tobytes() == saved_rms.tobytes(), "Exact saved RMS payload")
            rms = [f64_fraction(x) for x in rms_values]
            COUNTS["rms_fraction_decodes"] += 48
            need(all(x > 0 for x in rms), "Positive finite original RMS")
            train_parent = array(np,z["TRAIN_FIELDS.npz"],rep+"_prior",(2,24),"<f4")
            original_parent = array(np,z["ORIGINAL_FIELDS.npz"],rep+"_prior",(2,24),"<f4")
            posterior_parent = array(np,z["POSTERIOR_FIELDS.npz"],rep+"_prior",(2,48),"<f4")
            own = z[rep.upper()+"_FIELDS.npz"]
            actual_parent = array(np,own,rep+"_prior",(2,48),"<f4")
            candidate = array(np,own,rep+"_joint_candidate",(2,48),"<f4")
            pb, wb = actual_parent.tobytes(order="C"), candidate.tobytes(order="C")
            need(sha(pb)==PARENT[rep] and sha(wb)==CANDIDATE[rep], "Actual original payload pins")
            need(pb==posterior_parent.tobytes(order="C"), "Full original parent archive identity")
            old_b = actual_parent[:,:24].tobytes(order="C")
            need(old_b==train_parent.tobytes(order="C")==original_parent.tobytes(order="C"),
                 "All three original parent sources agree")
            need(actual_parent[:,24:].tobytes(order="C")==bytes(2*24*4),
                 "Original positive-zero posterior parent bytes")
            w, words = f32_matrix(wb)
            p, _ = f32_matrix(pb)
            word0 = check_structure(w,p,words)
            a0 = helper.coefficient(word0)
            need(a0 == w[1][46]-w[0][46], "Actual original half-word definition")
            source_features = [r["features"][rep] for r in records]
            need(all(isinstance(row,list) and len(row)==24 and
                     all(type(v) in (int,float) for v in row) for row in source_features),
                 "Stored original features only")
            h24 = np.asarray(source_features,dtype="<f8")
            need(h24.shape==(384,24) and h24.flags.c_contiguous, "Original feature matrix")
            h24.flags.writeable = False
            hb = h24.tobytes(order="C")
            hflat = [ieee(u,11,52,1023) for (u,) in struct.iter_unpack("<Q",hb)]
            COUNTS["feature_f64_fraction_decodes"] += len(hflat)
            need(len(hflat)==9216 and all(abs(v)<=bound for v in hflat), "Original finite feature bound")
            h = [hflat[24*i:24*i+24]+qexact[i] for i in range(384)]
            cost_terms = [rms[j]*sum((abs(w[k][j]-p[k][j]) for k in (0,1)),Fraction(0))
                          for j in range(48)]
            original_cost = sum(cost_terms,Fraction(0))
            fixed_cost = sum(cost_terms[:46],Fraction(0))
            pair_rms = rms[46]+rms[47]
            effective_cost = sum((rms[j]*abs(w[1][j]-w[0][j]-p[1][j]+p[0][j])
                                  for j in range(48)),Fraction(0))
            need(original_cost==effective_cost==fixed_cost+pair_rms*a0,
                 "Exact original two-row weighted L1 and ray decomposition")
            row_objects, row_records, g_values, slack_values = [], [], [], []
            diff = [w[1][j]-w[0][j] for j in range(46)]
            magnitude_weights = [abs(w[0][j])+abs(w[1][j]) for j in range(46)]
            for i,s,rid,role,mu_value in zip(ids,signs,row_ids,roles,mu_values):
                deadline()
                mu = f64_fraction(mu_value)
                COUNTS["margin_fraction_decodes"] += 1
                need(mu >= 0, "Original nonnegative unbuffered margin")
                c = sum((h[i][j]*diff[j] for j in range(46)),Fraction(0))
                A = sum((abs(h[i][j])*magnitude_weights[j] for j in range(46)),Fraction(0))
                COUNTS["exact_c_products"] += 46
                COUNTS["exact_A_products"] += 46
                qp,qm = h[i][46],h[i][47]
                ident = rep+":"+str(i)+":"+str(rid)
                obj = helper.Row(ident,s,c,A,qp,qm,mu)
                row_objects.append(obj)
                COUNTS["protected_rows_constructed"] += 1
                d,m = qp-qm,qp+qm
                g = s*d-helper.GAMMA*m
                slack = s*(c+a0*d)-helper.GAMMA*(A+a0*m)-helper.TINY-mu
                g_values.append(g); slack_values.append(slack)
                COUNTS["independent_original_slack_rows"] += 1
                row_records.append(dict(identity=ident,original_index=i,original_row_id=rid,
                    original_role=role,sign=s,c_exact=str(c),A_exact=str(A),
                    q_plus_exact=str(qp),q_minus_exact=str(qm),margin_exact=str(mu),
                    original_margin_json_value=mu_value,slope_exact=str(g),
                    original_slack_exact=str(slack)))
            COUNTS["protected_interval_calls_attempted"] += 1
            interval = helper.protected_interval(word0,fixed_cost,pair_rms,Fraction(4),row_objects,354)
            COUNTS["protected_interval_calls_completed"] += 1
            original_pass = original_cost <= 4 and all(x >= 0 for x in slack_values)
            need(interval.original_pass == original_pass, "Independent original slack predicate")
            independent = dict(applicable=original_pass)
            if original_pass:
                maximum = helper.coefficient(helper.MAX_WORD)
                delta_bounds = [(Fraction(4)-original_cost)/pair_rms,maximum-a0]
                delta_bounds += [v/(-g) for g,v in zip(g_values,slack_values) if g < 0]
                delta = min(delta_bounds)
                need(delta >= 0 and interval.lower==a0 and interval.upper==a0+delta,
                     "Independent nondecreasing-ray interval identity")
                canonical = 0 if word0==0x80000000 else word0
                need(interval.status=="NONEMPTY_F32_RAY" and interval.first==canonical
                     and interval.last is not None and interval.last>=canonical,
                     "Original qualified word lies in exact F32 interval")
                independent.update(delta_max_exact=str(delta),lower_exact=str(a0),
                                   upper_exact=str(a0+delta),canonical_original_word="0x%08x"%canonical)
                COUNTS["independent_interval_reductions"] += 1
            rows_identity = write_once(out,rep.upper()+"_PARAMETER_ROWS.json",dict(
                schema="hepta.posterior-ray-protected-row-parameters.v1",representation=rep,
                count=354,source="Frozen original TRAIN features and exact original protected rows",
                input_candidate_sha256=CANDIDATE[rep],input_parent_sha256=PARENT[rep],
                score_calls=0,candidate_materializations=0,rows=row_records),written)
            probe = dict(representation=rep,original_candidate_sha256=CANDIDATE[rep],
                original_parent_sha256=PARENT[rep],original_half_word="0x%08x"%word0,
                original_four_ray_words=["0x%08x"%words[k][j] for k,j in ((0,46),(0,47),(1,46),(1,47))],
                original_a_exact=str(a0),original_weighted_L1_exact=str(original_cost),
                original_old24_L1_exact=str(sum(cost_terms[:24],Fraction(0))),
                original_q24_L1_exact=str(sum(cost_terms[24:],Fraction(0))),
                fixed_other46_L1_exact=str(fixed_cost),pair_rms_sum_exact=str(pair_rms),
                original_budget_exact="4",interval_status=interval.status,
                interval_lower_exact=str(interval.lower),interval_upper_exact=str(interval.upper),
                first=endpoint(helper,interval.first),last=endpoint(helper,interval.last),
                lower_active_reasons=list(interval.lower_reasons),
                upper_active_reasons=list(interval.upper_reasons),
                constant_conflicts=list(interval.constant_conflicts),
                original_a_pass=interval.original_pass,
                original_pass_scope="Exact stored constraints and budget only; original observed F64 readout enclosure not called",
                independent_slack_interval_check=independent,
                has_strictly_larger_F32_half=(interval.last is not None and
                    interval.last>(0 if word0==0x80000000 else word0)),
                stored_training_feature_F64_sha256=sha(hb),
                original_rms_F64_sha256=sha(rms_array.tobytes()),
                parameter_rows_artifact=rows_identity,protected_row_count=354,
                numerical_centering_pass=True,parent_positive_zero_q_bytes_pass=True,
                all_12_q_pairs_nonnegative_antisymmetric_pass=True,
                original_signed_zero_words_preserved=True,
                candidate_materialized=False,actual_consumer_evaluated=False)
            probes[rep] = probe
            write_once(out,"PROGRESS_"+rep.upper()+".json",
                       dict(completed_representations=list(probes),counts=dict(COUNTS)),written)
    need(COUNTS["npz_arrays_decoded"]==10 and COUNTS["protected_rows_constructed"]==708,
         "Complete fixed construction counts")
    need(COUNTS["exact_c_products"]==32568 and COUNTS["exact_A_products"]==32568,
         "Exact fixed-column construction counts")
    return probes, dict(q_payload_sha256=sha(qb),expanded_train_bytes=len(expanded),
                        training_rows=384,posterior_shape=[384,24])

def install_limits():
    for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS",
                "NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        os.environ[key] = "1"
    for kind,maximum in ((resource.RLIMIT_CPU,CPU_SECONDS),(resource.RLIMIT_AS,AS_BYTES),
                         (resource.RLIMIT_FSIZE,4<<20),(resource.RLIMIT_CORE,0)):
        soft,hard = resource.getrlimit(kind)
        finite = [maximum] + [x for x in (soft,hard) if x != resource.RLIM_INFINITY]
        limit = min(finite)
        resource.setrlimit(kind,(limit,limit))
    signal.signal(signal.SIGALRM,alarm)
    signal.signal(signal.SIGTERM,alarm)
    remaining = DEADLINE-_time.monotonic()
    need(remaining>0,"Startup used complete analysis deadline")
    signal.setitimer(signal.ITIMER_REAL,remaining)

def main():
    install_limits()
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze",required=True)
    parser.add_argument("--freeze-sha256",required=True)
    parser.add_argument("--admission",required=True)
    parser.add_argument("--admission-sha256",required=True)
    args = parser.parse_args()
    need(Path(args.freeze).resolve()==ROOT/"SOURCE_FREEZE.json","Fixed freeze path")
    out, written = EXPECTED_OUTPUT, {}
    owned = False
    result = dict(schema="hepta.posterior-ray-training-analysis.result.v1",
                  execution_id=EXECUTION_ID,status="failed",counts=COUNTS,probes={},
                  candidate_materialization_admitted=False,production_adoptions=0)
    try:
        out.mkdir(exist_ok=False)
        owned = True
        write_once(out,"INTENT.json",dict(execution_id=EXECUTION_ID,pid=os.getpid(),
            ppid=os.getppid(),argv=sys.argv,freeze_sha256=args.freeze_sha256,
            admission_sha256=args.admission_sha256,started_monotonic=_ENTRY,
            absolute_success_deadline=DEADLINE,scientific_rows_decoded_so_far=0),written)
        freeze_raw = Path(args.freeze).read_bytes()
        need(sha(freeze_raw)==args.freeze_sha256,"Exact source/input/environment freeze")
        frozen,paths = freeze_check(freeze_raw)
        admission_raw = Path(args.admission).read_bytes()
        need(sha(admission_raw)==args.admission_sha256,"Exact execution admission")
        admission = parse_json(admission_raw)
        need(admission["schema"]=="hepta.posterior-ray-training-analysis.admission.v1"
             and admission["scientific_execution_admitted"] is True
             and admission["execution_id"]==EXECUTION_ID
             and admission["freeze_sha256"]==args.freeze_sha256
             and admission["output_directory"]==str(out)
             and admission["candidate_materialization_admitted"] is False
             and admission["exposed_panel_analysis_admitted"] is False
             and admission["score_or_guard_execution_admitted"] is False,
             "Only this original-training parameter analysis may be admitted")
        need(all(type(v) is int for v in admission["limits"].values()) and
             admission["limits"]==dict(internal_wall_seconds=25,cpu_seconds=20,
             address_space_bytes=512<<20,outer_wall_seconds=30,
             outer_kill_grace_seconds=2,max_output_bytes=8<<20),"Exact bounded admission")
        review_raw = read_bound(admission["source_review"])
        review = parse_json(review_raw)
        need(review["schema"]=="hepta.posterior-ray-training-analysis.source-review.v1"
             and review["review_pass"] is True
             and review["freeze_sha256"]==args.freeze_sha256
             and review["scientific_execution_admitted"] is True,"Independent exact-data source review")
        materialization_raw = read_bound(admission["materialization_receipt"])
        materialization = parse_json(materialization_raw)
        need(materialization["schema"]=="hepta.posterior-ray-training-analysis.materialization.v1"
             and materialization["freeze_sha256"]==args.freeze_sha256
             and materialization["all_frozen_files_verified"] is True
             and materialization["target_analysis_calls"]==0,
             "Actual metadata-only materialization receipt")
        expected_descriptors = {e["descriptor"]["path"]:e["descriptor"] for e in frozen["files"]}
        seen_descriptors = {e["descriptor"]["path"]:e["descriptor"] for e in materialization["files"]
                            if e["readback_exact"] is True}
        need(len(materialization["files"])==len(expected_descriptors)
             and seen_descriptors==expected_descriptors
             and review["materialization_receipt_sha256"]==admission["materialization_receipt"]["sha256"],
             "Review binds exact actual source/input/environment readback")
        binding_raw = (ROOT/"INPUT_BINDINGS.json").read_bytes()
        binding = parse_json(binding_raw)
        need(set(binding["data"])==set(PINS),"Exactly nine frozen numerical input files")
        for name,d in binding["data"].items():
            need(d["sha256"]==PINS[name] and d["path"] in paths,"Exact original data consumer closure")
        environment_raw = (ROOT/"ENVIRONMENT_BINDING.json").read_bytes()
        environment = parse_json(environment_raw)
        need(admission["environment_binding_sha256"]==sha(environment_raw),"Frozen measured environment")
        for key in ("python_executable","numpy_init","numpy_core","supervisor_source"):
            need(environment[key]["path"] in paths,"Runtime descriptor in frozen closure")
        actual_env = env_check(environment)
        write_once(out,"ENVIRONMENT.json",actual_env,written)
        helper_raw = (ROOT/"ray_interval.py").read_bytes()
        need(sha(helper_raw)==HELPER_SHA,"Unchanged previously tested helper")
        unit = parse_json(read_bound(binding["unit_result"]))
        unit_outer = parse_json(read_bound(binding["unit_external"]))
        need(unit["status"]=="passed" and unit["case_count"]==34
             and unit["source_sha256"]==HELPER_SHA
             and unit_outer["actual_exit_code"]==0
             and unit_outer["result_sha256"]==binding["unit_result"]["sha256"],
             "Original unit evidence, not a new test run")
        for d in binding["provenance"].values():
            need(d["path"] in paths,"Provenance consumer closure")
            read_bound(d)
        need(binding["unit_result"]["path"] in paths and binding["unit_external"]["path"] in paths,
             "Frozen unit evidence closure")
        write_once(out,"BINDINGS_CONSUMED.json",dict(
            freeze_sha256=args.freeze_sha256,admission_sha256=args.admission_sha256,
            source_review=admission["source_review"],materialization_receipt=admission["materialization_receipt"],
            data=binding["data"],
            environment_binding_sha256=sha(environment_raw),
            scope="Only 384 original TRAIN rows; no exposed 1536 panel access"),written)
        COUNTS["numpy_import_attempts"] += 1
        import numpy as np
        COUNTS["numpy_imports_completed"] += 1
        need(np.__version__==environment["numpy_distribution_version"] and
             str(Path(np.__file__).resolve())==environment["numpy_init"]["path"],"Actual NumPy module")
        core = sys.modules["numpy._core._multiarray_umath"]
        need(str(Path(core.__file__).resolve())==environment["numpy_core"]["path"],"Actual NumPy storage core")
        need("scipy" not in sys.modules and "torch" not in sys.modules,"No optimizer/model imports")
        module = types.ModuleType("_frozen_ray_interval_reference")
        module.__file__ = str(ROOT/"ray_interval.py")
        sys.modules[module.__name__] = module
        COUNTS["helper_source_executions"] += 1
        exec(compile(helper_raw,module.__file__,"exec"),module.__dict__)
        raw = {name:read_bound(d) for name,d in binding["data"].items()}
        probes,data_summary = analyze(np,module,raw,out,written)
        result["probes"] = probes
        result["data_summary"] = data_summary
        need(Path(args.freeze).read_bytes()==freeze_raw and
             Path(args.admission).read_bytes()==admission_raw and
             read_bound(admission["source_review"])==review_raw and
             read_bound(admission["materialization_receipt"])==materialization_raw,"Admission/freeze original bytes unchanged")
        freeze_check(freeze_raw)
        result.update(status="completed_parameter_analysis",
            source_and_input_identity_pass=True,
            original_exact_numeric_conditions_all_pass=all(p["original_a_pass"] for p in probes.values()),
            actual_original_readout_enclosure_evaluated=False,
            historical_qualifications_overwritten=False,
            runtime_import_internal_rng_activity="NOT_INSTRUMENTED",
            measured_environment=actual_env,
            elapsed_before_result_fsync_seconds=_time.monotonic()-_ENTRY,
            rusage=dict(user_cpu=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                        system_cpu=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                        maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
        deadline()
        result_id = write_once(out,"RESULT.json",result,written)
        manifest = []
        for name in sorted(written):
            b = (out/name).read_bytes()
            manifest.append(dict(path=name,bytes=len(b),sha256=sha(b)))
        write_once(out,"ARTIFACT_MANIFEST.json",dict(schema="hepta.posterior-ray-training-analysis.artifacts.v1",
                   excludes_itself=True,files=manifest),written)
        deadline()
        print(json.dumps(dict(status=result["status"],result_sha256=result_id["sha256"],
             original_a_pass={k:v["original_a_pass"] for k,v in probes.items()},
             elapsed_including_fsync_seconds=_time.monotonic()-_ENTRY,counts=COUNTS)))
        return 0
    except BaseException as e:
        if owned:
            failure = dict(schema="hepta.posterior-ray-training-analysis.failure.v1",
                execution_id=EXECUTION_ID,status="failed",error_type=type(e).__name__,
                error=str(e),traceback=traceback.format_exc(),counts=dict(COUNTS),
                elapsed_seconds=_time.monotonic()-_ENTRY,
                previous_pass_status_files_do_not_override_nonzero_external_exit=True,
                production_adoptions=0)
            try:
                if not (out/"FAILURE.json").exists():
                    write_once(out,"FAILURE.json",failure,written)
            except BaseException:
                pass
        print(json.dumps(dict(status="failed",error_type=type(e).__name__,error=str(e),
                              counts=COUNTS)),file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())

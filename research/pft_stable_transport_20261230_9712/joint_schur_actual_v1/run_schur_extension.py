"""Prepared-only exact extension of one pinned 44-column endpoint contract.
One process; immutable affine_linear.solve_gram; no model/NPZ/F32 cast.
"""
import base64
import encodings.cp437
import hashlib
import io
import json
import math
import os
import re
import resource
import signal
import stat
import sys
import time
import types
import zipfile
from fractions import Fraction

ARCHIVE = (2765970, "efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa")
INPUT = (86463, "1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316")
WITNESS = (2562091, "d58660df9544790958aafae744da78c4a8e205c7f91305646e53491696b1a51f")
CAPSULE = (42008, "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8")
DEPENDENCIES = {
 "affine_contract.py": (9383, "dd5a40cff35c586a1c3b6a4f882fa310b3196c41cbf8fa6af4ac9d35fa65b060"),
 "affine_linear.py": (5686, "6d66bd12659b6181f531ea0286e2b66e59f7cfffc2d083dd3796ad3d3a4dc1c2"),
 "affine_actual_spec.py": (6193, "1bfb7eef2eb77531b6650ba5bdd153fcee112e716df28ae1011b84d686feb0c2")}
OLD_SOURCES = ("affine_contract.py", "affine_linear.py", "affine_lift.py",
 "wire_process_cleanup_v2.py", "affine_actual_spec.py", "affine_actual_inputs.py", "affine_actual_run.py")
ROSTER = {"ARTIFACT_MANIFEST.json"} | {"prepared/"+x for x in OLD_SOURCES +
 ("AFFINE_INPUT_V1.json", "EXECUTION_PROTOCOL.json", "ACTUAL_FREEZE.json")} | {
 "actual/"+x for x in ("CALL_INTENT.json", "AFFINE_WITNESS.private.json", "AFFINE_TRACE.json",
 "AFFINE_SUMMARY.json", "child.stdout", "child.stderr")}
OUTPUT_CAPS = {"INTENT.json":32768, "SCHUR_WITNESS.private.json":25165824,
 "SCHUR_TRACE.json":1048576, "SCHUR_SUMMARY.json":131072}
GLOBAL_WORK_CAP = 3000000
INTEGER_MUL_CAP = 276992
INTEGER_ADD_CAP = 284772

IO = {"reads_attempted":0, "reads_returned":0, "reads_validated":0, "bytes_read":0}
TRACE = {"schema":"pft.incremental-schur.trace.v1", "status":"entered", "stage":"startup",
 "phases":{}, "io":IO, "json_parses_attempted":0, "json_parses_returned":0,
 "zip_members_attempted":0, "zip_members_returned":0, "zip_bytes_returned":0,
 "capsule_decodes_attempted":0, "capsule_decodes_returned":0,
 "f32_attempted":0, "f32_returned":0, "f32_validated":0, "negative_zero_words":0,
 "i64_decoded":0, "dyadics_decoded":0, "module_loads_attempted":0, "module_loads_returned":0,
 "integer_mul_attempted":0, "integer_mul_returned":0,
 "integer_add_attempted":0, "integer_add_returned":0, "integer_max_bits":0,
 "global_work_attempted":0, "global_work_admitted":0, "global_work_returned":0,
 "global_work_validated":0, "solver_calls_attempted":0, "solver_calls_returned":0,
 "solver_calls_incompatible":0, "output_writes":{}, "errors":[],
 "model_calls":0, "npz_decodes":0, "checkpoint_reads":0, "f32_casts":0}
STATE = {"schema":"pft.incremental-schur.witness.v1", "status":"incomplete",
 "contract":"original44 frozen exact D plus exact parent scores on exposed32",
 "fresh_holdout":False, "native_feasibility_verified":False}
OWNED = set()
C = LINEAR = SPEC = Work = None
ZERO, TWO = Fraction(0), Fraction(2)

def need(ok, code):
    if not ok:
        raise ValueError(code)

def identity(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def pin(raw, expected):
    need((expected[0] is None or len(raw) == expected[0]) and
         hashlib.sha256(raw).hexdigest() == expected[1], "BYTE_IDENTITY")
    return identity(raw)

def error_record(stage, error):
    code = str(error)
    if re.fullmatch(r"[A-Z][A-Z0-9_]{0,159}", code) is None:
        code = "ORDINARY_EXCEPTION_NO_RAW_DETAIL"
    return {"stage":stage, "type":type(error).__name__, "code":code}

def json_parse(raw):
    TRACE["json_parses_attempted"] += 1
    def pairs(items):
        out = {}
        for key, value in items:
            need(type(key) is str and key not in out, "JSON_DUPLICATE_KEY")
            out[key] = value
        return out
    def reject(unused):
        raise ValueError("JSON_NONFINITE")
    result = json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)
    TRACE["json_parses_returned"] += 1
    return result

def read_file(path, expected, cap):
    IO["reads_attempted"] += 1
    need(IO["reads_attempted"] <= 9 and IO["bytes_read"] + cap + 1 <= 3500000,
         "READ_BUDGET")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    OWNED.add(fd)
    with os.fdopen(fd, "rb") as stream:
        OWNED.remove(fd)
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "REGULAR_FILE_EXTENT")
        raw = stream.read(cap + 1)
        IO["reads_returned"] += 1
        IO["bytes_read"] += len(raw)
        after = os.fstat(stream.fileno())
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns) ==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
             "FILE_CHANGED_DURING_READ")
    need(len(raw) <= cap, "READ_CAP")
    observed = pin(raw, expected)
    IO["reads_validated"] += 1
    return raw, observed

def load_modules(root):
    global C, LINEAR, SPEC, Work
    modules = {}
    for filename in ("affine_contract.py", "affine_actual_spec.py", "affine_linear.py"):
        raw, observed = read_file(os.path.join(root,filename), DEPENDENCIES[filename], 65536)
        TRACE.setdefault("source_before",{})[filename] = observed
        name = filename[:-3]
        need(name not in sys.modules, "MODULE_ALREADY_LOADED")
        TRACE["module_loads_attempted"] += 1
        module = types.ModuleType(name)
        module.__file__ = filename
        sys.modules[name] = module
        exec(compile(raw, filename, "exec"), module.__dict__)
        modules[name] = module
        TRACE["module_loads_returned"] += 1
    C, LINEAR, SPEC = (modules[x] for x in
                       ("affine_contract","affine_linear","affine_actual_spec"))
    need((C.INPUT_BITS,C.BIT_CAP,C.WORK_CAP,C.MAX_D,C.MAX_M,C.MAX_K) ==
         (2048,32768,1500000,128,44,3), "CORE_CONSTANTS")
    class CountedWork(C.Work):
        def start(self, name):
            TRACE["global_work_attempted"] += 1
            need(TRACE["global_work_admitted"] < GLOBAL_WORK_CAP, "GLOBAL_WORK_CAP")
            record = super().start(name)
            TRACE["global_work_admitted"] += 1
            return record
        def finish(self, record, value, cap=C.BIT_CAP):
            TRACE["global_work_returned"] += 1
            answer = super().finish(record, value, cap)
            TRACE["global_work_validated"] += 1
            return answer
    Work = CountedWork

def phase(name):
    need(name not in TRACE["phases"], "PHASE_REPEATED")
    trace = C.begin_trace({})
    TRACE["phases"][name] = trace
    TRACE["stage"] = name
    return Work(trace)

def complete(work):
    work.trace.update(status="completed", completed=1)

def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",",":"),
                       ensure_ascii=True, allow_nan=False)+"\n").encode("ascii")

def same(left, right):
    return canonical(left) == canonical(right)

def archive_members(raw):
    need(len(raw) == ARCHIVE[0], "ARCHIVE_EXTENT")
    chosen = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 17 and {e.filename for e in entries} == ROSTER and
             not archive.comment and sum(e.file_size for e in entries) <= len(raw), "ZIP_ROSTER")
        for entry in entries:
            need(entry.compress_type == zipfile.ZIP_STORED and
                 entry.compress_size == entry.file_size and entry.flag_bits == 0 and
                 stat.S_ISREG(entry.external_attr >> 16), "ZIP_METADATA")
        def take(name, size, expected=None):
            TRACE["zip_members_attempted"] += 1
            with archive.open(name) as stream:
                payload = stream.read(size+1)
                TRACE["zip_members_returned"] += 1
                TRACE["zip_bytes_returned"] += len(payload)
            need(len(payload) == archive.getinfo(name).file_size and len(payload) <= size,
                 "ZIP_MEMBER_EXTENT")
            if expected is not None:
                pin(payload, expected)
            return json_parse(payload)
        manifest = take("ARTIFACT_MANIFEST.json", 32768)
        need(manifest["schema"] == "pft.exact-affine.archive-manifest.v1" and
             set(manifest["members"]) == ROSTER-{"ARTIFACT_MANIFEST.json"}, "ARCHIVE_MANIFEST")
        for name, expected in (("prepared/AFFINE_INPUT_V1.json",INPUT),
                               ("actual/AFFINE_WITNESS.private.json",WITNESS)):
            need(same(manifest["members"][name], {"bytes":expected[0],"sha256":expected[1]}),
                 "MANIFEST_MEMBER_PIN")
            chosen[name] = take(name, expected[0], expected)
    TRACE["zip_closed"] = True
    return chosen["prepared/AFFINE_INPUT_V1.json"], chosen["actual/AFFINE_WITNESS.private.json"]

def metadata(v, witness):
    need(v["schema"] == "pft.exact-affine.actual-reuse-input.v1" and
         v["source_audit_accepted"] is True, "INPUT_SCHEMA")
    science = dict(SPEC.RESULTS_PIN, git_commit=SPEC.RESULTS_COMMIT,
      path="research/pft_stable_transport_20261230_9712/kl_actual_compare_v1/RESULTS.json")
    need(same(v["source_science_result"], science) and
         same(v["source_audit_stdout"], SPEC.AUDIT_STDOUT_PIN) and
         v["source_audit_code_sha256"] == SPEC.AUDIT_SOURCE_SHA, "INPUT_LINEAGE")
    need(same(v["parent_checkpoint_metadata"], {"bytes":28143920,"sha256":SPEC.CHECKPOINT_SHA})
         and same(v["parent_head_metadata"], {"bytes":25755648,"dtype":"float32",
                  "shape":[50304,128],"sha256":SPEC.PARENT_HEAD_SHA}), "PARENT_METADATA")
    need(same(v["head_row_ids"],SPEC.ROW_IDS) and same(v["dimensions"],
         {"d":128,"m":44,"k":3,"protected":32,"targets":12}), "INPUT_DIMENSIONS")
    need(same(v["wanted_delta_f64"],SPEC.WANTED_HEX) and
         same(v["construction_for_next_core"],SPEC.EXPECTED_CONSTRUCTION) and
         same(v["original_npz_reads_in_extraction"],0) and same(v["model_calls"],0),
         "OLD_CONTRACT")
    cap = v["capsule"]
    need(cap["schema"] == "pft.kl.exact-lift-reuse-capsule.v1" and
         same(cap["source_archive"],SPEC.ARCHIVE_PIN) and
         same(cap["source_results"],SPEC.RESULTS_PIN) and
         same(cap["data_identity"],SPEC.CAPSULE_PIN), "CAPSULE_LINEAGE")
    need(same(cap["teacher_call_ids"],list(range(65,77))) and
         same(cap["protect_call_ids"],list(range(77,109))) and
         same(cap["parent_new32_call_ids"],list(range(1,33))) and
         same(cap["row_ids"],SPEC.ROW_IDS) and cap["f64_desired_rhs_reference"] ==
         "pinned RESULTS.json /construction/wanted_delta_f64", "CAPSULE_ORDER")
    need(type(cap["data_base64"]) is str and len(cap["data_base64"]) == 56012,
         "BASE64_EXTENT")
    TRACE["capsule_decodes_attempted"] += 1
    raw = base64.b64decode(cap["data_base64"], validate=True)
    TRACE["capsule_decodes_returned"] += 1
    pin(raw,CAPSULE)
    need(base64.b64encode(raw).decode("ascii") == cap["data_base64"], "BASE64_CANONICAL")
    need(type(cap["segments"]) is list and len(cap["segments"]) == 6, "SEGMENT_ROSTER")
    parts = {}
    for entry, frozen in zip(cap["segments"],SPEC.SEGMENTS):
        name, offset, size, shape, dtype, npz, npy, sha = frozen
        need(set(entry) == {"name","offset","bytes","array","npz","npy",
                           "npy_file_identity","row_payload_sha256"}, "SEGMENT_FIELDS")
        for key, value in (("name",name),("offset",offset),("bytes",size),
             ("array",{"bytes":size,"shape":shape,"dtype":dtype,"sha256":sha}),
             ("npz",npz),("npy",npy)):
            need(same(entry[key],value), "SEGMENT_BINDING")
        nr = entry["npy_file_identity"]
        need(set(nr) == {"bytes","sha256"} and type(nr["bytes"]) is int and
             size < nr["bytes"] <= size+4108 and C.sha_shape(nr["sha256"]), "NPY_IDENTITY")
        count = shape[0] if len(shape) == 2 else 1
        hashes = entry["row_payload_sha256"]
        need(type(hashes) is list and len(hashes) == count and
             all(C.sha_shape(x) for x in hashes), "ROW_HASH_ROSTER")
        part = raw[offset:offset+size]
        pin(part,(size,sha))
        stride = size//count
        for i, digest in enumerate(hashes):
            need(hashlib.sha256(part[i*stride:(i+1)*stride]).hexdigest() == digest,
                 "ROW_PAYLOAD_SHA")
        parts[name] = part
    order = v["constraint_order"]
    need(type(order) is list and len(order) == 44, "OLD_ORDER")
    for i, item in enumerate(order):
        protected, j = i < 32, i if i < 32 else i-32
        need(set(item) == {"role","index_within_role","call_id","label","input_ids","hidden_sha256"},
             "ORDER_FIELDS")
        need(same(item["role"],"kl_protect" if protected else "kl_teacher") and
             same(item["index_within_role"],j) and same(item["call_id"],(77 if protected else 65)+j)
             and item["hidden_sha256"] == cap["segments"][1 if protected else 0]["row_payload_sha256"][j],
             "ORDER_BINDING")
        need(type(item["label"]) is str and 1 <= len(item["label"]) <= 64 and
             type(item["input_ids"]) is list and 1 <= len(item["input_ids"]) <= 256 and
             all(type(x) is int and 0 <= x < 50304 for x in item["input_ids"]), "ORDER_INPUTS")
    result = witness["result"]
    need(witness["schema"] == "pft.exact-affine.full-witness.v1" and
         result["schema"] == "pft.exact-affine.result.v1" and
         result["version"] == C.VERSION and type(result["rank"]) is int and
         result["rank"] == 44 and same(result["pivot_columns"],list(range(44))) and
         result["all_original_constraints_verified"] is True, "PINNED_WITNESS_SCOPE")
    STATE["input_lineage"] = {"archive":identity_from_pin(ARCHIVE), "input":identity_from_pin(INPUT),
      "witness":identity_from_pin(WITNESS), "capsule":identity_from_pin(CAPSULE),
      "old_contract":v["construction_for_next_core"], "segments":cap["segments"],
      "old_order":order, "exposed_new_call_ids":cap["parent_new32_call_ids"],
      "new_target":"T = exact P F; not the old stored Y and not a fresh holdout"}
    return parts, result

def identity_from_pin(value):
    return {"bytes":value[0], "sha256":value[1]}

def integer(op, a, b):
    key = "integer_"+op
    TRACE[key+"_attempted"] += 1
    cap = INTEGER_MUL_CAP if op == "mul" else INTEGER_ADD_CAP
    need(TRACE[key+"_attempted"] <= cap, "INTEGER_WORK_CAP")
    value = a*b if op == "mul" else a+b
    TRACE[key+"_returned"] += 1
    bits = abs(value).bit_length()
    TRACE["integer_max_bits"] = max(TRACE["integer_max_bits"],bits)
    need(bits <= 565, "INTEGER_BIT_CAP")
    return value

def integer_dot(a, b):
    need(len(a) == len(b), "INTEGER_DOT_SHAPE")
    total = 0
    for x,y in zip(a,b):
        total = integer("add",total,integer("mul",x,y))
    return total

def f32_units(raw, rows, columns):
    need(len(raw) == 4*rows*columns, "F32_EXTENT")
    values, cursor = [],0
    for unused in range(rows):
        row = []
        for unused_column in range(columns):
            TRACE["f32_attempted"] += 1
            word = int.from_bytes(raw[cursor:cursor+4],"little")
            cursor += 4
            TRACE["f32_returned"] += 1
            exponent, mantissa = (word >> 23)&255, word&0x7fffff
            need(exponent != 255, "F32_NONFINITE")
            value = mantissa if exponent == 0 else (0x800000|mantissa) << (exponent-1)
            row.append(-value if word >> 31 else value)
            TRACE["negative_zero_words"] += int(word == 0x80000000)
            TRACE["f32_validated"] += 1
        values.append(tuple(row))
    return tuple(values)

def rational(record, work, cap=5906):
    action = work.start("pinned_witness_fraction")
    need(type(record) is dict and set(record) == {"numerator_hex","denominator_hex"},
         "FRACTION_FIELDS")
    n,d = record["numerator_hex"],record["denominator_hex"]
    need(type(n) is str and type(d) is str and len(n) <= (cap+3)//4+1 and
         len(d) <= (cap+3)//4 and re.fullmatch(r"-?[0-9a-f]+",n) is not None and
         re.fullmatch(r"[0-9a-f]+",d) is not None, "FRACTION_HEX")
    numerator, denominator = int(n,16),int(d,16)
    need(denominator > 0 and format(numerator,"x") == n and format(denominator,"x") == d
         and max(abs(numerator).bit_length(),denominator.bit_length()) <= cap and
         math.gcd(numerator,denominator) == 1, "FRACTION_CANONICAL")
    return work.finish(action,Fraction(numerator,denominator))

def rational_matrix(value, rows, columns, work, cap=5906):
    need(type(value) is list and len(value) == rows and
         all(type(row) is list and len(row) == columns for row in value), "FRACTION_MATRIX")
    return tuple(tuple(rational(x,work,cap) for x in row) for row in value)

def decode_geometry(parts, work):
    teacher = f32_units(parts["teacher_hidden"],12,128)
    protect = f32_units(parts["protect_hidden"],32,128)
    Pu = f32_units(parts["original_rows"],3,128)
    Yu = f32_units(parts["rows"],3,128)
    exposed = f32_units(parts["parent_new32_hidden"],32,128)
    ids = []
    for offset in (0,8,16):
        ids.append(int.from_bytes(parts["row_ids"][offset:offset+8],"little",signed=True))
        TRACE["i64_decoded"] += 1
    need(ids == SPEC.ROW_IDS and TRACE["f32_validated"] == 10496, "DECODE_COUNTS")
    Ku,Fu = tuple(zip(*(protect+teacher))),tuple(zip(*exposed))
    def values(units, power):
        return tuple(tuple(work.scalar(Fraction(x,1 << power)) for x in row) for row in units)
    K,F,P,Y = values(Ku,149),values(Fu,149),values(Pu,149),values(Yu,149)
    D, Du = [],[]
    for row in SPEC.WANTED_HEX:
        rr,uu = [],[]
        for text in row:
            match = re.fullmatch(r"(-?)0x1\.([0-9a-f]{13})p([+-][0-9]+)",text)
            need(match is not None, "D_HEX_FORMAT")
            exponent = int(match[3])-52
            need(-56 <= exponent <= -49, "D_EXPONENT")
            mantissa = int("1"+match[2],16)*(-1 if match[1] else 1)
            rr.append(work.scalar(("dyadic",mantissa,exponent)))
            uu.append(mantissa << (298+exponent))
            TRACE["dyadics_decoded"] += 1
        D.append(tuple(rr))
        Du.append(tuple(uu))
    q = tuple(tuple(ZERO if j < 32 else D[j-32][h] for j in range(44)) for h in range(3))
    Kcols,Fcols = tuple(zip(*Ku)),tuple(zip(*Fu))
    Bu,Tu = [],[]
    for h in range(3):
        rr = []
        for j in range(44):
            value = integer_dot(Pu[h],Kcols[j])
            if j >= 32:
                value = integer("add",value,Du[j-32][h])
            rr.append(value)
        Bu.append(tuple(rr))
        Tu.append(tuple(integer_dot(Pu[h],col) for col in Fcols))
    B,T = values(Bu,298),values(Tu,298)
    need(TRACE["i64_decoded"] == 3 and TRACE["dyadics_decoded"] == 36, "INPUT_COUNTS")
    return K,F,P,Y,q,B,T,Ku,Fu

def equal_matrix(left, right, work, code):
    need(len(left) == len(right) and all(len(a) == len(b) for a,b in zip(left,right)),
         "EQUALITY_SHAPE")
    for aa,bb in zip(left,right):
        for a,b in zip(aa,bb):
            need(work.eq(a,b),code)

def original_binding(v, witness, K, P, B, Y, stored, work):
    segments = v["capsule"]["segments"]
    lineage = {"schema":"pft.exact-affine.actual-lineage.v1",
      "input":SPEC.INPUT_PIN,"audit_stdout":SPEC.AUDIT_STDOUT_PIN,
      "audit_source_sha256":SPEC.AUDIT_SOURCE_SHA,"archive":SPEC.ARCHIVE_PIN,
      "producer_results":SPEC.RESULTS_PIN,"producer_freeze_sha256":SPEC.SCIENCE_FREEZE_SHA,
      "checkpoint_sha256":SPEC.CHECKPOINT_SHA,"parent_head_sha256":SPEC.PARENT_HEAD_SHA,
      "capsule_identity":SPEC.CAPSULE_PIN,"segments":segments,
      "used_segment_names":[x[0] for x in SPEC.SEGMENTS[:5]],
      "unused_segment_numeric_words":0,"order":v["constraint_order"]}
    need(same(witness["lineage"],lineage), "ORIGINAL_LINEAGE")
    features = {"K_layout":"[protect32;teacher12].T",
      "segments":[segments[1],segments[0]],"parent_head_sha256":SPEC.PARENT_HEAD_SHA}
    objective = {"metric":"euclidean_mu1","absolute_rows":SPEC.ROW_IDS,
      "fixed_D_hex":SPEC.WANTED_HEX,"source_results":SPEC.RESULTS_PIN,
      "B":"P K + [zeros(3,32), D.T]","probability_reoptimized":False}
    digest = C.problem_digest(K,P,B,Y,None,work.trace)
    binding = {"schema":"pft.exact-affine.context.v1","version":C.VERSION,
      "axis":"physical_parameter_coordinates","metric":"euclidean_mu1",
      "input_role":"provided_exact_values","parent_sha256":SPEC.PARENT_HEAD_SHA,
      "features_sha256":hashlib.sha256(canonical(features)).hexdigest(),
      "protection_sha256":SPEC.SEGMENTS[1][-1],
      "objective_sha256":hashlib.sha256(canonical(objective)).hexdigest(),
      "constraint_order_sha256":hashlib.sha256(canonical(v["constraint_order"])).hexdigest(),
      "problem_sha256":digest,"head_row_ids":SPEC.ROW_IDS,"protected_count":32,"target_count":12,
      "physical_blocks":SPEC.BLOCKS,"stored_f32_sha256":SPEC.SEGMENTS[3][-1],
      "stored_lineage_sha256":hashlib.sha256(canonical(lineage)).hexdigest()}
    need(same(binding,witness["result"]["context"]), "ORIGINAL_SEMANTIC_BINDING")
    need(C.context(binding,128,44,3,stored,work.trace) == tuple(map(tuple,SPEC.BLOCKS)),
         "ORIGINAL_CONTEXT_VALIDATION")
    STATE["original_context"] = binding

def common_units(value):
    denominator = value.denominator
    need(denominator & (denominator-1) == 0 and denominator.bit_length() <= 299,
         "DYADIC_GRAM_DENOMINATOR")
    units = value.numerator << (299-denominator.bit_length())
    need(abs(units).bit_length() <= 561, "DYADIC_GRAM_UNITS")
    return format(units,"x")

def inherited_baseline(result, K, P, B, q, work):
    G = rational_matrix(result["gram"],44,44,work)
    qq = rational_matrix(result["q"],3,44,work)
    ell = rational_matrix(result["optimal_dual_free_zero"],3,44,work)
    optimum = rational_matrix(result["optimum"],3,128,work)
    energy = rational(result["optimum_objective"],work)
    for i in range(44):
        for j in range(i+1,44):
            need(work.eq(G[i][j],G[j][i]), "OLD_GRAM_SYMMETRY")
    equal_matrix(q,qq,work,"OLD_Q")
    equal_matrix(LINEAR.response(ell,G,work),q,work,"OLD_DUAL_RESIDUAL")
    U = LINEAR.lift(ell,K,work)
    equal_matrix(LINEAR.matrix_add(P,U,work),optimum,work,"OLD_STATIONARITY")
    equal_matrix(LINEAR.response(optimum,K,work),B,work,"OLD_EXACT_CONSTRAINTS")
    need(work.eq(work.div(LINEAR.squared(U,work),TWO),energy) and work.le(ZERO,energy),
         "OLD_OPTIMUM_ENERGY")
    STATE["inherited_baseline"] = {"rank":44,"original_gram_recomputed":False,
      "source_witness":identity_from_pin(WITNESS),"old_equations_rechecked":132,
      "stationarity_coordinates_rechecked":384,"minimum_half_energy":energy,
      "old_stored_Y_used_only_for_problem_identity":True}
    STATE["G_upper_units_2pow_minus298"] = [
        common_units(G[i][j]) for i in range(44) for j in range(i,44)]
    return G,ell,U,energy

def integer_statistics(Ku,Fu,work):
    E = [[0]*32 for unused in range(44)]
    gamma = [[0]*32 for unused in range(32)]
    TRACE["integer_blocks"] = []
    for first,end in SPEC.BLOCKS:
        record = {"first":first,"end":end,"attempted":1,"completed":0}
        TRACE["integer_blocks"].append(record)
        for i in range(44):
            for j in range(32):
                local = integer_dot(tuple(Ku[a][i] for a in range(first,end)),
                                    tuple(Fu[a][j] for a in range(first,end)))
                E[i][j] = integer("add",E[i][j],local)
        for i in range(32):
            for j in range(i,32):
                local = integer_dot(tuple(Fu[a][i] for a in range(first,end)),
                                    tuple(Fu[a][j] for a in range(first,end)))
                gamma[i][j] = integer("add",gamma[i][j],local)
                gamma[j][i] = gamma[i][j]
        record["completed"] = 1
    need(TRACE["integer_mul_returned"] == INTEGER_MUL_CAP and
         TRACE["integer_add_returned"] == INTEGER_ADD_CAP, "INTEGER_FINAL_COUNTS")
    STATE["E_units_2pow_minus298"] = [[format(x,"x") for x in row] for row in E]
    STATE["gamma_upper_units_2pow_minus298"] = [
        format(gamma[i][j],"x") for i in range(32) for j in range(i,32)]
    rational_E = tuple(tuple(work.scalar(Fraction(x,1 << 298)) for x in row) for row in E)
    rational_gamma = tuple(tuple(work.scalar(Fraction(x,1 << 298)) for x in row) for row in gamma)
    return rational_E,rational_gamma

def solve_batch(name, matrix, rhs, allow_incompatible=False):
    work = phase(name)
    TRACE["solver_calls_attempted"] += 1
    need(TRACE["solver_calls_attempted"] <= 7, "SOLVER_CALL_CAP")
    try:
        result,pivots = LINEAR.solve_gram(matrix,rhs,work)
    except BaseException as error:
        work.trace.update(status="failed", error=error_record(name,error))
        if (allow_incompatible and isinstance(error,C.LiftError) and
            str(error) == "UNREACHABLE_EXACT_CONSTRAINTS" and
            work.trace.get("unreachable_witness_completed") == 1):
            TRACE["solver_calls_incompatible"] += 1
            work.trace["status"] = "incompatible_with_checked_left_null_witness"
            return None,None,work
        raise
    TRACE["solver_calls_returned"] += 1
    complete(work)
    return result,pivots,work

def rational_matrix_digest(matrix):
    hasher = hashlib.sha256()
    count = 0
    for row in matrix:
        for value in row:
            raw = (format(value.numerator,"x")+"/"+format(value.denominator,"x")+"\n").encode("ascii")
            need(count+len(raw) <= 24000000, "DERIVED_MATRIX_HASH_CAP")
            hasher.update(raw)
            count += len(raw)
    return {"shape":[len(matrix),len(matrix[0])],"serialization":"row-major nhex/dhex LF",
            "bytes":count,"sha256":hasher.hexdigest()}

def schur_geometry(G,E,gamma,q):
    columns = tuple(zip(*E))
    solutions = []
    for batch,first in enumerate(range(0,32,6)):
        rows = columns[first:min(first+6,32)]
        answer,pivots,unused = solve_batch("GA_batch_"+str(batch+1),G,rows)
        need(pivots == tuple(range(44)), "OLD_RANK_CHANGED")
        solutions.extend(answer)
    A = tuple(zip(*solutions))
    need(len(A) == 44 and all(len(row) == 32 for row in A), "A_SHAPE")
    STATE["A_identity"] = rational_matrix_digest(A)
    work = phase("schur_and_rhs")
    S = [[ZERO]*32 for unused in range(32)]
    for i in range(32):
        for j in range(i,32):
            value = work.sub(gamma[i][j],LINEAR.dot(columns[i],solutions[j],work))
            S[i][j] = value
            S[j][i] = value
    for i in range(32):
        need(work.le(ZERO,S[i][i]), "SCHUR_NEGATIVE_DIAGONAL")
    R = tuple(tuple(work.sub(ZERO,LINEAR.dot(row,col,work)) for col in solutions) for row in q)
    S = tuple(tuple(row) for row in S)
    STATE["S_upper"] = [S[i][j] for i in range(32) for j in range(i,32)]
    STATE["R"] = R
    complete(work)
    return A,S,R

def incompatible_result(A,S,R,K,F,B,T,solve_work):
    work = phase("physical_incompatibility")
    record = solve_work.trace["unreachable"]
    h = record["rhs_index"]
    need(type(h) is int and 0 <= h < 3, "INCOMPATIBLE_RHS_INDEX")
    a = tuple(rational(x,work,C.BIT_CAP) for x in record["left_null_vector"])
    need(len(a) == 32, "NULL_VECTOR_SHAPE")
    minus_Aa = tuple(work.sub(ZERO,LINEAR.dot(row,a,work)) for row in A)
    b = minus_Aa+a
    zeros = tuple(work.add(LINEAR.dot(K[i],minus_Aa,work),
                           LINEAR.dot(F[i],a,work)) for i in range(128))
    for value in zeros:
        need(work.eq(value,ZERO), "PHYSICAL_NULL_RESIDUAL")
    pairings = tuple(work.add(LINEAR.dot(B[j],minus_Aa,work),LINEAR.dot(T[j],a,work))
                     for j in range(3))
    value = LINEAR.dot(R[h],a,work)
    need(not work.eq(value,ZERO) and work.eq(value,pairings[h]), "PHYSICAL_INCOMPATIBILITY")
    rank = solve_work.trace["rank_completed"]
    need(type(rank) is int and 0 <= rank <= 32, "SCHUR_RANK_RANGE")
    STATE.update(status="completed_incompatible",compatible=False,
      schur_rank=rank,joint_rank=44+rank,candidate=None,minimum_half_energy=None,
      additional_half_energy=None,
      incompatibility={"rhs_index":h,"joint_left_null_vector":b,
       "all_128_physical_null_residuals":zeros,"absolute_rhs_pairings":pairings,
       "selected_rhs_pairing":value,"original_solver_witness":record})
    complete(work)

def compatible_result(A,L,pivots,ell,Uold,old_energy,K,F,P,q,B,T,R):
    work = phase("joint_candidate_and_verification")
    # Shared L and M, followed by physical-coordinate reconstruction.
    M = tuple(tuple(LINEAR.dot(row,col,work) for col in A) for row in L)
    old_dual = LINEAR.matrix_sub(ell,M,work)
    update = LINEAR.matrix_add(LINEAR.lift(old_dual,K,work),LINEAR.lift(L,F,work),work)
    candidate = LINEAR.matrix_add(P,update,work)
    V = LINEAR.matrix_sub(update,Uold,work)
    old_residuals = LINEAR.matrix_sub(LINEAR.response(candidate,K,work),B,work)
    new_residuals = LINEAR.matrix_sub(LINEAR.response(candidate,F,work),T,work)
    STATE["all_228_constraint_residuals"] = tuple(a+b for a,b in zip(old_residuals,new_residuals))
    for row in STATE["all_228_constraint_residuals"]:
        for value in row:
            need(work.eq(value,ZERO), "JOINT_EXACT_CONSTRAINTS")
    inner = ZERO
    for a,b in zip(Uold,V):
        inner = work.add(inner,LINEAR.dot(a,b,work))
    need(work.eq(inner,ZERO), "INCREMENT_ORTHOGONALITY")
    extra = work.div(LINEAR.squared(V,work),TWO)
    pairing = ZERO
    for a,b in zip(R,L):
        pairing = work.add(pairing,LINEAR.dot(a,b,work))
    need(work.eq(extra,work.div(pairing,TWO)) and work.le(ZERO,extra), "EXTRA_ENERGY_IDENTITY")
    energy = work.div(LINEAR.squared(update,work),TWO)
    need(work.eq(energy,work.add(old_energy,extra)), "PYTHAGOREAN_ENERGY")
    linear_term = ZERO
    for a,b in zip(old_dual,q):
        linear_term = work.add(linear_term,LINEAR.dot(a,b,work))
    dual_value = work.sub(linear_term,energy)
    need(work.eq(dual_value,energy), "JOINT_PRIMAL_DUAL_EQUALITY")
    need(len(pivots) <= 32, "SCHUR_RANK_RANGE")
    STATE.update(status="completed_compatible",compatible=True,schur_rank=len(pivots),
      schur_pivot_columns=pivots,joint_rank=44+len(pivots),candidate=candidate,
      joint_dual=tuple(a+b for a,b in zip(old_dual,L)),
      additional_half_energy=extra,minimum_half_energy=energy,joint_dual_lower=dual_value,
      all_original_132_and_new_96_equalities_verified=True,
      incremental_orthogonality=inner,
      minimum_norm_basis="full equality feasibility plus shared joint-dual stationarity",
      physical_reconstruction="L F_block.T - (L A.T) K_block.T; single process")
    complete(work)

def compute(v,witness):
    parts,result = metadata(v,witness)
    work = phase("input_and_baseline")
    K,F,P,Y,q,B,T,Ku,Fu = decode_geometry(parts,work)
    original_binding(v,witness,K,P,B,Y,parts["rows"],work)
    G,ell,Uold,old_energy = inherited_baseline(result,K,P,B,q,work)
    E,gamma = integer_statistics(Ku,Fu,work)
    complete(work)
    A,S,R = schur_geometry(G,E,gamma,q)
    L,pivots,solve_work = solve_batch("S_three_rhs",S,R,allow_incompatible=True)
    if L is None:
        incompatible_result(A,S,R,K,F,B,T,solve_work)
    else:
        compatible_result(A,L,pivots,ell,Uold,old_energy,K,F,P,q,B,T,R)
    need(TRACE["solver_calls_attempted"] == 7 and
         TRACE["solver_calls_returned"]+TRACE["solver_calls_incompatible"] == 7,
         "FINAL_SOLVER_COUNTS")
    STATE["new_equalities"] = {"old_columns":44,"added_exposed_columns":32,
      "heads":SPEC.ROW_IDS,"target":"exact T=P F","box_slack":0,
      "new_model_observations":0,"installed_candidate":False,"f32_rounding":False,
      "separate_from_pairwise_fixed_oldY_displacement_contract":True}

class ExactJSON(json.JSONEncoder):
    def default(self,value):
        if type(value) is Fraction:
            return {"numerator_hex":format(value.numerator,"x"),
                    "denominator_hex":format(value.denominator,"x")}
        return super().default(value)

def write_json(directory,name,value):
    need(name in OUTPUT_CAPS and name not in TRACE["output_writes"], "OUTPUT_NAME_ONCE")
    cap = OUTPUT_CAPS[name]
    record = {"attempted":1,"write_calls_attempted":0,"write_calls_returned":0,
              "bytes_returned":0,"closed":False,"completed":False}
    TRACE["output_writes"][name] = record
    path = os.path.join(directory,name)
    fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
    OWNED.add(fd)
    hasher = hashlib.sha256()
    def flush(raw):
        need(record["bytes_returned"]+len(raw) <= cap, "OUTPUT_BYTE_CAP")
        cursor = 0
        while cursor < len(raw):
            record["write_calls_attempted"] += 1
            count = os.write(fd,raw[cursor:])
            record["write_calls_returned"] += 1
            need(count > 0, "ZERO_WRITE")
            hasher.update(raw[cursor:cursor+count])
            record["bytes_returned"] += count
            cursor += count
    pending = bytearray()
    encoder = ExactJSON(sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
    try:
        for text in encoder.iterencode(value):
            raw = text.encode("ascii")
            need(len(raw) <= 65536, "JSON_CHUNK_CAP")
            pending.extend(raw)
            if len(pending) >= 65536:
                flush(bytes(pending))
                pending.clear()
        pending.extend(b"\n")
        flush(bytes(pending))
    finally:
        try:
            os.close(fd)
            record["closed"] = True
        finally:
            OWNED.discard(fd)
    record["sha256"] = hasher.hexdigest()
    record["completed"] = True
    return {"bytes":record["bytes_returned"],"sha256":record["sha256"]}

def limits():
    observed = {}
    for label,which,wanted in (
      ("cpu",resource.RLIMIT_CPU,(450,460)),
      ("address_space",resource.RLIMIT_AS,(536870912,536870912)),
      ("file_size",resource.RLIMIT_FSIZE,(25165824,25165824)),
      ("open_files",resource.RLIMIT_NOFILE,(32,32)),
      ("core",resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(which,wanted)
        actual = resource.getrlimit(which)
        need(actual == wanted,"RLIMIT_READBACK")
        observed[label] = list(actual)
    affinity = os.sched_getaffinity(0)
    need(affinity,"EMPTY_AFFINITY")
    os.sched_setaffinity(0,{min(affinity)})
    observed["affinity"] = sorted(os.sched_getaffinity(0))
    need(len(observed["affinity"]) == 1,"AFFINITY_READBACK")
    current = os.getpriority(os.PRIO_PROCESS,0)
    if current < 15:
        os.nice(15-current)
    observed["nice"] = os.getpriority(os.PRIO_PROCESS,0)
    need(observed["nice"] >= 15,"NICE_READBACK")
    def expired(unused_signum,unused_frame):
        raise RuntimeError("INTERNAL_WALL_CAP")
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(480)
    observed["alarm_seconds"] = 480
    TRACE["limits"] = observed

def source_after(root,self_name,self_pin):
    expected = dict(DEPENDENCIES)
    expected[self_name] = self_pin
    TRACE["source_after"] = {}
    for name,p in expected.items():
        unused,observed = read_file(os.path.join(root,name),p,65536)
        TRACE["source_after"][name] = observed
    need(TRACE["source_before"] == TRACE["source_after"],"SOURCE_AFTER_MISMATCH")

def finish_open_phases():
    for name,record in TRACE["phases"].items():
        if record["status"] == "entered":
            record.update(status="failed", error={"stage":name,"code":"OUTER_FAILURE"})

def main(argv):
    started_wall,started_cpu = time.monotonic(),time.process_time()
    directory = None
    root = self_name = self_pin = None
    exit_code = 1
    try:
        need(len(argv) == 4 and re.fullmatch(r"[0-9a-f]{64}",argv[3]) is not None,
             "ARGV_ARCHIVE_NEW_OUTPUT_SELF_SHA")
        need(sys.flags.isolated == 1 and sys.flags.no_site == 1 and
             sys.dont_write_bytecode is True and sys.version_info >= (3,11) and
             sys.platform == "linux", "ISOLATED_STDLIB")
        TRACE["runtime"] = {"python":sys.version,"implementation":sys.implementation.name,
          "platform":sys.platform,"byteorder":sys.byteorder,"isolated":sys.flags.isolated,
          "no_site":sys.flags.no_site,"dont_write_bytecode":sys.dont_write_bytecode}
        limits()
        root = os.path.dirname(os.path.abspath(argv[0]))
        self_name = os.path.basename(argv[0])
        need(self_name == "run_schur_extension.py","ENTRY_FILENAME")
        self_raw,self_observed = read_file(os.path.join(root,self_name),(None,argv[3]),65536)
        self_pin = (len(self_raw),argv[3])
        TRACE["source_before"] = {self_name:self_observed}
        load_modules(root)
        requested_directory = os.path.abspath(argv[2])
        os.mkdir(requested_directory,0o700)
        directory = requested_directory
        intent = {"schema":"pft.incremental-schur.intent.v1",
          "source":TRACE["source_before"],"archive":identity_from_pin(ARCHIVE),
          "once":True,"solver_batches":[6,6,6,6,6,2,3],
          "matrix_sizes":[44,44,44,44,44,44,32],"global_work_cap":GLOBAL_WORK_CAP,
          "unchanged_per_work_cap":C.WORK_CAP,"unchanged_fraction_bit_cap":C.BIT_CAP,
          "limits":TRACE["limits"],"output_caps":OUTPUT_CAPS,
          "old_target_contract":"fixed original D; oldY is not a feasible equality baseline",
          "new_target_contract":"32 exposed columns, exact parent scores T=P F",
          "model_npz_checkpoint_calls":0}
        write_json(directory,"INTENT.json",intent)
        TRACE["stage"] = "archive_read"
        archive,observed = read_file(argv[1],ARCHIVE,ARCHIVE[0])
        TRACE["archive_identity"] = observed
        v,witness = archive_members(archive)
        compute(v,witness)
        exit_code = 0
    except BaseException as error:
        TRACE["errors"].append(error_record(TRACE["stage"],error))
        finish_open_phases()
        STATE["status"] = "failed"
    finally:
        if root is not None and self_pin is not None:
            try:
                source_after(root,self_name,self_pin)
            except BaseException as error:
                TRACE["errors"].append(error_record("source_after",error))
                exit_code = 1
        for fd in tuple(OWNED):
            try:
                os.close(fd)
                OWNED.discard(fd)
            except OSError as error:
                TRACE["errors"].append(error_record("descriptor_cleanup",error))
                exit_code = 1
    if TRACE["errors"]:
        exit_code = 1
        STATE["status"] = "failed"
    TRACE["status"] = STATE["status"]
    TRACE["compute_cutoff"] = {"wall_seconds":time.monotonic()-started_wall,
      "cpu_seconds":time.process_time()-started_cpu,
      "maxrss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
      "includes":"main entry through source-after and compute cleanup",
      "excludes":"interpreter startup and following final JSON writes/flush/exit"}
    files = {}
    if directory is not None:
        for name,value in (("SCHUR_WITNESS.private.json",STATE),):
            try:
                files[name] = write_json(directory,name,value)
            except BaseException as error:
                TRACE["errors"].append(error_record("write_"+name,error))
                exit_code = 1
        TRACE["status"] = STATE["status"] if exit_code == 0 else "failed"
        try:
            # Snapshot only the output bookkeeping to avoid a self-mutating JSON iteration.
            snapshot = dict(TRACE,output_writes={k:dict(v) for k,v in TRACE["output_writes"].items()})
            files["SCHUR_TRACE.json"] = write_json(directory,"SCHUR_TRACE.json",snapshot)
        except BaseException as error:
            TRACE["errors"].append(error_record("write_trace",error))
            exit_code = 1
        summary = {"schema":"pft.incremental-schur.summary.v1",
          "status":STATE["status"] if exit_code == 0 else "failed",
          "compatible":STATE.get("compatible") if exit_code == 0 else None,
          "schur_rank":STATE.get("schur_rank"),"joint_rank":STATE.get("joint_rank"),
          "minimum_half_energy":STATE.get("minimum_half_energy"),
          "additional_half_energy":STATE.get("additional_half_energy"),
          "files":files,"errors":list(TRACE["errors"]),"io":dict(IO),
          "solver_calls_attempted":TRACE["solver_calls_attempted"],
          "solver_calls_returned":TRACE["solver_calls_returned"],
          "solver_calls_incompatible":TRACE["solver_calls_incompatible"],
          "global_work_attempted":TRACE["global_work_attempted"],
          "global_work_returned":TRACE["global_work_returned"],
          "global_work_validated":TRACE["global_work_validated"],
          "compute_cutoff":TRACE["compute_cutoff"],
          "all_output_writes_before_summary":{k:dict(v) for k,v in TRACE["output_writes"].items()},
          "final_exit0_and_complete_artifacts_required":True,
          "no_fresh_holdout_or_native_or_generalization_claim":True}
        try:
            files["SCHUR_SUMMARY.json"] = write_json(directory,"SCHUR_SUMMARY.json",summary)
        except BaseException as error:
            TRACE["errors"].append(error_record("write_summary",error))
            exit_code = 1
    final = {"schema":"pft.incremental-schur.final.v1",
      "status":STATE["status"] if exit_code == 0 else "failed",
      "files":files,"errors":TRACE["errors"],"exit_code_requested":exit_code,
      "cost":"external wait4 required for complete process; no other process is started"}
    try:
        raw = canonical(final)
        need(len(raw) <= 65536,"STDOUT_CAP")
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    except BaseException:
        return 1
    signal.alarm(0)
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

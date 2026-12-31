"""Independent float.as_integer_ratio and tiny Fraction storage-gap qualification."""
from fractions import Fraction as F
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import random
import resource
import struct
import sys
import time
import traceback
import numpy as np

ROOT = Path(__file__).parent.resolve()
AUTHOR = ROOT/"author"
EXPECTED_CORE = "a48eb074824f36d172168d4c68495e4301fff809410f3c4560650e8f40cd0f5b"
EXPECTED_TEST = "96058cbc84eba66a4e91c1853f86a22466cb9fe4b9ab5aba35ebbf7c38b1c814"
SOURCES = [AUTHOR/"storage_gap.py", AUTHOR/"test_storage_gap.py",
           AUTHOR/"SYNTHETIC_CONTROLS_V1.json", Path(__file__).resolve()]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fraction(value):
    numerator, denominator = float(value).as_integer_ratio()
    return F(numerator, denominator)


def sumsq(values):
    return sum((x*x for x in values), F(0))


def decoder_control(core, width, ledger):
    p, ebits, fmt = (23, 8, "<f") if width == 32 else (52, 11, "<d")
    maximum = (1 << ebits)-1
    mantissas = [0, 1, 2, (1 << (p-1))-1, 1 << (p-1),
                 (1 << p)-2, (1 << p)-1, int("55"*8, 16) & ((1 << p)-1)]
    assert len(set(mantissas)) == 8
    trace = {}
    ctx = core._Context(trace)
    ledger.update(width=width, finite_exponents=maximum, mantissas=mantissas,
                  signs=2, finite_planned=maximum*16, finite_attempted=0,
                  finite_matched=0, nonfinite_planned=16,
                  nonfinite_attempted=0, nonfinite_rejected=0,
                  inf_rejected=0, nan_rejected=0, source_work=ctx.work)
    decode = ctx.f32_units if width == 32 else ctx.f64
    for exponent in range(maximum):
        for mantissa in mantissas:
            for sign in range(2):
                word = (sign << (width-1)) | (exponent << p) | mantissa
                ledger["finite_attempted"] += 1
                actual = decode(word)
                value = struct.unpack(fmt, word.to_bytes(width//8, "little"))[0]
                numerator, denominator = value.as_integer_ratio()
                assert int.from_bytes(struct.pack(fmt, value), "little") == word
                if width == 32:
                    expected = F(numerator, denominator)*(1 << 149)
                    assert expected.denominator == 1
                    assert actual == expected.numerator
                else:
                    assert actual[0] == numerator
                    assert (1 << actual[1]) == denominator
                ledger["finite_matched"] += 1
    for mantissa in mantissas:
        for sign in range(2):
            word = (sign << (width-1)) | (maximum << p) | mantissa
            ledger["nonfinite_attempted"] += 1
            value = struct.unpack(fmt, word.to_bytes(width//8, "little"))[0]
            assert not math.isfinite(value)
            try:
                value.as_integer_ratio()
            except (OverflowError, ValueError):
                pass
            else:
                raise AssertionError("Python oracle accepted a nonfinite value")
            try:
                decode(word)
            except ValueError as exc:
                assert "nonfinite binary"+str(width) in str(exc)
            else:
                raise AssertionError("storage-gap decoder accepted a nonfinite value")
            ledger["nonfinite_rejected"] += 1
            ledger["inf_rejected" if mantissa == 0 else "nan_rejected"] += 1
    prefix = "f32" if width == 32 else "f64"
    assert ctx.work[prefix+"_values_attempted"] == ledger["finite_planned"]+16
    assert ctx.work[prefix+"_values_decoded"] == ledger["finite_planned"]


def make_views(data, layout):
    carriers = {}
    for name, array in list(data.items()):
        if not isinstance(array, np.ndarray):
            continue
        if layout == "fortran_transpose_view" and array.ndim == 2:
            carrier = np.array(array.T, order="C", copy=True)
            view = carrier.T
        elif layout == "positive_stride_2":
            carrier = np.full(tuple(2*s for s in array.shape), 123, dtype=array.dtype)
            view = carrier[tuple(slice(None, None, 2) for _ in array.shape)]
            view[...] = array
        elif layout == "negative_stride":
            reverse = tuple(slice(None, None, -1) for _ in array.shape)
            carrier = np.array(array[reverse], order="C", copy=True)
            view = carrier[reverse]
        else:
            carrier = np.array(array, order="C", copy=True)
            view = carrier.view()
        view.setflags(write=False)
        data[name] = view
        carriers[name] = carrier
    return carriers


def tiny_case(index):
    seed = 971240+index*104729
    rng = random.Random(seed)
    d = 1+index % 7
    m = 1+(3*index) % d
    n = index % 5
    rows = np.array(sorted(rng.sample(range(d), m)), dtype="<i8")
    def draw():
        return math.ldexp(float(rng.randint(-23, 23)), rng.randrange(-9, 4)) + rng.choice(
            [0., float(F(1,10)), float(F(1,3))])
    def array(shape, dtype):
        count = math.prod(shape)
        return np.array([draw() for _ in range(count)], dtype=dtype).reshape(shape)
    u_values = [1., .75, .625, .5, float(F(1,3)), float(F(2,7)),
                float(np.nextafter(1., 0.)), 2.**-8]
    data = dict(a0=array((d,), "<f8"), a1=array((d,), "<f8"),
                v=array((d,), "<f8"), w=array((m,), "<f8"),
                C=np.array([6.+.05*draw() for _ in range(n*m)], dtype="<f8").reshape(n,m),
                D=np.array([.125*draw() for _ in range(n*m)], dtype="<f8").reshape(n,m),
                u=u_values[index % 8], old_w1=array((d,d), "<f4"),
                old_w3=array((d,), "<f4"), rows=rows)
    if index % 2:
        data["u"] = np.float64(data["u"])
    if m > 1 and index % 3 == 0:
        data["w"][0] = 0.
    if not np.any(data["w"]):
        data["w"][-1] = .125
    data["new_w1"] = data["old_w1"].copy()
    data["new_w3"] = data["old_w3"].copy()
    for row in rows:
        data["new_w1"][row] = array((d,), "<f4")
        data["new_w3"][row] = np.float32(draw())
    unselected = sorted(set(range(d))-set(map(int, rows)))
    outside_mode = "no_unselected_rows"
    if unselected:
        row = unselected[0]
        if index % 3 == 1:
            data["old_w1"][row,0] = .5
            data["new_w1"][row,0] = .75
            data["old_w3"][row] = -.5
            data["new_w3"][row] = -.625
            outside_mode = "nonzero_numeric_changes"
        elif index % 3 == 2:
            data["old_w1"][row,0] = np.float32(0.)
            data["new_w1"][row,0] = np.float32(-0.)
            data["old_w3"][row] = np.float32(0.)
            data["new_w3"][row] = np.float32(-0.)
            outside_mode = "signed_zero_only_changes"
        else:
            outside_mode = "unchanged"
    if index == 0:
        tiny = np.array([1], dtype="<u4").view("<f4")[0]
        data["old_w1"][0,0] = 0.; data["new_w1"][0,0] = tiny
        data["old_w3"][0] = 0.; data["new_w3"][0] = tiny
    if index == 14:
        largest = np.finfo(np.float32).max
        data["old_w1"][0,0] = largest; data["new_w1"][0,0] = -largest
        data["old_w3"][0] = largest; data["new_w3"][0] = -largest
    layout = ["c_view", "fortran_transpose_view", "positive_stride_2", "negative_stride"][index % 4]
    carriers = make_views(data, layout)
    return data, carriers, dict(case=index, seed=seed, dimension=d, selected=m,
                               constraints=n, layout=layout, unselected_mode=outside_mode)


def direct_oracle(data):
    d = data["a0"].size
    selected = list(map(int, data["rows"]))
    selected_set = set(selected)
    u = fraction(data["u"])
    a = [fraction(x)+u*fraction(y) for x,y in zip(data["a0"], data["a1"])]
    v = [fraction(x) for x in data["v"]]
    w = [fraction(x) for x in data["w"]]
    k = [max([F(0)]+[F(6)-fraction(data["C"][i,j])-u*fraction(data["D"][i,j])
                       for i in range(data["C"].shape[0])]) for j in range(len(selected))]
    ideal_body = [[F(0) for _ in range(d)] for _ in range(d)]
    ideal_head = [F(0) for _ in range(d)]
    for j,row in enumerate(selected):
        ideal_body[row] = [x*w[j]+y*k[j] for x,y in zip(a,v)]
        ideal_head[row] = (1/u-1)*w[j]
    stored_body = [[fraction(data["new_w1"][r,i])-fraction(data["old_w1"][r,i])
                    for i in range(d)] for r in range(d)]
    stored_head = [fraction(x)-fraction(y) for x,y in zip(data["new_w3"],data["old_w3"])]
    flatten = lambda matrix: [x for row in matrix for x in row]
    expected = {}
    for name,stored,ideal in [("body",flatten(stored_body),flatten(ideal_body)),
                               ("head",stored_head,ideal_head)]:
        expected[name] = dict(stored_update_sq=sumsq(stored), ideal_update_sq=sumsq(ideal),
                             storage_gap_sq=sumsq([x-y for x,y in zip(stored,ideal)]))
    expected["total"] = {key:expected["body"][key]+expected["head"][key]
                         for key in expected["body"]}
    unselected = [r for r in range(d) if r not in selected_set]
    expected["body"]["unselected_update_sq"] = sumsq(
        [stored_body[r][i] for r in unselected for i in range(d)])
    expected["head"]["unselected_update_sq"] = sumsq([stored_head[r] for r in unselected])
    expected["body"]["unselected_bitwise_unchanged"] = all(
        data["old_w1"][r,i].tobytes() == data["new_w1"][r,i].tobytes()
        for r in unselected for i in range(d))
    expected["head"]["unselected_bitwise_unchanged"] = all(
        data["old_w3"][r].tobytes() == data["new_w3"][r].tobytes() for r in unselected)
    common = u.numerator*math.lcm(1 << 149, *(x.denominator for x in w))
    assert all((x*common).denominator == 1 for x in stored_head+ideal_head)
    exact_errors = [(x-y)*common for x,y in zip(stored_head,ideal_head)]
    assert all(x.denominator == 1 for x in exact_errors)
    assert sumsq(exact_errors)/(common*common) == expected["head"]["storage_gap_sq"]
    expected["head"]["common_denominator"] = common
    return expected


def matrix_control(core, index, ledger):
    row = dict(case=index, completed=False)
    ledger.append(row)
    data, carriers, identity = tiny_case(index)
    row.update(identity)
    before = {key:hashlib.sha256(value.tobytes(order="A")).hexdigest()
              for key,value in carriers.items()}
    expected = direct_oracle(data)
    trace = {}
    row["source_trace"] = trace
    row["source_audit_attempted"] = True
    got = core.audit_storage_gap(**data, expected_proxy_sq=expected["total"]["ideal_update_sq"], trace=trace)
    for block,values in expected.items():
        for key,value in values.items():
            assert got[block][key] == value, (index,block,key)
    assert trace["status"] == "completed" and trace["completed"]
    assert got["work"] == trace["work"]
    assert got["expected_proxy_checked"] and not got["other_parameters_bound_unchanged_here"]
    assert not got["stored_F32_global_optimality_claimed"]
    d,m,n = identity["dimension"], identity["selected"], identity["constraints"]
    expected_work = dict(arrays_validated=11, f64_values_decoded=1+3*d+m+2*n*m,
                         f32_values_decoded=2*(d*d+d), body_entries_attempted=d*d,
                         body_entries_completed=d*d, selected_body_entries=m*d,
                         head_entries_attempted=d, head_entries_completed=d,
                         selected_head_entries=m, constraint_lines_attempted=n*m,
                         constraint_lines_completed=n*m, sqrt_intervals_completed=3)
    for key,value in expected_work.items():
        assert got["work"][key] == value, (index,key)
    for field,key in [("stored_norm_interval","stored_update_sq"),
                      ("ideal_norm_interval","ideal_update_sq"),
                      ("gap_norm_interval","storage_gap_sq")]:
        lo,hi = got["bounds"][field]
        assert F(0) <= lo <= hi and lo*lo <= expected["total"][key] <= hi*hi
        assert hi-lo <= F(1,1 << 96)
    total,bounds = expected["total"],got["bounds"]
    signed = total["stored_update_sq"]-total["ideal_update_sq"]
    assert bounds["signed_energy_difference"] == signed
    assert abs(signed) <= bounds["absolute_energy_difference_upper"]
    lo,hi = bounds["stored_energy_interval_from_ideal_and_gap"]
    assert lo <= total["stored_update_sq"] <= hi
    assert bounds["norm_distance_upper"] == bounds["gap_norm_interval"][1]
    assert bounds["reverse_triangle_and_cauchy_checked"]
    if identity["unselected_mode"] == "nonzero_numeric_changes":
        assert expected["body"]["unselected_update_sq"] > 0
        assert expected["head"]["unselected_update_sq"] > 0
    if identity["unselected_mode"] == "signed_zero_only_changes":
        assert expected["body"]["unselected_update_sq"] == 0
        assert expected["head"]["unselected_update_sq"] == 0
        assert not expected["body"]["unselected_bitwise_unchanged"]
        assert not expected["head"]["unselected_bitwise_unchanged"]
    after = {key:hashlib.sha256(value.tobytes(order="A")).hexdigest()
             for key,value in carriers.items()}
    assert before == after and all(not x.flags.writeable for x in data.values() if isinstance(x,np.ndarray))
    row.update(completed=True, input_carrier_bytes_unchanged=True, readonly_views_preserved=True,
               common_head_denominator_bits=got["head"]["common_denominator"].bit_length(),
               actual_f_order_body=bool(data["old_w1"].flags.f_contiguous and not data["old_w1"].flags.c_contiguous),
               actual_negative_body_stride=any(s<0 for s in data["old_w1"].strides),
               actual_noncontiguous_body=not data["old_w1"].flags.c_contiguous)
    json.dumps(trace,allow_nan=False)


def main():
    start,cpu = time.perf_counter(),time.process_time()
    before = {str(p.relative_to(ROOT)):sha(p) for p in SOURCES}
    report = dict(schema="hepta.storage-gap.independent-as-integer-ratio.v1",
                  status="failed", source_before=before, byteorder=sys.byteorder,
                  python=sys.version.split()[0], numpy=np.__version__, decoder_controls={},
                  matrix_controls=[], actual_private_npz_reads=0, actual_candidate_constructions=0,
                  actual_storage_gap_audits=0, native_forwards=0, packet_decodes=0)
    try:
        if not __debug__:
            raise RuntimeError("Independent oracle requires Python assertions enabled")
        assert sys.byteorder == "little", "Qualification is restricted to little-endian native NumPy views"
        assert sha(AUTHOR/"storage_gap.py") == EXPECTED_CORE
        assert sha(AUTHOR/"test_storage_gap.py") == EXPECTED_TEST
        prior = json.loads((AUTHOR/"SYNTHETIC_CONTROLS_V1.json").read_text())
        assert prior["status"] == "PASS" and prior["sources_unchanged"] and prior["exit_code"] == 0
        assert prior["source_after"]["storage_gap.py"]["sha256"] == EXPECTED_CORE
        spec = importlib.util.spec_from_file_location("qualified_storage_gap", AUTHOR/"storage_gap.py")
        core = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(core)
        for width in [32,64]:
            ledger = {}
            report["decoder_controls"][str(width)] = ledger
            decoder_control(core,width,ledger)
        for index in range(16):
            matrix_control(core,index,report["matrix_controls"])
        report["status"] = "PASS"
    except BaseException as exc:
        report["error"] = dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    after = {str(p.relative_to(ROOT)):sha(p) for p in SOURCES}
    report.update(source_after=after,sources_unchanged=before==after,
                  synthetic_matrix_audits_attempted=sum(bool(r.get("source_audit_attempted")) for r in report["matrix_controls"]),
                  synthetic_matrix_audits_completed=sum(bool(r.get("completed")) for r in report["matrix_controls"]),
                  wall_seconds_after_import=time.perf_counter()-start,
                  cpu_seconds_after_import=time.process_time()-cpu,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  scope="Independent Python float.as_integer_ratio oracle, representative exhaustive exponents, and 16 direct Fraction tiny matrices. Author test oracle never imported or called; no actual inputs or candidate.")
    if before != after:
        report["status"] = "failed"
    print(json.dumps(report,indent=2,allow_nan=False))
    return report["status"] == "PASS"


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)

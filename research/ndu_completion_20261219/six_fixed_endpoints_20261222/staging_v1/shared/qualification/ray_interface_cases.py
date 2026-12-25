"""Twelve hand-derived ray-admission format boundaries; synthetic bytes, no physical inputs."""
import io
import struct
import zipfile
from exact_cost import need
from ray_training_arrays import TrainingReads, LAYOUTS
from ray_inputs import CAPS, closed_ray
from ray_saved_pairs import expected_files

CASES = (
    "exact_training_widen_subnormal_and_signed_zero", "wrong_training_dtype_rejected",
    "wrong_training_shape_rejected", "nonfinite_training_word_rejected",
    "duplicate_NPZ_member_rejected", "masked_nonzero_observation_rejected",
    "duplicate_training_identifier_rejected", "complete_ray_H_projection",
    "boolean_ray_exit_rejected", "other_profile_H_rejected",
    "three_no_CE_training_inventory", "three_CE_training_inventory",
)


def npy(payload, descr, shape):
    header = repr(dict(descr=descr, fortran_order=False, shape=shape)).encode("ascii")
    header += b" " * ((64-(10+len(header)+1)%64)%64) + b"\n"
    return b"\x93NUMPY\x01\x00" + len(header).to_bytes(2,"little") + header + payload


def archive(kind, stats):
    need(stats["fixture_archives_created"] < 7, "seven_fixed_synthetic_archives")
    public = bytearray(512*128*4)
    struct.pack_into("<I",public,0,1)
    struct.pack_into("<I",public,4,0x80000000)
    struct.pack_into("<I",public,64*4,0x3f800000)
    target = bytearray(struct.pack("<I",0x3f000000)*(512*64))
    labels = struct.pack("<512q",*(i%10 for i in range(512)))
    ids = list(range(1000,1512))
    if kind == "nonfinite":
        struct.pack_into("<I",target,0,0x7fc00000)
    elif kind == "mask":
        struct.pack_into("<I",public,64*4,0)
    elif kind == "ids":
        ids[1] = ids[0]
    values = {"x.npy":bytes(public), "target.npy":bytes(target),
              "label.npy":labels, "id.npy":struct.pack("<512q",*ids)}
    destination = io.BytesIO()
    with zipfile.ZipFile(destination,"w",compression=zipfile.ZIP_STORED) as out:
        for name,(descr,shape) in LAYOUTS.items():
            if name == "x.npy" and kind == "dtype":
                descr = "<f8"
            if name == "x.npy" and kind == "shape":
                shape = (256,256)
            out.writestr(name,npy(values[name],descr,shape))
        if kind == "duplicate":
            out.writestr("q.npy",npy(b"", "<f4",(0,)))
    raw = destination.getvalue()
    if kind == "duplicate":
        need(raw.count(b"q.npy") == 2, "one_fixed_filename_pair")
        raw = raw.replace(b"q.npy",b"x.npy")
    need(len(raw) <= 410000, "fixed_fixture_archive_extent")
    stats["fixture_archives_created"] += 1
    stats["fixture_archive_bytes"] += len(raw)
    need(stats["fixture_archive_bytes"] <= 7*410000, "finite_fixture_archive_total")
    return raw


def h_fixture():
    expected = dict(job_id="finite-fixture",request_digest="0"*64)
    status = dict(job_id=expected["job_id"],exit_code=0,state="succeeded",
        output_complete=True,output_durable=True,terminal_publication_confirmed=True,
        cancelled=False,timed_out=False,automatic_retry=False,
        log_synced=dict(stdout=True,stderr=True),log_truncated=dict(stdout=False,stderr=False),
        log_errors=dict(stdout=None,stderr=None),
        log_bytes=dict(stdout=dict(seen=1,stored=1),stderr=dict(seen=0,stored=0)))
    dispatch = dict(start_response=dict(job=dict(id=expected["job_id"],
        request_digest=expected["request_digest"],host="rog")),
        request=dict(host="rog",args=["run_ray.py","old","AUTH","sha"]))
    return status,dispatch,expected


def execute(root, checkpoint, outcomes, stats):
    need(stats == {} and outcomes == [], "fresh_twelve_case_progress")
    stats.update(attempts={},returned={},completed_cases=0,checkpoint_calls=0,
        fixture_archives_created=0,fixture_archive_bytes=0,training_reports=[],
        total_widen_attempts=0,total_widen_returns=0)
    def point():
        stats["checkpoint_calls"] += 1
        checkpoint()
    def call(kind, action):
        point()
        stats["attempts"][kind] = stats["attempts"].get(kind,0)+1
        need(stats["attempts"][kind] <= 16, "per_kind_fixed_interface_cap")
        value = action()
        stats["returned"][kind] = stats["returned"].get(kind,0)+1
        point()
        return value
    def decode(kind):
        raw = archive(kind,stats)
        reads = TrainingReads(point,CAPS)
        try:
            values = reads.training_arrays(raw)
            reads.require_closed()
            return values
        finally:
            report = reads.report()
            stats["training_reports"].append(report)
            stats["total_widen_attempts"] += report["training_conversion"]["widen_attempts"]
            stats["total_widen_returns"] += report["training_conversion"]["widen_returns"]
            need(stats["total_widen_attempts"] <= 7*98304, "bounded_fixture_widen_attempts")
            need(report["cleanup_failures"] == []
                 and all(v["outstanding_bytes"] == 0 for v in report["byte_reservations"].values()),
                 "synthetic_archive_all_streams_closed_and_reservations_released")
    errors = {
        1:("dtype","training_NPY_exact_layout"),
        2:("shape","training_NPY_exact_layout"),
        3:("nonfinite","finite_original_F32"),
        4:("duplicate","exact_NPZ_inventory_no_duplicates"),
        5:("mask","original_training_observation_and_target_range_no_new_normalization"),
        6:("ids","training_ids_and_labels"),
    }
    for ordinal,name in enumerate(CASES):
        point()
        row = dict(name=name,passed=False,failure=None,expected_error=None,rejection=None)
        outcomes.append(row)
        try:
            if ordinal == 0:
                values,ids,row_hashes = call("training_decode",lambda:decode("valid"))
                expected_x = bytearray(512*128*8)
                struct.pack_into("<Q",expected_x,0,0x36a0000000000000)
                struct.pack_into("<Q",expected_x,8,0x8000000000000000)
                struct.pack_into("<Q",expected_x,64*8,0x3ff0000000000000)
                expected_target = struct.pack("<Q",0x3fe0000000000000)*(512*64)
                need(values["x.npy"] == bytes(expected_x) and values["target.npy"] == expected_target
                     and values["labels.npy"] == struct.pack("<512q",*(i%10 for i in range(512)))
                     and ids == list(range(1000,1512)) and len(row_hashes) == 512,
                     "independent_exact_binary32_binary64_words")
                t = stats["training_reports"][-1]["training_conversion"]
                need(t["widen_attempts"] == t["widen_returns"] == t["float32_roundtrip_checks"] == 98304
                     and t["header_parse_returns"] == 4 and t["row_checks_returned"] == 512,
                     "complete_exact_conversion_accounting")
            elif ordinal in errors:
                kind,wanted = errors[ordinal]
                row["expected_error"] = wanted
                try:
                    call("training_decode",lambda:decode(kind))
                except ValueError as error:
                    row["rejection"] = dict(type=type(error).__name__,message=str(error))
                    need(str(error) == wanted,"designated_training_rejection_only")
                else:
                    raise ValueError("missing_designated_training_rejection")
            elif 7 <= ordinal <= 9:
                status,dispatch,expected = h_fixture()
                if ordinal == 8:
                    status["exit_code"] = True
                profile = "sharp_quarter" if ordinal == 9 else "old"
                if ordinal == 7:
                    call("ray_H",lambda:closed_ray(status,dispatch,expected,profile))
                else:
                    row["expected_error"] = "same_completed_actual_ray_H_and_fixed_profile"
                    try:
                        call("ray_H",lambda:closed_ray(status,dispatch,expected,profile))
                    except ValueError as error:
                        row["rejection"] = dict(type=type(error).__name__,message=str(error))
                        need(str(error) == row["expected_error"],"designated_H_rejection_only")
                    else:
                        raise ValueError("missing_designated_H_rejection")
            else:
                enabled = ordinal == 11
                trials = [dict(seed=s,k=0,summary=dict(CE_evaluation_status=
                    "evaluated" if enabled else "not_evaluated")) for s in (7103,8207,9301)]
                names = call("inventory",lambda:expected_files(trials))
                need(len(names) == (181 if enabled else 133)
                     and sum(n.endswith("ROBUST_DECISION.json") for n in names) == 3
                     and sum("/CE_TRACE_" in n for n in names) == (48 if enabled else 0),
                     "full_saved_inventory_independent_count")
            row["passed"] = True
            stats["completed_cases"] += 1
        except BaseException as error:
            row["failure"] = dict(type=type(error).__name__,message=str(error))
            raise
    need(len(outcomes) == stats["completed_cases"] == 12
         and stats["fixture_archives_created"] == 7
         and stats["attempts"] == dict(training_decode=7,ray_H=3,inventory=2)
         and stats["returned"] == dict(training_decode=1,ray_H=1,inventory=2),
         "all_twelve_finite_expected_oracles_and_attempts")
    point()

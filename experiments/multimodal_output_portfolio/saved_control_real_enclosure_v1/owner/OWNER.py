"""One private deployment, supervised child and fixed complete archive."""
from contextlib import contextmanager
import base64
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tarfile
import time
import zlib

CFG = json.loads('{"archive_cap":25165824,"archive_decoded_cap":33554432,"archive_members":["result/M0_asymmetric_initial.enclosure.json","result/M1_four_targets_binding.enclosure.json","result/M2_overshoot_stop.enclosure.json","result/M3_distinct_D_L.enclosure.json","result/AUXILIARY.json","result/INPUT_BINDING.json","result/RESULT.json","logs/child.stdout","logs/child.stderr","logs/LAUNCHER_RESULT.json","inputs/SOURCE_BUNDLE.original.json","inputs/DEPLOYMENT.transport.json","SOURCE_FREEZE.json","inputs/M0_asymmetric_initial.candidate.json","inputs/M1_four_targets_binding.candidate.json","inputs/M2_overshoot_stop.candidate.json","inputs/M3_distinct_D_L.candidate.json","OBSERVATION_TIMEOUT.json"],"artifact_read_caps":{"OBSERVATION_TIMEOUT.json":1048576,"SOURCE_FREEZE.json":2097152,"inputs/DEPLOYMENT.transport.json":2097152,"inputs/M0_asymmetric_initial.candidate.json":2097152,"inputs/M1_four_targets_binding.candidate.json":2097152,"inputs/M2_overshoot_stop.candidate.json":2097152,"inputs/M3_distinct_D_L.candidate.json":2097152,"inputs/SOURCE_BUNDLE.original.json":2097152,"logs/LAUNCHER_RESULT.json":1048576,"logs/child.stderr":1048576,"logs/child.stdout":1048576,"result/AUXILIARY.json":2097152,"result/INPUT_BINDING.json":2097152,"result/M0_asymmetric_initial.enclosure.json":2097152,"result/M1_four_targets_binding.enclosure.json":2097152,"result/M2_overshoot_stop.enclosure.json":2097152,"result/M3_distinct_D_L.enclosure.json":2097152,"result/RESULT.json":2097152},"auxiliary_names":["fraction_add_subtract_multiply","fraction_positive_negative_division","fraction_square_crossing_zero","square_root_integer_inequalities","transcendental_zero_identities","transcendental_analytic_rational_bounds","reject_nonpositive_ratio_denominator","reject_different_work_context","reject_division_containing_zero","reject_negative_square_root","reject_log1p_domain","reject_exponential_argument_cap","reject_dyadic_beyond_input_precision"],"case_names":["M0_asymmetric_initial","M1_four_targets_binding","M2_overshoot_stop","M3_distinct_D_L"],"compressed_pin":{"bytes":256434,"sha256":"f9a89600fb20d1bdc473d18850afe2a014d4efd4b5f3923908baf2abf6e77f27"},"core_bundle_pin":{"bytes":1683244,"sha256":"5357fa35f511d51768802668b154aabdc6cebf0539e4420e2a85b111e91efec0"},"decoded_source_cap":8388608,"deployed_members":["source/enclosure/__init__.py","source/enclosure/arithmetic.py","source/enclosure/transcendental.py","source/enclosure/model.py","source/enclosure/constants.py","source/interval_config.py","source/interval_evidence.py","source/interval_checks.py","source/interval_qualify.py","PROOF.md","METHOD.json","INPUTS.json","CORE_SOURCE_FREEZE.json","inputs/M0_asymmetric_initial.candidate.json","inputs/M1_four_targets_binding.candidate.json","inputs/M2_overshoot_stop.candidate.json","inputs/M3_distinct_D_L.candidate.json","SOURCE_FREEZE.json"],"expected_counts":{"constant_bound_attempts":4,"constant_bound_completed":4,"model_calls":0,"new_control_solves":0,"new_root_searches":0,"root_records_returned":20,"saved_forward_attempts":4,"saved_forward_completed":4,"training_updates":0},"freeze_pin":{"bytes":3811,"sha256":"7e47d9cf97822605906364048c3755fac690374f12b2df4c102d349a2a3e3b59"},"freeze_sha256":"7e47d9cf97822605906364048c3755fac690374f12b2df4c102d349a2a3e3b59","frozen_files":[{"bytes":48,"path":"source/enclosure/__init__.py","sha256":"37f2838e391d5867bbf10c506b91235ff93c070b072ebee858fa4dab155e7554"},{"bytes":5995,"path":"source/enclosure/arithmetic.py","sha256":"4d1f654d78e0cc3200387993a262c4cdc6eb45dbfffc91ce48a303353016103c"},{"bytes":2518,"path":"source/enclosure/transcendental.py","sha256":"a57ad11b9672226e1697a49e2b73d77abdeb6c2e92e2265b8734719d4d886eda"},{"bytes":9756,"path":"source/enclosure/model.py","sha256":"397951c44d27fd1d4386216d06354f88345c4f60c29cc4a0475ca30326a314ed"},{"bytes":2624,"path":"source/enclosure/constants.py","sha256":"44c491013a755d16be06a026047659dd31423a14cb59419b5caaa082f5f9eb77"},{"bytes":2653,"path":"source/interval_config.py","sha256":"dc64b4f2428d0e18542eb02ea2b1604de41da853d25ac47d66703b8f5f8e4d89"},{"bytes":7581,"path":"source/interval_evidence.py","sha256":"55b9f4e310e6905bbd2853ef5eca4a4e445b38461b7dde09874d7390fbaf3e44"},{"bytes":8860,"path":"source/interval_checks.py","sha256":"11fc199a52eeb469c1e55617fc5f3b8f3985c8bdfd84cb78a0be6a39625e89f1"},{"bytes":12647,"path":"source/interval_qualify.py","sha256":"794712f1746857156caae6b3d1613bfef7641cdf876cd9bb09a3e8394b7552bc"},{"bytes":8158,"path":"PROOF.md","sha256":"a1dba16fb6dfeefe11f95180a2460a77c28704678c90e6cabbc4ed98583190fb"},{"bytes":1043,"path":"METHOD.json","sha256":"8a0e1bf6e1ef9044ccd74d4f0090a719b524f393756507f5fbec264a8c09e7e7"},{"bytes":1290,"path":"INPUTS.json","sha256":"c3b77f9fe5bb1c57173cf0720d0aaea5d64b5a91e449ad2bce9641bc04bf53df"},{"bytes":2213,"path":"CORE_SOURCE_FREEZE.json","sha256":"039b5be87dadeb9e311339a2d6c970aa06f33772ad82b5c064f4b61ad7ef8fdb"},{"bytes":621829,"path":"inputs/M0_asymmetric_initial.candidate.json","sha256":"e180568226d4f035065d894a5c4f0e7b405c17684d9d6c02d9bbee1b68e60621"},{"bytes":729453,"path":"inputs/M1_four_targets_binding.candidate.json","sha256":"48a5028b3ed03cb1df9834c30f5761f197000b7a4d94afd1cb22078124e5b67f"},{"bytes":11801,"path":"inputs/M2_overshoot_stop.candidate.json","sha256":"e38678c44a250bb7ba76c1d83fc86ee77e4211968763f7672722e18ae7a620eb"},{"bytes":176100,"path":"inputs/M3_distinct_D_L.candidate.json","sha256":"835f00de44c447c2c818631178ce7888a0766642b3c9f1ca97e4c0947b367c19"}],"input_pins":{"M0_asymmetric_initial":{"bytes":621829,"sha256":"e180568226d4f035065d894a5c4f0e7b405c17684d9d6c02d9bbee1b68e60621"},"M1_four_targets_binding":{"bytes":729453,"sha256":"48a5028b3ed03cb1df9834c30f5761f197000b7a4d94afd1cb22078124e5b67f"},"M2_overshoot_stop":{"bytes":11801,"sha256":"e38678c44a250bb7ba76c1d83fc86ee77e4211968763f7672722e18ae7a620eb"},"M3_distinct_D_L":{"bytes":176100,"sha256":"835f00de44c447c2c818631178ce7888a0766642b3c9f1ca97e4c0947b367c19"}},"launcher":"\\"\\"\\"One isolated child, dependency identity, then one scientific runpy entry.\\"\\"\\"\\nimport json\\nimport os\\nfrom pathlib import Path\\nimport runpy\\nimport sys\\nimport time\\n\\nsource, output, freeze, freeze_sha, profile_file = sys.argv[1:]\\nstarted = time.monotonic()\\nrecord = {\\"schema\\": \\"ndu.saved-control-enclosure-launcher.v1\\", \\"complete\\": False,\\n          \\"first_error\\": None, \\"cleanup_errors\\": [], \\"scientific_runpy_calls\\": 0,\\n          \\"python\\": sys.version, \\"executable\\": sys.executable,\\n          \\"isolated\\": sys.flags.isolated, \\"dont_write_bytecode\\": sys.dont_write_bytecode}\\nstatus = 1\\ntry:\\n    if sys.version_info[:3] != (3, 14, 4) or not sys.flags.isolated or not sys.dont_write_bytecode:\\n        raise RuntimeError(\\"required Python 3.14.4 -I -B profile mismatch\\")\\n    record[\\"stdlib_only\\"], record[\\"third_party_imports\\"] = True, 0\\n    sys.path.insert(0, source)\\n    sys.argv = [\\"interval_qualify\\", \\"--output\\", output,\\n                \\"--source-freeze\\", freeze, \\"--freeze-sha256\\", freeze_sha]\\n    record[\\"scientific_runpy_calls\\"] = 1\\n    record[\\"runpy_started_monotonic\\"] = time.monotonic()\\n    try:\\n        runpy.run_module(\\"interval_qualify\\", run_name=\\"__main__\\", alter_sys=True)\\n        status = 0\\n    except SystemExit as exit_result:\\n        if exit_result.code is None:\\n            status = 0\\n        elif isinstance(exit_result.code, int):\\n            status = exit_result.code\\n        else:\\n            raise RuntimeError(\\"noninteger scientific exit\\") from exit_result\\n    record[\\"complete\\"] = True\\nexcept BaseException as error:\\n    record[\\"first_error\\"] = {\\"type\\": type(error).__name__, \\"message\\": str(error)}\\nfinally:\\n    record[\\"returncode\\"] = status\\n    record[\\"wall_seconds\\"] = time.monotonic()-started\\n    fd, primary = None, None\\n    try:\\n        raw = (json.dumps(record, sort_keys=True, separators=(\\",\\", \\":\\"))+\\"\\\\n\\").encode()\\n        fd = os.open(profile_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\\n        written = 0\\n        while written < len(raw):\\n            count = os.write(fd, raw[written:])\\n            if count <= 0:\\n                raise OSError(\\"launcher short write\\")\\n            written += count\\n        os.fsync(fd)\\n    except BaseException as error:\\n        primary = error\\n        record[\\"cleanup_errors\\"].append({\\"type\\": type(error).__name__, \\"message\\": str(error)})\\n        status = 1\\n    finally:\\n        if fd is not None:\\n            try:\\n                os.close(fd)\\n            except BaseException as error:\\n                record[\\"cleanup_errors\\"].append({\\"type\\": type(error).__name__, \\"message\\": str(error)})\\n                status = 1\\n        if record[\\"cleanup_errors\\"]:\\n            print(json.dumps({\\"launcher_primary\\": record[\\"first_error\\"],\\n                              \\"cleanup_errors\\": record[\\"cleanup_errors\\"]}), file=sys.stderr, flush=True)\\nraise SystemExit(status)\\n","launcher_pin":{"bytes":2843,"sha256":"b3eebff60992563725085121d36cd2b9d46a5bfc6c64f6595adda124ce49a4fb"},"nonnegative_certificate_fields":["gamma_upper_integer","mixed_hessian_upper_integer","control_distance_upper_integer","saved_z_numerical_error_upper_integer","saved_z_optimized_envelope_error_upper_integer"],"optional_members":["OBSERVATION_TIMEOUT.json"],"python":"/usr/bin/python3.14","python_version":"3.14.4","read_cap":402653184,"root":"/home/qian-qi/ndu-saved-control-real-enclosure-282018-v1","schema":"ndu.saved-control.enclosure-owner-cfg.v1","scientific_output_allowlist":["M0_asymmetric_initial.enclosure.json","M1_four_targets_binding.enclosure.json","M2_overshoot_stop.enclosure.json","M3_distinct_D_L.enclosure.json","AUXILIARY.json","INPUT_BINDING.json","RESULT.json"],"scientific_plan":{"auxiliary_groups":13,"checkpoint_scope":"explicit interval/series checkpoints and their integer operands","constant_bound_attempts_at_most":4,"failure_root_scope":"only root_records returned by evaluate_saved are available","fixed_saved_cases":4,"model_calls":0,"new_control_solves":0,"new_root_searches":0,"not_counted_as_checkpoints":"all Python/bigint instructions or I/O bytes","output_files":7,"saved_forward_attempts_at_most":4,"saved_root_centers_at_most":20,"training_updates":0},"source_bundle_pin":{"bytes":1745910,"sha256":"68b454f5359b02ef82df6b700fbb8e59f06ff577897cf997ad6c9db4727912a9"},"source_git_blob":"0e6e54be84514b7046a73884140ed557b58ab2e7","source_member_count":24,"stdin_bytes":342211,"stdin_cap":1048576,"stdin_sha256":"97abd97e6c9dcb12f8b0053ee7465ec9470b4ff4783d727e099c28f43a8a24fb","thread_environment":{"MKL_NUM_THREADS":"1","NUMEXPR_NUM_THREADS":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","PYTHONNOUSERSITE":"1"},"write_cap":67108864}')
START = time.monotonic()
ROOT = Path(CFG["root"])
READ, WRITTEN = 0, 0
CHILD = None
CREATED = False
SCIENTIFIC = {}
STATE = {"schema": "ndu.saved-control.enclosure-owner.v1", "complete": False,
         "capture_complete": False, "scientific_pass": False, "first_error": None,
         "later_errors": [], "cleanup_errors": [], "child_attempts": 0,
         "source_before": [], "source_after": [], "counts": {}, "artifact_rows": [], "writes": []}


def fail(error, phase, cleanup=False):
    row = {"phase": phase, "type": type(error).__name__, "message": str(error)}
    if cleanup:
        STATE["cleanup_errors"].append(row)
    elif STATE["first_error"] is None:
        STATE["first_error"] = row
    else:
        STATE["later_errors"].append(row)


def deadline(seconds):
    if time.monotonic() >= START+seconds:
        raise TimeoutError("original absolute phase deadline "+str(seconds))


def metadata(value):
    return {key: str(getattr(value, "st_"+key)) for key in
            ("dev", "ino", "mode", "uid", "gid", "nlink", "size", "mtime_ns", "ctime_ns")}


@contextmanager
def closing(value, phase):
    primary = None
    try:
        yield value
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            value.close()
        except BaseException as error:
            if primary is None:
                raise
            fail(error, phase, cleanup=True)


def read(path, cap, expected=None, single=True, final=False):
    global READ
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    primary = None
    try:
        first = os.fstat(fd)
        if not stat.S_ISREG(first.st_mode) or (single and first.st_nlink != 1) or first.st_size > cap:
            raise ValueError("bounded regular-file read rejected: "+str(path))
        parts, size = [], 0
        while size < first.st_size:
            deadline(590 if final else 570)
            allowance = min(65536, first.st_size-size, CFG["read_cap"]-READ)
            if allowance <= 0:
                raise RuntimeError("outer aggregate read cap before read")
            part = os.read(fd, allowance)
            READ += len(part)
            if READ > CFG["read_cap"]:
                raise RuntimeError("outer aggregate read cap")
            if not part:
                break
            parts.append(part)
            size += len(part)
            if size > cap:
                raise RuntimeError("outer per-file read cap")
        last = os.fstat(fd)
        if metadata(first) != metadata(last) or size != last.st_size:
            raise RuntimeError("file changed during whole read: "+str(path))
        raw = b"".join(parts)
        observed = {"path": str(path), "bytes": size, "sha256": hashlib.sha256(raw).hexdigest(),
                    "metadata_decimal": metadata(last)}
        if expected is not None and any(observed[k] != expected[k] for k in expected if k != "path"):
            raise RuntimeError("whole-file expected identity mismatch: "+str(path))
        return raw, observed
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as error:
            if primary is None:
                raise
            fail(error, "close:"+str(path), cleanup=True)


class Sink:
    def __init__(self, path, cap):
        self.row = {"path": str(path), "requested_bytes": 0, "written_bytes": 0,
                    "fsync": False, "closed": False, "cap": cap}
        STATE["writes"].append(self.row)
        self.fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)

    def write(self, raw):
        global WRITTEN
        self.row["requested_bytes"] += len(raw)
        if self.row["written_bytes"]+len(raw) > self.row["cap"] or WRITTEN+len(raw) > CFG["write_cap"]:
            raise RuntimeError("outer write cap")
        offset = 0
        while offset < len(raw):
            count = os.write(self.fd, raw[offset:])
            if count <= 0:
                raise OSError("outer nonpositive short write")
            offset += count
            WRITTEN += count
            self.row["written_bytes"] += count
        return len(raw)

    def tell(self):
        return self.row["written_bytes"]

    def flush(self):
        os.fsync(self.fd)
        self.row["fsync"] = True

    def close(self):
        os.close(self.fd)
        self.row["closed"] = True


def write(path, raw, final=False):
    with closing(Sink(path, len(raw)), "close:"+str(path)) as sink:
        sink.write(raw)
        sink.flush()
    return read(path, len(raw), {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}, final=final)[1]


def write_json(path, value, final=False):
    return write(path, (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode(), final=final)


def supervise():
    reported = False
    observation_end = min(START+535, STATE["child_started_monotonic"]+490)
    while True:
        try:
            code = CHILD.poll()
        except BaseException as error:
            fail(error, "child_terminal_unknown")
            # An uncertain child cannot be abandoned. Only the original H600 ends this wait.
            while True:
                time.sleep(.5)
        if code is not None:
            STATE["child_returncode"] = code
            STATE["child_wall_seconds"] = time.monotonic()-STATE["child_started_monotonic"]
            return
        if not reported and time.monotonic() >= observation_end:
            reported = True
            fail(TimeoutError("CHILD_UNFINISHED; original H600 retains process-group supervision"), "observation")
            try:
                write_json(ROOT/"OBSERVATION_TIMEOUT.json", {"first_error": STATE["first_error"],
                           "child_terminal": False, "H_hard_seconds": 600})
            except BaseException as error:
                fail(error, "save_timeout_prefix", cleanup=True)
        time.sleep(.25)


def work_check(row):
    if (type(row.get("operation_calls")) is not int or not 0 <= row["operation_calls"] <= 2000000
            or type(row.get("max_integer_bits")) is not int or not 0 <= row["max_integer_bits"] <= 4096
            or any(type(v) is not int or v < 0 for v in row["by_kind"].values())
            or sum(row["by_kind"].values()) != row["operation_calls"]):
        raise RuntimeError("explicit checkpoint inventory inconsistent")


def case_check(row, name):
    if (row.get("name") != name or row.get("attempted") is not True
            or row.get("complete") is not True or row.get("passed") is not True
            or row.get("stage") != "returned" or row.get("first_error") is not None
            or row.get("input") != CFG["input_pins"][name]
            or row.get("unreturned_core_local_root_records_available") is not False):
        raise RuntimeError("fixed saved case did not complete with a passing enclosure")
    work_check(row["work"])
    forward, certificate = row["forward"], row["certificate"]
    if (len(forward["root_records"]) != 5 or len(forward["control_gradient"]) != 5
            or any(len(v) != 4 for v in forward["control_gradient"])
            or any(forward[k] != 0 for k in ("new_control_solves", "new_root_searches", "model_calls"))
            or certificate["certified_gap_meets_original_observed_threshold"] is not True
            or certificate["all_integer_bounds_have_denominator_power_of_two"] != 160
            or int(certificate["mu_F_positive_lower_integer"]) <= 0
            or any(int(certificate[k]) < 0 for k in CFG["nonnegative_certificate_fields"])
            or certificate["distance_formula"] != "sqrt(Gamma / (2 * mu_F))"
            or certificate["encoder_or_neural_jacobian_error_included"] is not False
            or certificate["alpha_saved_floating_comparison"] is not False):
        raise RuntimeError("fixed real enclosure certificate gate failed")


def auxiliary_check(value):
    groups = value.get("groups", [])
    if (value.get("complete") is not True or value.get("passed") is not True
            or value.get("not_attempted") is not False
            or [r.get("name") for r in groups] != CFG["auxiliary_names"]
            or any(r.get("attempted") is not True or r.get("complete") is not True
                   or r.get("passed") is not True or r.get("first_error") is not None
                   or any(v.get("passed") is not True for v in r["checks"]) for r in groups)
            or [len(r["checks"]) for r in groups] != [12, 8, 4, 4, 4, 8, 1, 1, 1, 1, 1, 1, 1]
            or value["oracle_counts"]["checks_attempted"] != 47
            or any(value[k] != 0 for k in ("scientific_forward_calls", "new_control_solves", "new_root_searches", "model_calls"))
            or any(r.get("expected_error") != r.get("observed_error") for r in groups[6:])):
        raise RuntimeError("fixed six arithmetic/seven refusal inventory did not pass")
    work_check(value["work"])
    if len(value["foreign_work"]) != 1:
        raise RuntimeError("mixed-context check requires one separately reported context")
    work_check(value["foreign_work"][0])
    if value["foreign_work"][0]["operation_calls"] != 1:
        raise RuntimeError("foreign context must contain exactly the declared construction")


def binding_check(value):
    if (value.get("complete") is not True or value.get("first_error") is not None
            or value.get("source_freeze") != CFG["freeze_pin"]
            or value.get("core_bundle") != CFG["core_bundle_pin"]
            or value.get("files") != CFG["frozen_files"]):
        raise RuntimeError("fixed seventeen source/input identities did not bind")


def semantic(name, raw):
    value = json.loads(raw)
    if name == "result/RESULT.json":
        cases = value.get("cases", [])
        if (value.get("schema") != "ndu.saved-control.enclosure-qualification.v1"
                or value.get("complete") is not True or value.get("passed") is not True
                or value.get("first_error") is not None or value.get("cleanup_errors")
                or [r.get("name") for r in cases] != CFG["case_names"]
                or value.get("counts") != CFG["expected_counts"]
                or value.get("plan") != CFG["scientific_plan"]):
            raise RuntimeError("fixed saved-control qualification did not pass")
        for row, case in zip(cases, CFG["case_names"]):
            case_check(row, case)
        auxiliary_check(value["auxiliary"])
        binding_check(value["input_binding"])
        total = sum(r["work"]["operation_calls"] for r in cases)
        total += value["auxiliary"]["work"]["operation_calls"] + 1
        if value.get("checkpoint_calls_total") != total or total > 10000006:
            raise RuntimeError("aggregate explicit checkpoint inventory mismatch")
        STATE["scientific_result"] = {k: value[k] for k in
            ("complete", "passed", "first_error", "cleanup_errors", "elapsed_main_seconds", "counts", "checkpoint_calls_total")}
    elif name == "result/AUXILIARY.json":
        auxiliary_check(value)
    elif name == "result/INPUT_BINDING.json":
        binding_check(value)
    elif name.startswith("result/") and name.endswith(".enclosure.json"):
        case_check(value, Path(name).name[:-len(".enclosure.json")])
        STATE["counts"][name] = value["work"]
    elif name == "logs/LAUNCHER_RESULT.json":
        STATE["launcher"] = value
        if (value["complete"] is not True or value["first_error"] is not None or value["cleanup_errors"]
                or value["returncode"] != 0 or value["scientific_runpy_calls"] != 1
                or value["stdlib_only"] is not True or value["third_party_imports"] != 0
                or value["isolated"] != 1 or value["dont_write_bytecode"] is not True):
            raise RuntimeError("launcher identity or single-entry gate failed")
    SCIENTIFIC[name] = value


def finish_semantic():
    expected = {"result/" + n for n in CFG["scientific_output_allowlist"]} | {"logs/LAUNCHER_RESULT.json"}
    if set(SCIENTIFIC) != expected:
        raise RuntimeError("incomplete successful semantic inventory")
    result = SCIENTIFIC["result/RESULT.json"]
    if (any(SCIENTIFIC["result/" + row["name"] + ".enclosure.json"] != row for row in result["cases"])
            or SCIENTIFIC["result/AUXILIARY.json"] != result["auxiliary"]
            or SCIENTIFIC["result/INPUT_BINDING.json"] != result["input_binding"]):
        raise RuntimeError("case/auxiliary/binding files disagree with complete RESULT")
    STATE["scientific_pass"] = True


def verify_archive(raw, rows):
    if len(raw) < 18 or raw[:4] != b"\x1f\x8b\x08\x00" or raw[4:8] != b"\x00"*4:
        raise RuntimeError("archive gzip header is not the fixed format")
    decoder = zlib.decompressobj(-15)
    data = decoder.decompress(raw[10:], CFG["archive_decoded_cap"])
    trailer = decoder.unused_data
    if (not decoder.eof or decoder.unconsumed_tail or len(trailer) != 8
            or len(data) > CFG["archive_decoded_cap"]
            or zlib.crc32(data) != int.from_bytes(trailer[:4], "little")
            or len(data) != int.from_bytes(trailer[4:], "little")):
        raise RuntimeError("archive single-member/CRC/decoded-byte gate failed")
    expected = {row["member"]: row for row in rows if not row.get("missing")}
    seen = set()
    with closing(tarfile.open(fileobj=io.BytesIO(data), mode="r:"), "roundtrip_tar_close") as archive:
        for member in archive:
            deadline(570)
            if (member.name not in expected or member.name in seen or not member.isfile()
                    or member.size != expected[member.name]["bytes"]):
                raise RuntimeError("archive fixed member identity mismatch")
            with closing(archive.extractfile(member), "roundtrip_member_close") as stream:
                body = stream.read(member.size+1)
            if len(body) != member.size or hashlib.sha256(body).hexdigest() != expected[member.name]["sha256"]:
                raise RuntimeError("archive member whole-byte roundtrip mismatch")
            seen.add(member.name)
    if seen != set(expected):
        raise RuntimeError("archive missing fixed members")
    return {"member_count": len(seen), "decoded_bytes": len(data), "crc32": format(zlib.crc32(data), "08x"),
            "whole_member_roundtrip": True, "single_gzip_member": True}


try:
    os.umask(0o077)
    if sys.version_info[:3] != (3, 14, 4) or not sys.flags.isolated or not sys.dont_write_bytecode:
        raise RuntimeError("qualified outer Python 3.14.4 -I -B required")
    payload = sys.stdin.buffer.read(CFG["stdin_cap"]+1)
    if len(payload) != CFG["stdin_bytes"] or hashlib.sha256(payload).hexdigest() != CFG["stdin_sha256"]:
        raise ValueError("original deployment stdin pin mismatch")
    transport = json.loads(payload)
    if (set(transport) != {"schema", "encoding", "decoded", "compressed", "data"}
            or transport["schema"] != "ndu.saved-control.enclosure-transport.v1"
            or transport["encoding"] != "zlib-base64" or transport["decoded"] != CFG["source_bundle_pin"]
            or transport["compressed"] != CFG["compressed_pin"]):
        raise ValueError("bounded source transport metadata mismatch")
    compressed = base64.b64decode(transport["data"], validate=True)
    if len(compressed) != CFG["compressed_pin"]["bytes"] or hashlib.sha256(compressed).hexdigest() != CFG["compressed_pin"]["sha256"]:
        raise ValueError("compressed source pin mismatch")
    decoder = zlib.decompressobj()
    decoded = decoder.decompress(compressed, CFG["decoded_source_cap"]+1)
    if (not decoder.eof or decoder.unconsumed_tail or decoder.unused_data
            or len(decoded) != CFG["source_bundle_pin"]["bytes"] or len(decoded) > CFG["decoded_source_cap"]
            or hashlib.sha256(decoded).hexdigest() != CFG["source_bundle_pin"]["sha256"]):
        raise ValueError("source whole-byte decompression mismatch")
    package = json.loads(decoded)
    members = {r["filename"]: r for r in package["files"]}
    if (len(members) != CFG["source_member_count"] or len(package["files"]) != CFG["source_member_count"]
            or package["entry"]["source_freeze"] != CFG["freeze_pin"]
            or package["entry"]["module"] != "interval_qualify"):
        raise ValueError("source bundle/freeze binding mismatch")
    for row in members.values():
        raw = row["content"].encode()
        if len(raw) != row["bytes"] or hashlib.sha256(raw).hexdigest() != row["sha256"]:
            raise ValueError("package member pin mismatch")
    deadline(45)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    CREATED = True
    for name in ("inputs", "source", "source/enclosure", "logs", "artifacts"):
        (ROOT/name).mkdir(mode=0o700)
    STATE["transport_original"] = write(ROOT/"inputs/DEPLOYMENT.transport.json", payload)
    STATE["input_original"] = write(ROOT/"inputs/SOURCE_BUNDLE.original.json", decoded)
    for name in CFG["deployed_members"]:
        STATE["source_before"].append(write(ROOT/name, members[name]["content"].encode()))
    STATE["launcher_before"] = write(ROOT/"inputs/LAUNCHER.py", CFG["launcher"].encode())
    raw, STATE["interpreter_before"] = read(Path(CFG["python"]), 128*1024*1024, single=False)
    del raw
    deadline(45)
    child_args = [CFG["python"], "-I", "-B", str(ROOT/"inputs/LAUNCHER.py"), str(ROOT/"source"),
                  str(ROOT/"result"), str(ROOT/"SOURCE_FREEZE.json"), CFG["freeze_sha256"],
                  str(ROOT/"logs/LAUNCHER_RESULT.json")]
    environment = dict(os.environ)
    for name in ("PYTHONPATH", "PYTHONSTARTUP"):
        environment.pop(name, None)
    environment.update(CFG["thread_environment"])
    STATE["child_args"] = child_args
    with closing(Sink(ROOT/"logs/child.stdout", 1024*1024), "stdout_close") as stdout:
        with closing(Sink(ROOT/"logs/child.stderr", 1024*1024), "stderr_close") as stderr:
            for sink in (stdout, stderr):
                sink.row["writer"] = "child; bytes measured by post-terminal whole-file read"
                sink.row["cap_scope"] = "post-terminal bounded read; no truncation"
            STATE["child_attempts"] = 1
            STATE["child_started_monotonic"] = time.monotonic()
            CHILD = subprocess.Popen(child_args, cwd=ROOT/"source", env=environment, stdin=subprocess.DEVNULL,
                                     stdout=stdout.fd, stderr=stderr.fd, start_new_session=False)
            supervise()
            stdout.flush()
            stderr.flush()
    if CHILD.returncode != 0:
        fail(RuntimeError("original child returncode "+str(CHILD.returncode)), "child")
except BaseException as error:
    fail(error, "prepare_or_child")
finally:
    if CHILD is not None and CHILD.returncode is None:
        supervise()

if CREATED:
    try:
        deadline(570)
        for before in STATE["source_before"]:
            raw, after = read(Path(before["path"]), before["bytes"], before)
            del raw
            STATE["source_after"].append(after)
        if len(STATE["source_before"]) != 18 or STATE["source_after"] != STATE["source_before"]:
            raise RuntimeError("eighteen source/input/freeze records before/after mismatch")
        for label, cap, single in (("input_original", 2097152, True), ("transport_original", 1048576, True),
                                   ("launcher", 65536, True), ("interpreter", 128*1024*1024, False)):
            before = STATE[label if label.endswith("_original") else label+"_before"]
            raw, STATE[label+"_after"] = read(Path(before["path"]), cap, before, single=single)
            del raw
    except BaseException as error:
        fail(error, "source_after", cleanup=STATE["first_error"] is not None)
    try:
        expected = {Path(n).name for n in CFG["archive_members"] if n.startswith("result/")}
        if (ROOT/"result").exists():
            with closing(os.scandir(ROOT/"result"), "inventory_close") as entries:
                seen = []
                for entry in entries:
                    seen.append(entry.name)
                    if len(seen) > 7 or entry.name not in expected:
                        raise RuntimeError("unexpected scientific artifact; no silent omission")
        for name in CFG["archive_members"]:
            path = ROOT/name
            if not path.exists():
                STATE["artifact_rows"].append({"member": name, "missing": True, "optional": name in CFG["optional_members"]})
                continue
            raw, observed = read(path, CFG["artifact_read_caps"][name])
            STATE["artifact_rows"].append({"member": name, **observed})
            if name.endswith(".json") and (name.startswith("result/") or name.startswith("logs/")):
                try:
                    semantic(name, raw)
                except BaseException as error:
                    fail(error, "semantic:"+name)
            del raw
        try:
            finish_semantic()
        except BaseException as error:
            fail(error, "complete_semantic_join")
        missing = [r["member"] for r in STATE["artifact_rows"] if r.get("missing") and not r.get("optional")]
        if missing:
            fail(RuntimeError("fixed artifacts absent: "+repr(missing)), "inventory")
        index = write_json(ROOT/"ARTIFACT_INDEX.json", {"schema": "ndu.saved-control.enclosure-index.v1",
                           "files": STATE["artifact_rows"], "first_error": STATE["first_error"],
                           "scientific_pass": STATE["scientific_pass"], "child_attempts": STATE["child_attempts"]})
        archive_path = ROOT/"artifacts/REAL_ENCLOSURE_COMPLETE.tar.gz"
        with closing(Sink(archive_path, CFG["archive_cap"]), "archive_fd_close") as sink:
            with closing(gzip.GzipFile(filename="", mode="wb", fileobj=sink, compresslevel=6, mtime=0), "gzip_close") as zipped:
                with closing(tarfile.open(fileobj=zipped, mode="w|"), "tar_close") as archive:
                    for row in STATE["artifact_rows"]+[{"member": "ARTIFACT_INDEX.json", **index}]:
                        if row.get("missing"):
                            continue
                        raw, unused = read(Path(row["path"]), row["bytes"],
                                           {k: row[k] for k in ("bytes", "sha256", "metadata_decimal")})
                        info = tarfile.TarInfo(row["member"])
                        info.size, info.mode, info.mtime = len(raw), 0o600, 0
                        archive.addfile(info, io.BytesIO(raw))
                        del raw
            sink.flush()
        raw, STATE["archive"] = read(archive_path, CFG["archive_cap"])
        STATE["archive_roundtrip"] = verify_archive(raw, STATE["artifact_rows"]+[{"member": "ARTIFACT_INDEX.json", **index}])
        del raw
        STATE["artifact_index"] = index
        STATE["capture_complete"] = True
    except BaseException as error:
        fail(error, "collection_or_archive", cleanup=STATE["first_error"] is not None)
    STATE["read_bytes"], STATE["own_write_bytes"] = READ, WRITTEN
    STATE["wall_seconds"] = time.monotonic()-START
    STATE["complete"] = (STATE["capture_complete"] and STATE["scientific_pass"]
                          and STATE["first_error"] is None and not STATE["cleanup_errors"])
    try:
        receipt = write_json(ROOT/"OUTER_RESULT.json", STATE, final=True)
        print(json.dumps({"complete": STATE["complete"], "capture_complete": STATE["capture_complete"],
                          "scientific_pass": STATE["scientific_pass"], "first_error": STATE["first_error"],
                          "receipt": receipt, "archive": STATE.get("archive")}, separators=(",", ":")), flush=True)
    except BaseException as error:
        fail(error, "outer_result", cleanup=True)
        print(json.dumps({"complete": False, "first_error": STATE["first_error"],
                          "cleanup_errors": STATE["cleanup_errors"]}, separators=(",", ":")), flush=True)
        STATE["complete"] = False
else:
    print(json.dumps({"complete": False, "first_error": STATE["first_error"]}, separators=(",", ":")), flush=True)
raise SystemExit(0 if STATE["complete"] else 1)

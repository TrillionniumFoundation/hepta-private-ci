"""Finite carrier for the fixed F32-primal / F64-adjoint joint functional menu.

Prepared only. ROOT admits a concrete INPUT and exclusively launches this file.
No subprocess/network/optimizer/parameter edits. A real 1GiB cgroup is required.
"""
import time
START = time.monotonic()
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import stat
import sys
import traceback

WORK_CPU, WORK_WALL = 180.0, 240.0
FINAL_CPU, FINAL_WALL = 188.0, 250.0
FILE_CAP, TOTAL_CAP, RESERVE = 4 << 20, 72 << 20, 512 << 10
PUBLISH = False
CGROUP = None
PROGRESS = {}
READS = []
INPUT_TOTAL = 0


class Limited(RuntimeError):
    pass


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def parse(raw):
    def unique(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=unique)


def cpu():
    own = time.process_time()
    if CGROUP is None:
        return own
    rows = dict(line.split() for line in (CGROUP/"cpu.stat").read_text().splitlines())
    return max(own, int(rows["usage_usec"])/1e6)


def check():
    if cpu() > (FINAL_CPU if PUBLISH else WORK_CPU) or time.monotonic()-START > (FINAL_WALL if PUBLISH else WORK_WALL):
        raise Limited("fixed functional publication time" if PUBLISH else "fixed functional work time")


def alarm(_signal, _frame):
    raise Limited("fixed process total deadline")


def read(pin, track=True):
    global INPUT_TOTAL
    check()
    path = Path(pin["path"])
    need(path.is_absolute() and path.resolve() == path, "canonical fixed read path")
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_size == pin["bytes"] and st.st_size <= 4 << 20,
         "bounded regular pinned input")
    raw = path.read_bytes()
    need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], "complete input byte identity")
    INPUT_TOTAL += len(raw)
    need(INPUT_TOTAL <= 64 << 20, "total complete pinned input reads")
    if track:
        READS.append(dict(pin))
    return raw


def admit_carrier(spec):
    global CGROUP, INPUT_TOTAL
    expected = spec["runtime"]
    need(platform.python_implementation() == "CPython" and platform.python_version() == "3.12.3"
         and platform.system() == "Linux", "original observed CPython/Linux contract")
    exe = expected["python_executable"]
    need(sys.executable == exe["path"], "same model virtual environment")
    executable = Path(os.path.realpath(sys.executable))
    executable_stat = executable.lstat()
    need(stat.S_ISREG(executable_stat.st_mode) and executable_stat.st_size == exe["bytes"]
         and executable_stat.st_size <= 16 << 20, "bounded actual interpreter")
    binary = executable.read_bytes()
    INPUT_TOTAL += len(binary)
    need(INPUT_TOTAL <= 64 << 20 and len(binary) == exe["bytes"] and sha(binary) == exe["sha256"],
         "actual interpreter bytes and total read budget")
    memberships = [line[3:] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::")]
    need(len(memberships) == 1, "unified cgroup")
    CGROUP = Path("/sys/fs/cgroup")/memberships[0].lstrip("/")
    limits = {n: (CGROUP/n).read_text().strip() for n in ("memory.max","memory.swap.max","cpu.max","memory.events")}
    need(limits["memory.max"] == str(1 << 30) and limits["memory.swap.max"] == "0",
         "actual 1GiB memory and zero swap")
    q, p = limits["cpu.max"].split()
    need(q != "max" and int(q) == int(p), "one actual CPU quota")
    need(len(expected["affinity"]) == 1 and os.sched_getaffinity(0) == set(expected["affinity"])
         and os.getpriority(os.PRIO_PROCESS,0) == 15, "frozen one-CPU placement and nice15")
    need(resource.getrlimit(resource.RLIMIT_AS) == (resource.RLIM_INFINITY,resource.RLIM_INFINITY),
         "original unlimited virtual address space; actual cgroup memory gate")
    resource.setrlimit(resource.RLIMIT_CPU,(189,190))
    signal.signal(signal.SIGALRM,alarm); signal.signal(signal.SIGXCPU,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,FINAL_WALL-(time.monotonic()-START)))
    return dict(python=sys.version, executable_sha256=sha(binary), cgroup=str(CGROUP),
                limits=limits, affinity=expected["affinity"], nice=15, process_cpu_includes_import=True,
                cgroup_CPU_charged_without_subtraction=True)


class Writer:
    def __init__(self, root):
        need(root.is_absolute() and root.parent.resolve() == root.parent and not root.exists(), "exclusive new output root")
        root.mkdir(mode=0o700)
        self.root, self.total, self.files, self.streams = root, 0, {}, {}
        self.expected_forward, self.forward_checked = None, False

    def path(self, name):
        need(name and not name.startswith("/") and all(x not in ("", ".", "..") for x in name.split("/")),
             "relative owned output name")
        path = self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        need(path.parent.resolve().is_relative_to(self.root), "owned output namespace")
        return path

    def room(self, amount):
        check()
        need(self.total+amount <= TOTAL_CAP-(0 if PUBLISH else RESERVE), "complete aggregate output cap")

    def blob(self, logical_name, raw):
        # All actual words are retained in one <=4MiB container per graph.
        prefix = "/".join(logical_name.split("/")[:2])
        need(prefix in {f"{purpose}/context_{c:02d}" for purpose in ("quality","objective") for c in range(8)},
             "fixed sixteen forward containers")
        container = prefix+"/FORWARD.bin"
        if container not in self.streams:
            path = self.path(container)
            self.streams[container] = dict(handle=path.open("xb"), bytes=0, hash=hashlib.sha256())
        entry = self.streams[container]
        need(type(raw) is bytes and entry["bytes"]+len(raw) <= FILE_CAP, "complete single forward container cap")
        self.room(len(raw))
        offset = entry["bytes"]
        entry["handle"].write(raw); entry["handle"].flush()
        entry["bytes"] += len(raw); entry["hash"].update(raw); self.total += len(raw)
        return dict(container=container, offset=offset, bytes=len(raw), sha256=sha(raw))

    def json(self, name, value):
        need(name not in self.files and name not in self.streams, "exclusive metadata output")
        raw = encode(value)
        need(len(raw) <= FILE_CAP, "single metadata cap")
        self.room(len(raw))
        with self.path(name).open("xb") as output:
            output.write(raw)
        self.total += len(raw)
        self.files[name] = dict(name=name, bytes=len(raw), sha256=sha(raw))
        return dict(self.files[name])

    def close_streams(self):
        for name, entry in self.streams.items():
            if not entry["handle"].closed:
                entry["handle"].close()
            self.files[name] = dict(name=name, bytes=entry["bytes"], sha256=entry["hash"].hexdigest())

    def verify_original_forward(self):
        need(not self.forward_checked and type(self.expected_forward) is dict
             and len(self.expected_forward) == 16, "one complete original-forward comparison")
        self.forward_checked = True
        self.close_streams()
        need(set(self.streams) == set(self.expected_forward), "same sixteen forward containers")
        records, total, passed = [], 0, True
        for name in sorted(self.expected_forward):
            check()
            path = self.root/name
            old = self.expected_forward[name]
            st = path.lstat()
            need(path.resolve() == path and stat.S_ISREG(st.st_mode)
                 and st.st_size <= FILE_CAP, "actual complete owned forward file")
            raw = path.read_bytes()
            need(len(raw) == st.st_size, "complete forward identity read")
            actual = dict(name=name, bytes=len(raw), sha256=sha(raw))
            match = actual == old
            passed = passed and match
            total += len(raw)
            need(total <= 16*FILE_CAP, "fixed output-byte verification cap")
            records.append(dict(original=old, actual=actual, passed=match))
        return dict(files=16, bytes_read=total, passed=passed, records=records,
                    original_receiver_full_binary_read=True, tolerance_used=False)

    def manifest(self, normal, completed, reason):
        self.close_streams()
        # Seal actual existing bytes, including an interrupted stream/JSON write.
        # This is publication I/O, not a new forward, derivative or input read.
        rows, sealed_bytes = [], 0
        for path in sorted(self.root.rglob("*")):
            check()
            st = path.lstat()
            need(not stat.S_ISLNK(st.st_mode), "no output symlink")
            if stat.S_ISDIR(st.st_mode):
                continue
            name = path.relative_to(self.root).as_posix()
            need(stat.S_ISREG(st.st_mode) and st.st_size <= FILE_CAP
                 and name != "ARTIFACT_MANIFEST.json" and len(rows) < 64,
                 "bounded actual owned publication prefix")
            raw = path.read_bytes()
            need(len(raw) == st.st_size, "complete actual publication read")
            sealed_bytes += len(raw)
            need(sealed_bytes <= TOTAL_CAP, "publication sealing byte cap")
            rows.append(dict(name=name, bytes=len(raw), sha256=sha(raw)))
        self.files = {row["name"]: row for row in rows}
        self.total = sealed_bytes
        return self.json("ARTIFACT_MANIFEST.json",dict(schema="actual-joint-f32-primal-f64-adjoint-artifacts.v2",
                         publication_complete=True, menu_completed=completed, functional_passed=normal, reason=reason,
                         files=rows, payload_bytes=sum(r["bytes"] for r in rows),
                         preserved_actual_existing_prefix_only=True))


def run(spec, writer):
    global INPUT_TOTAL
    need(spec["schema"] == "actual-joint-ndu-bundle-f64-adjoint-input.v2"
         and spec["execution_binding_complete"] is True
         and spec["functional_only"] is True and spec["expected_anchor_quality_passed"] == 79
         and spec["thetaF"] is None, "functional-only accepted partial contract")
    carrier = admit_carrier(spec)
    root = Path(spec["task_root"])
    need(root.resolve() == root and writer.root == root/"actual_one", "one new declared output namespace")
    source_root = root/"source"
    for name, pin in spec["sources"].items():
        need(pin["path"] == str(source_root/name), "flat frozen source closure")
        read(pin)
    need(spec["sources"]["run_joint_functional.py"]["path"] == str(Path(__file__).resolve()), "source self binding")
    for name in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
        os.environ[name] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"; sys.dont_write_bytecode = True
    sys.path.insert(0,str(source_root))
    import torch
    import neural_media_codecs as codec
    import worker_helpers as helper
    import joint_ndu_bundle as api
    import verify_joint_functional as functional
    need(torch.__version__ == "2.14.1+cpu" and not torch.cuda.is_available(), "original fixed CPU Torch")
    torch.set_num_threads(1); torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    receipts = {name: parse(read(pin)) for name,pin in spec["receipts"].items()}
    original_manifest = receipts["original_joint_manifest"]
    original_received = receipts["original_joint_receiver"]
    need(original_manifest["publication_complete"] is True and original_manifest["menu_completed"] is True
         and original_manifest["functional_passed"] is False
         and len(original_manifest["files"]) == 36, "preserved complete original mismatch")
    need(original_received["schema"] == "root-joint-functional-independent-reception-v1"
         and original_received["accepted_as_complete_mismatch"] is True
         and original_received["all37_original_artifacts_complete"] is True
         and original_received["original_exit_code"] == 1
         and original_received["original_functional_passed"] is False
         and original_received["counts"]["direction_records"] == 216
         and original_received["counts"]["actor_records"] == 960
         and original_received["counts"]["value_records"] == 24
         and original_received["counts"]["finite_forward_words"] == 14580704
         and len(original_received["failures"]) == 13
         and original_received["full_forward_container_bytes"] == 58365696,
         "old failure is independently complete and is not reclassified")
    expected_forward = {r["name"]: r for r in original_manifest["files"] if r["name"].endswith("/FORWARD.bin")}
    expected_names = {f"{purpose}/context_{c:02d}/FORWARD.bin"
                      for purpose in ("quality", "objective") for c in range(8)}
    need(set(expected_forward) == expected_names
         and all(r["bytes"] == 3647856 for r in expected_forward.values()),
         "fixed original sixteen complete container identities")
    need(len(original_received["context_records"]) == 8, "complete original per-context receiver")
    for context, row in enumerate(original_received["context_records"]):
        need(row["context"] == context and all(
            expected_forward[f"{purpose}/context_{context:02d}/FORWARD.bin"]["sha256"] == row["forward_pair_sha256"]
            for purpose in ("quality", "objective")), "old binary receiver and manifest agree")
    writer.expected_forward = expected_forward
    root_receipt, accepted = receipts["root"], receipts["result"]
    need(root_receipt["normal"] is True and accepted["normal"] is True
         and root_receipt["selected_checkpoint_sha256"] == api.HALF
         and root_receipt["selected_label"] == accepted["selected_restoration_label"] == "lambda_1_2"
         and root_receipt["thetaF"] is None and accepted["thetaF_label"] is None,
         "normal independent acceptance is partial, never thetaF")
    parameters = receipts["parameters"]["endpoints"][1]
    need(parameters["checkpoint_sha256"] == api.HALF and parameters["baseline_sha256"] == api.ORIGIN
         and parameters["protected_parameter_blocks_byte_identical"] is True
         and parameters["edit_l2_squared"] == [
             "10046697302001500299162229111168579",
             "1361129467683753853853498429727072845824"]
         and api.fraction(parameters["edit_l2_squared"]) <= api.F(1,64), "exact original radius receipt")
    raw = read(spec["checkpoint"]); origin = read(spec["origin"]); layout = parse(read(spec["layout"]))
    model = api.trainable_model(raw,layout,origin,api.HALF)
    bank_raw = read(spec["bank_manifest"])
    bank_root = Path(spec["bank_root"])
    for pin in spec["train_files"]:
        need(Path(pin["path"]).is_relative_to(bank_root), "train inventory root")
        read(pin)
    decode_count = 0
    original_decode = codec.decode
    def decoded(mode, data):
        nonlocal decode_count
        check(); value = original_decode(mode,data); decode_count += 1
        need(decode_count <= 64, "only train-bank target/input decoding")
        return value
    codec.decode = decoded
    try:
        packets, identities, bank_report = helper.load_bank(bank_root,sha(bank_raw),codec,torch,"train")
    finally:
        codec.decode = original_decode
    need(decode_count == 64 and len(identities) == 72, "full fixed train bank only")
    INPUT_TOTAL += bank_report["derived_input_bytes"]
    need(INPUT_TOTAL <= 64 << 20, "total explicit complete input reads including loader/interpreter")
    assessment, rational = receipts["assessment"], receipts["rational"]
    manifest = {row["name"]: row for row in receipts["producer_manifest"]["files"]}
    anchors = []
    for context,pin in enumerate(spec["archives"]):
        need(manifest[pin["name"]]["bytes"] == pin["bytes"] and manifest[pin["name"]]["sha256"] == pin["sha256"],
             "archive origin manifest pin")
        matches = [r for r in rational["complete_leaf_inputs"] if r["archive_name"] == pin["name"]
                   and r["checkpoint_sha256"] == api.HALF]
        need(len(matches) == 1, "one complete independent archive record")
        anchors.append(api.admit_archive_context(read(pin),pin,packets[context],matches[0],context,api.HALF))
    structure = receipts["structure"]
    partition = structure["literal_partitions"]["lambda_1_2"]
    expected_groups = [[[c,i] for n in members for i in range(1+9*n,10+9*n)]
                       for c,a in enumerate(anchors) for members in a["classes"]]
    need(partition["root_classes"] == [[c] for c in range(8)]
         and partition["cross_root_child_aliases"] == []
         and partition["global_child_members"] == expected_groups
         and len({a["root"] for a in anchors}) == 8,
         "complete independent public cohort, not per-context equality alone")
    for anchor in anchors:
        found = [r for r in structure["identity_trees"] if r["name"] == anchor["archive_pin"]["name"]]
        need(len(found) == 1 and found[0]["root_public_sha256"] == api.public_digest(anchor["root"])
             and found[0]["public_groups_leaf_indices"] ==
             [[i for n in members for i in range(1+9*n,10+9*n)] for members in anchor["classes"]],
             "same exact literal public DAG classes as the independent receiver")
    writer.json("ADMISSION.json",dict(schema="actual-joint-f32-primal-f64-adjoint-admission.v2", carrier=carrier,
                input_sha256=spec["_input_sha256"], checkpoint_sha256=api.HALF,
                parameter_receipt=parameters, source_pins=spec["sources"],
                all_fixed_read_pins=READS, text_protected_original_bytes=True,
                model_or_codec_forward_during_archive_admission=0,
                actual_kappa_state="partial79of96", thetaF=None))
    writer.json("BANK_TRAIN.json",dict(report=bank_report, identities=identities,
                actual_bank_decodes=decode_count, encoder_forwards=0, eval_files_read=0))
    result = functional.verify_fixed(model,packets,anchors,assessment,check,writer.blob,writer.json,
                                     PROGRESS,writer.verify_original_forward)
    for pin in list(READS):
        read(pin,track=False)
    need(model.checkpoint() == (raw,layout), "final complete unchanged checkpoint")
    return result


def main():
    global PUBLISH, INPUT_TOTAL
    parser = argparse.ArgumentParser()
    parser.add_argument("--input",required=True); parser.add_argument("--input-sha256",required=True)
    args = parser.parse_args()
    path = Path(args.input)
    need(path.is_absolute() and path.resolve() == path and path.stat().st_size <= 131072, "bounded canonical INPUT")
    input_raw = path.read_bytes()
    INPUT_TOTAL = len(input_raw)
    need(sha(input_raw) == args.input_sha256, "exact frozen INPUT")
    spec = parse(input_raw); spec["_input_sha256"] = args.input_sha256
    writer = Writer(Path(spec["task_root"])/"actual_one")
    normal, completed, code, primary = False, False, 1, None
    try:
        answer = run(spec,writer)
        completed = answer["menu_completed"] is True
        normal = completed and answer["functional_passed"] is True
        primary = "COMPLETE_F32_PRIMAL_F64_ADJOINT_FUNCTIONAL" if normal else "COMPLETE_MENU_FUNCTIONAL_MISMATCH"
        code = 0 if normal else 1
    except Exception as error:
        primary = type(error).__name__+":"+str(error)
        PUBLISH = True
        try:
            writer.json("FAILURE.json",dict(primary=primary, traceback=traceback.format_exc(),
                        progress=PROGRESS, normal=False, old_unknown_jobs_replayed=False))
        except Exception as publishing:
            print(encode(dict(primary=primary,publication_error=repr(publishing))).decode("ascii"),file=sys.stderr)
    PUBLISH = True
    try:
        writer.close_streams()
        usage = resource.getrusage(resource.RUSAGE_SELF)
        writer.json("RUNTIME.json",dict(primary=primary, normal=normal, cpu_seconds=cpu(),
                    wall_seconds=time.monotonic()-START, rss_bytes=usage.ru_maxrss*1024,
                    minor_faults=usage.ru_minflt, major_faults=usage.ru_majflt,
                    voluntary_context_switches=usage.ru_nvcsw, involuntary_context_switches=usage.ru_nivcsw,
                    input_complete_read_bytes=INPUT_TOTAL, progress=PROGRESS))
        writer.manifest(normal,completed,primary)
    except Exception as publishing:
        code = 1
        print(encode(dict(primary=primary,publication_error=repr(publishing))).decode("ascii"),file=sys.stderr)
    print(encode(dict(status=primary,normal=normal,exit_code=code,science_training=False)).decode("ascii"))
    return code


if __name__ == "__main__":
    raise SystemExit(main())

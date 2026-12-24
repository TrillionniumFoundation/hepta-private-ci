"""Fixed business source inventory and exact metadata-only H control namespace boundary."""
import hashlib
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import time
import types

HELPERS = {
 "e96_qual_owner_io": (5778, "656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3"),
 "e96_qual_owner_gate": (7354, "b85a7183ac0cbbceb077430c455c66fd8837fa7855f1c66fe61a0853ef7cc566")}
QUAL = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/qualification_owner_review_v2")


def bootstrap(events):
    for name, (size, sha) in HELPERS.items():
        path, fd, primary = QUAL/(name+".py"), None, None
        event = dict(path=str(path), bytes=0, complete=False, close_failure=None,
                     close_attempted=False, close_returned=False)
        events.append(event)
        start, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            if path.resolve(strict=True) != path: raise ValueError("bootstrap_canonical")
            fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size != size:
                raise ValueError("bootstrap_fixed_regular")
            parts = []
            while True:
                block = os.read(fd, size+1-event["bytes"])
                event["bytes"] += len(block)
                if event["bytes"] > size: raise ValueError("bootstrap_read_cap")
                if not block: break
                parts.append(block)
            after = os.fstat(fd)
            if any(getattr(before,k) != getattr(after,k) for k in
                   ("st_dev","st_ino","st_size","st_nlink","st_mtime_ns","st_ctime_ns")):
                raise ValueError("bootstrap_open_changed")
            raw = b"".join(parts)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
                raise ValueError("bootstrap_source_pin")
            closing, fd = fd, None
            event["close_attempted"] = True
            try:
                os.close(closing)
                event["close_returned"] = True
            except BaseException as error:
                event["close_failure"] = dict(type=type(error).__name__, message=str(error))
                raise
            module = types.ModuleType(name)
            module.__file__ = str(path)
            sys.modules[name] = module
            exec(compile(raw, str(path), "exec"), module.__dict__)
            event.update(complete=True, sha256=sha)
        except BaseException as error:
            primary = error
            event["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            try:
                if fd is not None:
                    event["close_attempted"] = True
                    try:
                        os.close(fd)
                        event["close_returned"] = True
                    except BaseException as error:
                        event["close_failure"] = dict(type=type(error).__name__, message=str(error))
                        if primary is None: raise
            finally:
                event.update(wall_ns=time.perf_counter_ns()-start, cpu_ns=time.process_time_ns()-cpu)


def source_tree(root, expected, controls, checkpoint):
    from e96_qual_owner_io import need
    need(root.is_absolute() and root.resolve(strict=True)==root, "ordinary_source_tree")
    allowed_dirs = {""}
    for name in expected:
        relative = PurePosixPath(name)
        need(not relative.is_absolute() and relative.parts
             and all(part not in (".","..") for part in relative.parts)
             and str(relative)==name, "fixed_manifest_relative_source")
        allowed_dirs.update(str(p) for p in relative.parents if str(p)!=".")
    need(not set(expected).intersection(controls) and len(expected)+len(controls)<=64
         and len(allowed_dirs)<=16, "bounded_source_namespaces")
    pending, files, observed_controls, visited, total = [root], {}, {}, set(), 0
    fields = ("st_dev","st_ino","st_mode","st_nlink","st_uid","st_gid","st_size",
              "st_mtime_ns","st_ctime_ns")
    while pending:
        checkpoint()
        directory = pending.pop()
        relative_dir = "" if directory==root else str(directory.relative_to(root))
        need(relative_dir in allowed_dirs and relative_dir not in visited, "exact_source_directory")
        visited.add(relative_dir)
        before = directory.lstat()
        need(stat.S_ISDIR(before.st_mode), "ordinary_source_directory")
        with os.scandir(directory) as entries:
            count = 0
            for entry in entries:
                checkpoint()
                count += 1
                need(count<=80, "bounded_source_directory_entries")
                path = directory/entry.name
                name = str(path.relative_to(root))
                info = path.lstat()
                if name in controls:
                    need(stat.S_ISREG(info.st_mode) and info.st_size==0,
                         "fixed_H_control_regular_nonsymlink_empty")
                    observed_controls[name] = {k:getattr(info,k) for k in fields}
                elif stat.S_ISDIR(info.st_mode):
                    need(name in allowed_dirs, "no_unknown_source_directory")
                    pending.append(path)
                else:
                    need(name in expected and stat.S_ISREG(info.st_mode) and info.st_nlink==1,
                         "no_unknown_or_nonregular_business_source")
                    files[name] = info.st_size
                    total += info.st_size
                    need(total<=1 << 20, "source_tree_byte_cap")
        after = directory.lstat()
        need(all(getattr(before,k)==getattr(after,k) for k in fields),
             "source_directory_unchanged_during_enumeration")
    need(set(files)==set(expected) and set(observed_controls)==set(controls)
         and visited==allowed_dirs, "closed_published_business_and_control_namespaces")
    checkpoint()
    return observed_controls


def source(book, roots, dependencies):
    result, observed_controls = {}, {}
    for root, pin in roots:
        manifest, observed = book.json(root/"SOURCE_MANIFEST.json", pin)
        expected = {n:{k:v[k] for k in ("bytes","sha256")} for n,v in manifest["files"].items()}
        expected["SOURCE_MANIFEST.json"] = observed
        observed_controls[str(root)] = source_tree(root,expected,CONTROL_NAMES.get(root,()),
                                                   book.checkpoint)
        for name, wanted in sorted(expected.items()):
            result[str(root/name)] = book.read(root/name, wanted)
    for item in dependencies:
        result[item["path"]] = book.read(Path(item["path"]), item)
    return dict(business_files=result,H_control_metadata=observed_controls)


class Metadata:
    def __init__(self):
        self.reserved, self.pins = 0, {}

    def write(self, path, value):
        import json
        from e96_qual_owner_io import need
        raw = (json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()
        need(self.reserved+len(raw) <= 8 << 20, "all_metadata_reservations_cap")
        self.reserved += len(raw)
        item = dict(bytes_reserved=len(raw), complete=False)
        self.pins[str(path)] = item
        stream, primary = None, None
        try:
            stream = path.open("xb")
            written = stream.write(raw)
            item["bytes_written"] = written
            need(written == len(raw), "full_metadata_write")
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException as error:
            primary = error
            item["failure"] = dict(type=type(error).__name__, message=str(error))
            raise
        finally:
            if stream is not None:
                item["close_attempted"] = True
                try:
                    stream.close()
                    item["close_returned"] = True
                except BaseException as error:
                    item["close_failure"] = dict(type=type(error).__name__, message=str(error))
                    if primary is not None: primary.add_note(str(error))
                    else: raise
        pin = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        item.update(complete=True, **pin)
        return pin

"""Alpha-zero word stage with an explicit new stdlib runtime; exact business kernels are unchanged."""
import json
from pathlib import Path
import sys
import time
import traceback

CORE = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/core_review_v1")
LEGACY = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/execution_review_v2")
NUMERIC = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_core_review_v1")
ROOT = Path("/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/stdlib_word_execution_review_v1")
WORD_BUSINESS = Path("/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/word_execution_review_v2")
WORD_BUSINESS_PIN = dict(bytes=2975,sha256="dbe6a4ab781577f75b29025c16922b2b589d4c8f7884fb5fa03a852e599a30bf")
WORD_PARENT = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_word_execution_review_v1")
WORD_PARENT_PIN = dict(bytes=2153,sha256="5419f67b480c29fb5b00d3be074952813bdbdadf71d07d99a69c31b27feb7809")
PURE = Path("/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/core_review_v1")
PURE_PIN = dict(bytes=709,sha256="4183c5edd29a0b06b685669e8dff5efd36e4fc6194851a7feaecc68f837f88d8")
NUMERIC_ENTRY = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_execution_review_v2")
NUMERIC_ENTRY_PIN = dict(bytes=1492,sha256="65cc3d7f1a7ccf1280f6ac8a9426f86aaec8126927fe62db6afce824eff75805")
WORD = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_word_bridge_review_v1")
WORD_PIN = dict(bytes=1071,sha256="4d3a1675adf86e74a18feaa43dbc47f7f371123af96fb05f40b79ffd5725cb21")
PARENT = Path("/home/qian-qi/.cache/ndu-e96-robust-vertex-lp-source-282018167c22-v1/numeric_execution_review_v1")
PARENT_PIN = dict(bytes=2679,sha256="88ef58c69abcb3c7d9385dabca834d3d19bd1ba9532575fe64b7fdd95611598c")
LEGACY_PIN = dict(bytes=2789,sha256="0844421bc1a6212f1ffb39a2f6904652512aa4c771dec91251d6670ea7305539")
NUMERIC_PIN = dict(bytes=1559,sha256="fa261aea38b666e023ff77d077b45459abefeb0a9b1bb491b7c1d393f5bfb273")
CORE_PIN = dict(bytes=3053,sha256="d1234f3dc781596b5b6200f2c5f6f02826651a2d3ac7e5f1e23b01de107bc9b7")
CONTROL_NAMES = {
 WORD_BUSINESS:(
    ".hepta-lock-0d82f8b5c421182d1d1a55a6",
    ".hepta-lock-23c61653dfbef2907ae4a86e",
    ".hepta-lock-26fce7cc02f73f6a0b16ffc4",
    ".hepta-lock-2b85fa969faa6fab62b49717",
    ".hepta-lock-3dcc7ac2187cb509d98797be",
    ".hepta-lock-49bc623deb4e770f05941ce6",
    ".hepta-lock-50ce394fa1eb076a8b4d0cf1",
    ".hepta-lock-6a921e6ed8b9a6f5ae97e25e",
    ".hepta-lock-7587dfb745b9f5e9de33774c",
    ".hepta-lock-772c6c05dc5bce3d5d9f97d8",
    ".hepta-lock-7f7918c52abb3c2dbc439153",
    ".hepta-lock-a8eddcace8b4b0a8f0cc1e23",
    ".hepta-lock-b4cd0c3ab7e364afabcb3280",
    ".hepta-lock-be0e1fdd99c1a0add5265f83",
    ".hepta-lock-cba86545050ed13393f42514",
    ".hepta-lock-f964f2265d95aaee5897412e",
 ),
 PURE:(".hepta-lock-49bc623deb4e770f05941ce6",
       ".hepta-lock-994731806d1aeb7943def67c"),
 PARENT:(
    ".hepta-lock-11450007c5ee76cac9ebe665",
    ".hepta-lock-23c61653dfbef2907ae4a86e",
    ".hepta-lock-4e62c8eddae48fc5c12b5956",
    ".hepta-lock-67e4c9b5e04b0d47df48159e",
    ".hepta-lock-682a03a9368a8d982149920f",
    ".hepta-lock-74a68836e161a0f91107a35b",
    ".hepta-lock-772c6c05dc5bce3d5d9f97d8",
    ".hepta-lock-a1b3f38c7ebc3abfd58da4e0",
    ".hepta-lock-a6cde06ca37bfdc82e7d8012",
    ".hepta-lock-a8eddcace8b4b0a8f0cc1e23",
    ".hepta-lock-b03b8959c533490e757fb0e1",
    ".hepta-lock-be0e1fdd99c1a0add5265f83",
    ".hepta-lock-cb3cb61a6b3aafa337e81993",
    ".hepta-lock-cba86545050ed13393f42514",
    ".hepta-lock-ce6f7b31c9be79fe9ced005e",
    ".hepta-lock-f138976d91e231d12b287c01",
 ),
 NUMERIC:(
    ".hepta-lock-23c61653dfbef2907ae4a86e",
    ".hepta-lock-682a03a9368a8d982149920f",
    ".hepta-lock-a1b3f38c7ebc3abfd58da4e0",
    ".hepta-lock-a6cde06ca37bfdc82e7d8012",
    ".hepta-lock-b03b8959c533490e757fb0e1",
 ),
}
RUNS = {"actual":dict(root="/home/qian-qi/.cache/ndu-e96-pure-interior-stdlib-word-result-282018167c22-v1",
    key="ndu-e96-pure-interior-stdlib-word-actual-282018167c22-v1",work_seconds=840,final_seconds=880)}
OLD_QUALIFICATION = Path("/home/qian-qi/.cache/ndu-e96-robust-word-qualification-282018167c22-v1")


def qualification(book, value, source_pin):
    from e96_qual_owner_io import need
    need(type(value) is dict and set(value)=={"result","H"}, "actual_qualification_evidence")
    public = value["H"]
    need(set(public)=={"job_id","request_digest","exit_code","complete","durable",
                       "terminal_confirmed","stdout_eof","stderr_eof"}
         and type(public["job_id"]) is str and public["job_id"]
         and type(public["request_digest"]) is str and len(public["request_digest"])==64
         and all(c in "0123456789abcdef" for c in public["request_digest"])
         and type(public["exit_code"]) is int and public["exit_code"]==0
         and all(public[k] is True for k in ("complete","durable","terminal_confirmed",
                                           "stdout_eof","stderr_eof")), "real_qualification_terminal")
    path = OLD_QUALIFICATION/"RESULT.json"
    result, observed = book.json(path,value["result"],8 << 20)
    need(public["job_id"]=="1a2a91566a0-d253-1e9d0"
         and public["request_digest"]=="adf0b3227b491690bbaed34009bd255ec2424787d2c2a0b4ceb9e34cde703044"
         and observed==dict(bytes=681762,sha256="4fc61b70452b5625ac6b554f6cbd5ec6acd309026c56c86472b434e3af6c10cf"),
         "fixed_original_word_qualification_H_and_result")
    study = result["study"]
    need(result["stage"]=="qualification" and result["passed"] is True
         and result["failure"] is None and result["source_manifest"]==source_pin
         and result["word_manifest"]==WORD_PIN and result["numeric_entry_manifest"]==NUMERIC_ENTRY_PIN
         and result["core_manifest"]==CORE_PIN
         and result["numeric_core_manifest"]==NUMERIC_PIN and result["legacy_manifest"]==LEGACY_PIN
         and result["parent_entry_manifest"]==PARENT_PIN
         and result["source_before_after_equal"] is result["runtime_before_after_equal"] is True
         and study["passed"] is True and study["expected_outcomes"]==12
         and len(study["outcomes"])==12 and all(v["passed"] is True for v in study["outcomes"])
         and study["expected_APIs"]==19 and study["complete_full_row_forms"]==3
         and study["complete_full_row_checks"]==3 and study["expected_API_rejections"]==4
         and result["progress"]["cleanup_failures"]==[]
         and result["output"]["errors"]==[], "same_source_complete_finite_qualification")
    return dict(result=observed,H=public,source_manifest=source_pin,
        scope="Actual 12-case/19-API evidence for unchanged word kernels only; not this new caller.",
        new_caller_qualification_claimed=False)


def main():
    start, cpu = time.monotonic(), time.process_time_ns()
    if len(sys.argv)!=4 or sys.argv[1] not in RUNS:
        raise ValueError("fixed_stage_and_authorization_arguments")
    stage, profile = sys.argv[1], RUNS[sys.argv[1]]
    run = Path(profile["root"])
    phase = ["work"]
    def checkpoint():
        limit = profile["work_seconds"] if phase[0]=="work" else profile["final_seconds"]
        if time.monotonic()-start >= limit:
            raise TimeoutError("vertex_LP_"+phase[0]+"_deadline")
    def final_checkpoint():
        if time.monotonic()-start >= profile["final_seconds"]:
            raise TimeoutError("vertex_LP_final_deadline")
    boot = []
    bootstrap(boot)
    from e96_qual_owner_io import Book, inventory, need
    import e96_qual_owner_gate as gate
    need(__debug__ and Path(__file__).resolve(strict=True)==ROOT/"run_pure_interior_stdlib_words.py",
         "fixed_unoptimized_vertex_entry")
    book = Book(checkpoint)
    auth, auth_pin = book.json(Path(sys.argv[2]))
    need(len(sys.argv[3])==64 and auth_pin["sha256"]==sys.argv[3]
         and set(auth)=={"schema","stage","idempotency_key","run_root","source_manifest",
                        "publications","qualification","actual_word_stage_authorized",
                        "model_or_AD_authorized","numeric_actual_H","runtime_profile"}
         and auth["schema"]=="hepta.e96.pure-interior.stdlib-word-authorization.v1"
         and auth["stage"]==stage and auth["idempotency_key"]==profile["key"]
         and auth["run_root"]==str(run) and auth["model_or_AD_authorized"] is False
         and auth["actual_word_stage_authorized"] is (stage=="actual")
         and set(auth["publications"])=={"entry","pure_core","parent_word_entry","word_math","numeric_entry","parent_entry","core","numeric_core","legacy_execution","parent_pure_word_entry","stdlib_parent"}, "single_stage_actual_authorization")
    own, own_pin = book.json(ROOT/"SOURCE_MANIFEST.json",auth["source_manifest"])
    gate.publication(auth["publications"]["entry"],own_pin["sha256"])
    gate.publication(auth["publications"]["pure_core"],PURE_PIN["sha256"])
    gate.publication(auth["publications"]["parent_word_entry"],WORD_PARENT_PIN["sha256"],
                     "4d0a4c437b42a4fa57e1033ef2bf6af760dc5524")
    gate.publication(auth["publications"]["word_math"],WORD_PIN["sha256"])
    gate.publication(auth["publications"]["numeric_entry"],NUMERIC_ENTRY_PIN["sha256"],
                     "d2ab16dc0eefea1f24e13a613a92c2062cc48374")
    gate.publication(auth["publications"]["parent_entry"],PARENT_PIN["sha256"],
                     "53028a98b4c4b5b495b5cf38c08b2edd7088bce8")
    gate.publication(auth["publications"]["core"],CORE_PIN["sha256"],
                     "57b450c3dfd377ddb297fe86beb2c412e091e13f")
    gate.publication(auth["publications"]["numeric_core"],NUMERIC_PIN["sha256"],
                     "9b77e0534e7db3a645d3d0a65355c437c6cca397")
    gate.publication(auth["publications"]["legacy_execution"],LEGACY_PIN["sha256"],
                     "f57d575b01251a78d10ddf43edc67bb751b33ead")
    gate.publication(auth["publications"]["parent_pure_word_entry"],WORD_BUSINESS_PIN["sha256"])
    gate.publication(auth["publications"]["stdlib_parent"],
        "97cd7e332ed1e5ec8e2a6a0d81109c1158c7b13beee46268fd024c17926a1cef")
    need(auth["runtime_profile"]==dict(bytes=27507,sha256="990268d3a715d13303127cdc29367a21e3afb6831ece3e76ae5635d16defd50e"),
         "explicit_new_stdlib_runtime_authorization")
    prior = qualification(book,auth["qualification"],WORD_PARENT_PIN)
    parent, unused = book.json(PARENT/"SOURCE_MANIFEST.json",PARENT_PIN)
    bindings, unused = book.json(ROOT/"DEPENDENCIES.json",own["files"]["DEPENDENCIES.json"])
    need(run.parent.resolve(strict=True)==run.parent and not run.exists() and not run.is_symlink(),
         "new_stage_exclusive_output")
    run.mkdir()
    metadata = Metadata()
    state, study, output, reader, primary = {}, None, None, None, None
    before = after = runtime_before = runtime_after = modules_before = modules_after = None
    roots = [(ROOT,own_pin),(WORD_BUSINESS,WORD_BUSINESS_PIN),(PURE,PURE_PIN),(WORD_PARENT,WORD_PARENT_PIN),
             (WORD,WORD_PIN),(NUMERIC_ENTRY,NUMERIC_ENTRY_PIN),
             (PARENT,PARENT_PIN),(CORE,CORE_PIN),(NUMERIC,NUMERIC_PIN),(LEGACY,LEGACY_PIN)]
    numeric_environment = None
    runtime_guard = None
    try:
        metadata.write(run/"AUTHORIZATION_COPY.json",auth)
        before = source(book,roots,bindings["files"])
        metadata.write(run/"SOURCE_BEFORE.json",before)
        runtime, unused = book.json(Path(bindings["stdlib_runtime"]["path"]),bindings["stdlib_runtime"])
        import_roots = [ROOT,WORD_BUSINESS,PURE,WORD,PARENT,NUMERIC,LEGACY,CORE,
                        Path(bindings["scalar_root"]),Path(bindings["word_root"]),
                        Path(bindings["arithmetic_root"]),QUAL]
        expected_paths = [str(p) for p in import_roots+[Path("/usr/lib/python3.14"),
                                                     Path("/usr/lib/python3.14/lib-dynload")]]
        sys.path[:] = expected_paths
        from word_stdlib_runtime import Runtime
        runtime_guard = Runtime(book,before["business_files"],expected_paths,run)
        runtime_before = runtime_guard.snapshot(runtime)
        metadata.write(run/"RUNTIME_BEFORE.json",runtime_before)
        numeric_environment=dict(scope="Stdlib-only exact word stage; no NumPy/BLAS imports or solver calls.",
            original_venv_or_numpy_identity_claimed=False)
        from vertex_lp_output import LPOutput
        output = LPOutput(run)
        from vertex_matrix_io import ReadSet
        from word_matrix_study import execute
        module_roots = [str(p) for p in import_roots]
        modules_before = runtime_guard.modules(runtime)
        plan, unused = book.json(WORD_BUSINESS/"INPUT_PLAN.json",bindings["word_input_plan"])
        need(len(plan["pins"])==19 and sum(p["bytes"] for p in plan["pins"].values())==62398964,
             "fixed_nineteen_input_read_budget")
        reader = ReadSet(plan["pins"],checkpoint)
        study = execute(plan,reader,book,output,checkpoint,final_checkpoint,auth["numeric_actual_H"],state)
    except BaseException as error:
        primary = error
        state["failure"] = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())
    finally:
        phase[0] = "final"
        for role,pin in state.get("numeric_lineage",{}).get("book_pins",{}).items():
            try:
                observed = book.read(Path(pin["path"]),pin)
                state.setdefault("numeric_lineage_after",{})[role] = observed
            except BaseException as error:
                state.setdefault("cleanup_failures",[]).append(dict(type=type(error).__name__,message=str(error)))
                if primary is None: primary = error
        if output is not None:
            output.close()
            if output.errors and primary is None:
                primary = ValueError("saved_LP_output_close_failure")
        if before is not None:
            try:
                after = source(book,roots,bindings["files"])
                metadata.write(run/"SOURCE_AFTER.json",after)
                need(before==after,"all_sources_same_after")
            except BaseException as error:
                state.setdefault("cleanup_failures",[]).append(dict(type=type(error).__name__,message=str(error)))
                if primary is None: primary = error
        if runtime_before is not None:
            try:
                runtime_after = runtime_guard.snapshot(runtime)
                metadata.write(run/"RUNTIME_AFTER.json",runtime_after)
                need(runtime_before==runtime_after,"declared_runtime_same_after")
                if modules_before is not None:
                    modules_after = runtime_guard.modules(runtime)
            except BaseException as error:
                state.setdefault("cleanup_failures",[]).append(dict(type=type(error).__name__,message=str(error)))
                if primary is None: primary = error
    deadline_failure = False
    try:
        final_checkpoint()
    except BaseException as error:
        deadline_failure = True
        state.setdefault("cleanup_failures",[]).append(dict(type=type(error).__name__,message=str(error)))
        if primary is None: primary = error
    passed = primary is None and study is not None and study["passed"] is True
    failure = None if primary is None else dict(type=type(primary).__name__,message=str(primary))
    result = dict(schema="hepta.e96.pure-interior.stdlib-word-direct-result.v1",stage=stage,passed=passed,
        failure=failure,study=study,progress=state,source_manifest=own_pin,core_manifest=CORE_PIN,
        numeric_core_manifest=NUMERIC_PIN,legacy_manifest=LEGACY_PIN,parent_entry_manifest=PARENT_PIN,
        word_manifest=WORD_PIN,numeric_entry_manifest=NUMERIC_ENTRY_PIN,
        pure_interior_manifest=PURE_PIN,original_word_entry_manifest=WORD_PARENT_PIN,
        original_pure_word_entry_manifest=WORD_BUSINESS_PIN,stdlib_runtime_profile=auth["runtime_profile"],
        stdlib_runtime_audit=None if runtime_guard is None else runtime_guard.report(),
        proposal_policy="predeclared_pure_interior_alpha_zero",alpha=[0,1],
        numeric_environment=numeric_environment,
        qualification=prior,inputs=None if reader is None else reader.report(),
        output=None if output is None else output.report(),bootstrap=boot,
        metadata_reads_before_RESULT=book.report(),
        metadata_writes_before_RESULT=dict(reserved_bytes=metadata.reserved,files=metadata.pins),
        modules_before=modules_before,modules_after=modules_after,
        source_before_after_equal=before is not None and before==after,
        runtime_before_after_equal=runtime_before is not None and runtime_before==runtime_after,
        wall_before_RESULT_seconds=time.monotonic()-start,cpu_before_RESULT_ns=time.process_time_ns()-cpu,
        new_model_calls=0,new_AD_calls=0,new_LP_calls=0,
        formed_parameter_candidates=sum(c["returned"] and c["role"]=="word_form" for c in state.get("api_calls",[])),
        synthetic_word_forms=0,
        actual_qplus_or_global_improvement_proved=False,actual_H_terminal_required=True)
    metadata.write(run/"RESULT.json",result)
    if deadline_failure:
        print(json.dumps(dict(schema="hepta.e96.pure-interior.stdlib-word-terminal.v1",passed=False,
            complete=False,failure=failure,result=metadata.pins[str(run/"RESULT.json")],
            final_inventory=None,deadline_failure=True),sort_keys=True,separators=(",",":")),flush=True)
        return 1
    found = inventory(run,final_checkpoint,192 << 20,68)
    files = {name:book.read(run/name,limit=64 << 20) for name in sorted(found["files"])}
    metadata.write(run/"MANIFEST.json",dict(schema="hepta.e96.pure-interior.stdlib-word-files.v1",files=files))
    book.read(run/"MANIFEST.json",metadata.pins[str(run/"MANIFEST.json")],1 << 20)
    final = inventory(run,final_checkpoint,192 << 20,68)
    if passed:
        expected = {"AUTHORIZATION_COPY.json","SOURCE_BEFORE.json","SOURCE_AFTER.json",
                    "RUNTIME_BEFORE.json","RUNTIME_AFTER.json","RESULT.json","MANIFEST.json",
                    "EVENTS.jsonl.gz","RESERVATIONS.jsonl.gz"}
        for call in state["api_calls"]:
            expected.update(call[k] for k in ("output_file","failure_file") if k in call)
        need(len(expected)==12+18*study["positive_seed_count"],
             "all_completed_pure_interior_and_eligible_word_outputs")
        need(set(final["files"])==expected,"complete_output_inventory_including_final_metadata")
    final_checkpoint()
    print(json.dumps(dict(schema="hepta.e96.pure-interior.stdlib-word-terminal.v1",stage=stage,passed=passed,
        result=metadata.pins[str(run/"RESULT.json")],manifest=metadata.pins[str(run/"MANIFEST.json")],
        final_inventory=final,explicit_read_bytes=book.bytes+(0 if reader is None else reader.bytes),
        metadata_reserved=metadata.reserved,elapsed_before_stdout_seconds=time.monotonic()-start,
        actual_H_final_evidence_required=True),sort_keys=True,separators=(",",":")),flush=True)
    final_checkpoint()
    return 0 if passed else 1


if __name__=="__main__":
    raise SystemExit(main())

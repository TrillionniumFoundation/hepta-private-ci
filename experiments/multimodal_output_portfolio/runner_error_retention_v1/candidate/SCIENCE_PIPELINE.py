import ast, hashlib, json, os, pathlib, subprocess, sys, time, traceback

class ErrorState:
    """Process-local first exception identity plus independently retained later faults."""
    def __init__(self):
        self.first = None
        self.traceback = None
        self.first_error = None
        self.late_errors = []
        self.writes = []
        self._seen = []

    def capture(self, phase, exc, *, propagated=False):
        if propagated and any(exc is seen for seen in self._seen):
            return
        self._seen.append(exc)
        row = {"phase": phase, "type": type(exc).__name__, "object_id": id(exc)}
        if self.first is None:
            self.first = exc
            self.traceback = exc.__traceback__
            self.first_error = row
        else:
            self.late_errors.append(row)
        try:
            row["message"] = str(exc)
            row["traceback"] = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        except BaseException as formatting_error:
            row["message_available"] = False
            self.late_errors.append({"phase": phase + ":format-error", "type": type(formatting_error).__name__, "object_id": id(formatting_error)})

    def attempt(self, phase, operation):
        try:
            return True, operation()
        except BaseException as exc:
            self.capture(phase, exc, propagated=True)
            return False, None

    def snapshot(self):
        return {"first_error": self.first_error, "late_errors": list(self.late_errors), "write_attempts": list(self.writes)}

    def raise_first(self):
        if self.first is not None:
            raise self.first.with_traceback(self.traceback)


def write_bytes(path, data, errors, *, exclusive=True):
    """Retain short-write progress; one close attempt, including after a primary fault."""
    row = {"path": str(path), "requested_bytes": len(data), "written_bytes": 0, "opened": False, "fsynced": False, "closed": False, "complete": False}
    errors.writes.append(row)
    fd = None
    first = None
    saved_tb = None
    try:
        flags = os.O_WRONLY | os.O_CREAT | (os.O_EXCL if exclusive else os.O_TRUNC)
        fd = os.open(str(path), flags, 0o600)
        row["opened"] = True
        view = memoryview(data)
        while row["written_bytes"] < len(data):
            remaining = view[row["written_bytes"]:]
            count = os.write(fd, remaining)
            if type(count) is not int or not 0 < count <= len(remaining):
                raise OSError("os.write returned an invalid progress count")
            row["written_bytes"] += count
        os.fsync(fd)
        row["fsynced"] = True
    except BaseException as exc:
        first, saved_tb = exc, exc.__traceback__
        errors.capture("write:" + str(path), exc)
    finally:
        if fd is not None:
            try:
                os.close(fd)
                row["closed"] = True
            except BaseException as exc:
                errors.capture("close:" + str(path), exc)
                if first is None:
                    first, saved_tb = exc, exc.__traceback__
    row["complete"] = row["written_bytes"] == len(data) and row["fsynced"] and row["closed"]
    if first is not None:
        raise first.with_traceback(saved_tb)
    return row


def read_file_bytes(path, errors, *, missing_ok=False, identity=False):
    handle = None
    faults = []
    chunks = []
    digest = hashlib.sha256() if identity else None
    try:
        handle = path.open("rb")
        for block in iter(lambda: handle.read(1048576), b""):
            if identity:
                digest.update(block)
            else:
                chunks.append(block)
    except BaseException as exc:
        faults.append(("read:" + str(path), exc, exc.__traceback__))
    finally:
        if handle is not None:
            try:
                handle.close()
            except BaseException as exc:
                faults.append(("read-close:" + str(path), exc, exc.__traceback__))
    if faults:
        # A disappearing /proc entry is expected only without any cleanup fault.
        expected_missing = missing_ok and len(faults) == 1 and isinstance(faults[0][1], (FileNotFoundError, ProcessLookupError))
        if not expected_missing:
            for phase, exc, saved_tb in faults:
                errors.capture(phase, exc)
        phase, exc, saved_tb = faults[0]
        raise exc.with_traceback(saved_tb)
    if identity:
        return {"bytes": path.stat().st_size, "sha256": digest.hexdigest()}
    return b"".join(chunks)


def file_identity(path, errors):
    return read_file_bytes(path, errors, identity=True)


def json_data(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def close_stream(handle, label, errors):
    state = {"flush": False, "fsync": False, "close": False}
    state["flush"], _ = errors.attempt(label + ":flush", handle.flush)
    state["fsync"], _ = errors.attempt(label + ":fsync", lambda: os.fsync(handle.fileno()))
    state["close"], _ = errors.attempt(label + ":close", handle.close)
    state["complete"] = all(state.values())
    return state


def retain_captured(out, stdout, stderr, errors, record, *, partial):
    captures = {}
    record['stage_wrapper_capture'] = captures
    for name, data in [('stdout', stdout), ('stderr', stderr)]:
        row = {'observed': data is not None, 'partial': partial, 'EOF_confirmed': not partial and data is not None, 'write_complete': False}
        captures[name] = row
        if data is None:
            continue
        if not isinstance(data, bytes):
            errors.capture('capture:' + name, TypeError('binary capture must be bytes or None'))
            continue
        path = out / ('stage-wrapper.' + name + '.log')
        row.update({'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
        ok, saved = errors.attempt('capture-write:' + name, lambda path=path, data=data: write_bytes(path, data, errors))
        row['write_complete'] = ok and saved['complete']


def capture_wrapper(argv, request, out, errors, record):
    started = time.monotonic()
    record['stage_wrapper_launch_attempted'] = True
    try:
        child = subprocess.run(argv, input=json.dumps(request).encode(), capture_output=True, timeout=165)
    except subprocess.TimeoutExpired as exc:
        errors.capture('stage-wrapper-timeout', exc)
        record.update({'stage_wrapper_timed_out': True, 'stage_wrapper_exit_code': None, 'stage_wall_seconds': time.monotonic() - started, 'owned_group_cleanup_confirmed': False})
        try:
            retain_captured(out, exc.stdout, exc.stderr, errors, record, partial=True)
        except BaseException as retention_error:
            errors.capture("timeout-retention", retention_error, propagated=True)
        raise
    retain_captured(out, child.stdout, child.stderr, errors, record, partial=False)
    if child.stdout is None or child.stderr is None:
        errors.capture('stage-wrapper-capture', RuntimeError('completed capture is missing a stream'))
    record.update({'stage_wrapper_timed_out': False, 'stage_wrapper_exit_code': child.returncode, 'stage_wall_seconds': time.monotonic() - started})
    errors.raise_first()
    return child


def main(P):
    errors = ErrorState()
    S = P["spec"]
    base = pathlib.Path(S["base"]); repo = base / "repo"; out = base / S["gate_directory"]
    assert base == pathlib.Path("/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/rust_stochastic_finite_ndu_candidate_v2")
    out.mkdir(exist_ok=False)
    def ident(path):
        return file_identity(path, errors)
    def dump(path, value):
        write_bytes(path, json_data(value), errors)
    def required(path, identity):
        assert ident(path) == identity, str(path)
    record = {"schema": "hepta.stochastic-finite-scientific-runner.retention.v2", "started_unix": time.time(), "source_freeze_sha256": S["freeze_sha256"], "scientific_reexecution": False, "cargo_or_tests_executed": False, "source_files": 148, "scientific_child_started": False}
    def persist():
        record.update(errors.snapshot())
        write_bytes(out / "FINAL_SCIENCE_RECEIPT.json", json_data(record), errors, exclusive=False)
    try:
        fpath=repo/S["freeze"];assert ident(fpath)["sha256"]==S["freeze_sha256"]
        freeze=json.loads(read_file_bytes(fpath,errors));expected={}
        for group in ("stage_files","inherited_scientific_sources","build_dependencies"):
         for rel,v in freeze[group].items():
          pin={k:v[k] for k in ("bytes","sha256")}
          assert rel not in expected or expected[rel]==pin
          expected[rel]=pin
        assert len(expected)==148
        before={rel:ident(repo/rel) for rel in expected};assert before==expected
        probe=pathlib.Path(P["binary"]["path"]);required(probe,{k:P["binary"][k] for k in ("bytes","sha256")})
        built=base/"build_gates_v1/FINAL_GATE_RECEIPT.json";required(built,P["build_receipt_identity"])
        br=json.loads(read_file_bytes(built,errors))
        assert br["all_build_gates_passed"] and br["scientific_execution"] is False
        assert len(br["stages"])==3 and all(x["wrapper_exit_code"]==0 and x["child_exit_code"]==0 and not x["source_changed"] for x in br["stages"])
        helper=out/"RUN_STAGE.py";write_bytes(helper,P["helper"].encode(),errors);ast.parse(P["helper"]);assert ident(helper)==P["helper_identity"]
        own=out/"SCIENCE_PIPELINE.py";write_bytes(own,P["pipeline"].encode(),errors);ast.parse(P["pipeline"])
        qout=out/"qualification_v1";assert not qout.exists()
        argv=[str(probe) if x=="ABSOLUTE_RETAINED_BINARY" else str(qout) if x=="NEW_EMPTY_OUTPUT_DIRECTORY" else x for x in freeze["qualification_argv"]]
        assert argv==["/usr/bin/python3","-B",str(repo/freeze["qualifier"]),"--binary",str(probe),"--output",str(qout)]
        assert freeze["scientific_limits"]["external_qualification_seconds"]==120 and freeze["scientific_limits"]["address_space_bytes"]==536870912 and freeze["scientific_limits"]["cpu_affinity_count"]==1
        req={**S,"name":"scientific-qualification","argv":argv,"timeout":120,"science":True}
        dump(out/"scientific-qualification.request.json",req)
        dump(out/"SOURCE_IDENTITIES_BEFORE.json",before)
        record.update({"runner":ident(own),"stage_runner":ident(helper),"binary_before":ident(probe),"build_receipt":{"path":str(built),**ident(built)},"argv":argv,"external_scientific_seconds":120,"individual_native_outer_seconds":45,"native_internal_milliseconds":30000,"native_max_operations":10000000})
        relative=next(x.split(":",2)[2] for x in read_file_bytes(pathlib.Path("/proc/self/cgroup"),errors).decode().splitlines() if x.startswith("0::"))
        cg=pathlib.Path("/sys/fs/cgroup")/relative.lstrip("/")
        record["outer_cgroup"]={"relative":relative,"memory_max":read_file_bytes(cg/"memory.max",errors).decode().strip(),"cpu_max":read_file_bytes(cg/"cpu.max",errors).decode().strip()}
        persist()
        record["scientific_child_launch_intent"]=True;record["scientific_child_started"]=None;persist()
        child=capture_wrapper(["/usr/bin/python3","-I","-S",str(helper)],req,out,errors,record)
        receipt=out/"scientific-qualification.receipt.json"
        if receipt.exists():
         sr=json.loads(read_file_bytes(receipt,errors))
         record["scientific_child_started"]=sr.get("process_started")
         record["stage_receipt"]={"path":str(receipt),**ident(receipt)}
         record["scientific_child_exit_code"]=sr.get("exit_code")
         record["stage_reported_first_error"]=sr.get("first_error")
         record["stage_reported_late_errors"]=sr.get("late_errors",[])
         assert sr.get("first_error") is None and sr.get("complete") is True
         assert sr["owned_group_cleanup"]["performed_before_artifact_reads"] and sr["owned_group_cleanup"]["live_descendants_after"]==[]
         assert not sr["source_changed"] and not sr["prior_input_changed"]
        else:raise RuntimeError("stage receipt absent; raw logs retained")
        after={rel:ident(repo/rel) for rel in expected};dump(out/"SOURCE_IDENTITIES_AFTER.json",after)
        record["sources_unchanged"]=after==before;record["binary_after"]=ident(probe)
        assert after==before and record["binary_after"]==record["binary_before"]
        files={str(p.relative_to(qout)):ident(p) for p in sorted(qout.rglob("*")) if p.is_file()} if qout.exists() else {}
        dump(out/"SCIENTIFIC_ARTIFACT_IDENTITIES.json",files);record["artifact_file_count"]=len(files)
        primary=qout/"QUALIFICATION.json"
        if primary.exists():
         q=json.loads(read_file_bytes(primary,errors));record["primary_report"]={"path":str(primary),**ident(primary)};record["qualification_passed"]=q.get("passed") is True
         record["fixed_counts"]={k:q.get(k) for k in ("valid_cases","malformed_cases","exact_policy_evaluations","decimal_policy_evaluations")}
        else:q={};record["qualification_passed"]=False
        record["passed"]=child.returncode==0 and sr["exit_code"]==0 and q.get("passed") is True and record["fixed_counts"]=={"valid_cases":26,"malformed_cases":22,"exact_policy_evaluations":36,"decimal_policy_evaluations":139}
        record["finished_unix"]=time.time();persist()
        print(json.dumps({k:record[k] for k in ("passed","stage_wrapper_exit_code","scientific_child_exit_code","qualification_passed","fixed_counts","primary_report","artifact_file_count")},sort_keys=True))
        if not record["passed"]:raise SystemExit(1)
    except BaseException as exc:
        errors.capture("pipeline", exc, propagated=True)
        record.update({"passed": False, "exception_type": type(errors.first).__name__, "exception": errors.first_error.get("message"), "finished_unix": time.time()})
        errors.attempt("exception-text", lambda: write_bytes(out / "exception.txt", errors.first_error.get("traceback", "traceback unavailable").encode(), errors))
        errors.attempt("failure-receipt", persist)
        record.update(errors.snapshot())
        # This channel is also best effort; its failure cannot replace the primary.
        errors.attempt("failure-stderr", lambda: print(json.dumps(record, allow_nan=False), file=sys.stderr))
        errors.raise_first()


if __name__ == '__main__':
    main(json.load(sys.stdin))

"""Four-slot bounded Range recovery; exact returned parts and one completed model."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import hashlib
from http.client import IncompleteRead
import os
from pathlib import Path
import stat
from origin_io import (canonical, digest, encoded, error_projection, identity_key,
                       parse, require, stable, sync_directory, write_all)
from resume_admission import admit_head, copy_verified_prefix, stream_identity
from resume_seed import MODEL, admit_prior, original_part_path
from resume_http import (Context, NetworkFault, head_asset, open_response,
                         original_error, read_response, retry_decision, transient, validate_response)

def _attempt(g, ctx):
    name = "returns/%s/window_%06d_attempt_%d.raw" % (
        ctx.row["rfilename"], ctx.index, ctx.attempt)
    path = g.root / name
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd = os.open(str(path), os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600)
    response = None
    retained = returned = 0
    read_calls = 0
    segments = []
    error = None
    seal_errors = []
    normal = False
    h = hashlib.sha256()
    expected = ctx.end - ctx.start + 1 if ctx.kind == "range" else ctx.row["size"]
    try:
        response = open_response(ctx)
        validate_response(ctx, response)
        while retained < expected:
            g.gate()
            requested = min(g.plan["network"]["read_bytes"], expected - retained)
            require(read_calls < g.plan["network"]["max_body_read_calls_per_attempt"],
                    "fixed per-attempt body-read bound")
            read_calls += 1
            g.increment("body_read_calls_started")
            raw, read_error = read_response(response, requested)
            require(type(raw) is bytes, "exact returned network bytes")
            g.increment("body_read_exception_partials" if read_error is not None
                        else "body_read_normal_returns")
            g.increment("body_bytes_returned", len(raw))
            returned += len(raw)
            if raw:
                offset = retained
                write_all(fd, raw)
                os.fsync(fd)
                require(os.pread(fd, len(raw), offset) == raw,
                        "complete returned-part write and byte readback")
                retained += len(raw)
                h.update(raw)
                g.add_payload(len(raw), new_network=True)
                segments.append({"offset": offset, "bytes": len(raw), "sha256": digest(raw),
                                 "read_requested": requested,
                                 "exception_partial": read_error is not None})
                g.increment("body_bytes_durable", len(raw))
            # Bounds, faults, and the next deadline are interpreted only after retention.
            require(len(raw) <= requested and retained <= expected,
                    "returned range payload extent")
            if read_error is not None:
                raise read_error
            if not raw:
                raise NetworkFault(IncompleteRead(b"", expected - retained), "early_EOF")
        g.gate()
        require(read_calls < g.plan["network"]["max_body_read_calls_per_attempt"],
                "fixed EOF-check read bound")
        read_calls += 1
        g.increment("body_read_calls_started")
        extra, read_error = read_response(response, 1)
        require(type(extra) is bytes, "exact EOF-check return")
        g.increment("body_read_exception_partials" if read_error is not None
                        else "body_read_normal_returns")
        g.increment("body_bytes_returned", len(extra))
        returned += len(extra)
        if extra:
            offset = retained
            write_all(fd, extra)
            os.fsync(fd)
            require(os.pread(fd, len(extra), offset) == extra, "extra return preserved")
            retained += len(extra)
            h.update(extra)
            g.add_payload(len(extra), new_network=True)
            g.increment("body_bytes_durable", len(extra))
            segments.append({"offset": offset, "bytes": len(extra),
                             "sha256": digest(extra), "read_requested": 1,
                             "exception_partial": read_error is not None})
        require(not extra, "exact response EOF")
        if read_error is not None:
            raise read_error
        normal = True
    except BaseException as exc:
        error = exc
        if not transient(exc):
            g.stop_new_requests("nonretryable attempt failure",
                                error_projection(original_error(exc)))
    finally:
        if response is not None:
            try:
                response.close()
            except BaseException as exc:
                seal_errors.append({"phase": "response_close", "error": error_projection(exc)})
                g.stop_new_requests("local part preservation failure", error_projection(exc))
                if error is None:
                    error = exc
        try:
            os.fsync(fd)
        except BaseException as exc:
            seal_errors.append({"phase": "part_fsync", "error": error_projection(exc)})
            g.stop_new_requests("local part preservation failure", error_projection(exc))
            if error is None:
                error = exc
        try:
            os.close(fd)
        except BaseException as exc:
            seal_errors.append({"phase": "part_close", "error": error_projection(exc)})
            g.stop_new_requests("local part preservation failure", error_projection(exc))
            if error is None:
                error = exc
    actual = None
    try:
        actual = stream_identity(path, g.plan["network"]["window_bytes"] + 1)
        require(actual == {"bytes": retained, "sha256": h.hexdigest()},
                "whole returned part independently read back")
        sync_directory(path.parent)
    except BaseException as exc:
        seal_errors.append({"phase": "part_final_readback", "error": error_projection(exc)})
        g.stop_new_requests("local part preservation failure", error_projection(exc))
        if error is None:
            error = exc
    private_error = None
    if error is not None:
        raw_error = original_error(error)
        private_error = g.private("transport_exception", encoded({
            "type": type(raw_error).__module__ + "." + type(raw_error).__qualname__,
            "message": str(raw_error), "context": ctx.public()}))
    record = {**ctx.public(), "path": name, "bytes_returned": returned,
              "bytes_durable": retained, "sha256": h.hexdigest(), "segments": segments,
              "body_read_calls_started": read_calls,
              "actual_file": actual, "normal_function_return": normal,
              "complete": normal and error is None and not seal_errors,
              "error": error_projection(original_error(error)) if error is not None else None,
              "private_error": private_error, "seal_errors": seal_errors}
    # A failed attempt is retained as its own immutable record, never overwritten by retry.
    g.put("attempts/%s/window_%06d_attempt_%d.json" %
          (ctx.row["rfilename"], ctx.index, ctx.attempt), record)
    g.event("BODY_ATTEMPT_SEALED", {
        **ctx.public(), "complete": record["complete"], "path": name,
        "bytes_returned": returned, "bytes_durable": retained,
        "sha256": h.hexdigest(), "error": record["error"], "seal_errors": seal_errors})
    if seal_errors and isinstance(error, NetworkFault):
        # Any local preservation problem makes the attempt nonretryable.
        raise RuntimeError("local returned-part preservation failed")
    return record, error

def _window(g, row, index, start, end, endpoint):
    records = list(g.prior_partials.get(index, ())) if row["rfilename"] == MODEL else []
    progress = sum(record["bytes_durable"] for record in records)
    require(0 <= progress < end-start+1, "strict admitted prior prefix only")
    for attempt in range(1, g.plan["network"]["max_attempts_per_window"] + 1):
        g.gate()
        ctx = Context(g, row, "GET", "range", index, attempt,
                      start=start + progress, end=end,
                      etag=endpoint["etag"], cdn_path=endpoint["cdn_path"])
        record, error = _attempt(g, ctx)
        records.append(record)
        if error is None:
            require(record["complete"], "complete normal range attempt")
            progress += record["bytes_durable"]
            require(progress == end - start + 1, "exact completed logical window")
            answer = {"asset": row["rfilename"], "index": index,
                      "start": start, "end": end, "bytes": progress, "attempts": records}
            g.put("windows/%s/window_%06d.json" % (row["rfilename"], index), answer)
            g.increment("range_windows_completed")
            return answer
        progress += record["bytes_durable"]
        require(progress <= end - start + 1, "bounded failed-window prefix")
        # A timeout after all bytes but before EOF is retained as failure; no empty range.
        if progress == end - start + 1:
            raise original_error(error)
        if not retry_decision(g, error, attempt):
            raise original_error(error)
    raise RuntimeError("fixed attempts exhausted")

def _guarded_window(g, *args):
    try:
        return _window(g, *args)
    except BaseException as exc:
        g.stop_new_requests("range window failed", error_projection(exc))
        raise

def parallel_windows(g, row, start, endpoint):
    width = g.plan["network"]["window_bytes"]
    all_ranges = [(i, a, min(a + width, row["size"]) - 1)
                  for i, a in enumerate(range(start, row["size"], width))]
    seed = dict(g.prior_windows) if row["rfilename"] == MODEL else {}
    ranges = [item for item in all_ranges if item[0] not in seed]
    results = dict(seed)
    next_index = 0
    first_error = None
    # Only four tasks can be outstanding; no unbounded queue of preauthorized requests.
    with ThreadPoolExecutor(max_workers=g.plan["network"]["max_connections"],
                            thread_name_prefix="fixed-range") as pool:
        active = {}
        while (not g.stop_event.is_set() and next_index < len(ranges)
               and len(active) < g.plan["network"]["max_connections"]):
            i, a, b = ranges[next_index]
            next_index += 1
            active[pool.submit(_guarded_window, g, row, i, a, b, endpoint)] = i
        while active:
            done, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in done:
                index = active.pop(future)
                try:
                    results[index] = future.result()
                except BaseException as exc:
                    if first_error is None:
                        first_error = exc
                    g.stop_new_requests("range scheduler failure", error_projection(exc))
            while (not g.stop_event.is_set() and next_index < len(ranges)
                   and len(active) < g.plan["network"]["max_connections"]):
                i, a, b = ranges[next_index]
                next_index += 1
                active[pool.submit(_guarded_window, g, row, i, a, b, endpoint)] = i
        # In-flight workers have sealed their actual prefixes before this function exits.
    g.put("RANGE_SET_%s.json" % row["rfilename"].replace(".", "_"), {
        "asset": row["rfilename"], "planned_windows": len(all_ranges),
        "prior_complete_indices": sorted(seed), "new_planned_windows": len(ranges),
        "submitted_windows": next_index, "completed_indices": sorted(results),
        "new_completed_indices": sorted(set(results)-set(seed)),
        "global_stop": g.stop_event.is_set(),
        "error": error_projection(first_error) if first_error is not None else None})
    if first_error is not None:
        raise first_error
    require(not g.stop_event.is_set() and len(results) == len(all_ranges),
            "complete exact range set")
    return [results[i] for i in range(len(all_ranges))]

def assemble(g, row, windows, initial_bytes):
    target = g.root / "assets" / (row["rfilename"] + ".partial")
    target.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    flags = os.O_RDWR | os.O_APPEND
    if initial_bytes == 0:
        flags |= os.O_CREAT | os.O_EXCL
    fd = os.open(str(target), flags, 0o600)
    count = initial_bytes
    try:
        require(os.fstat(fd).st_size == initial_bytes, "assembly starts at retained prefix")
        for window in windows:
            require(window["start"] == count, "contiguous logical window sequence")
            for record in window["attempts"]:
                part = original_part_path(g, record)
                with part.open("rb") as source:
                    before = os.fstat(source.fileno())
                    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                            and before.st_size == record["bytes_durable"],
                            "exact available retained attempt")
                    h = hashlib.sha256()
                    consumed = 0
                    while True:
                        g.gate()
                        raw = source.read(1048576)
                        if not raw:
                            break
                        write_all(fd, raw)
                        require(os.pread(fd, len(raw), count) == raw,
                                "assembled bytes read back before next input")
                        count += len(raw)
                        consumed += len(raw)
                        h.update(raw)
                        g.add_payload(len(raw), new_network=False)
                    after = os.fstat(source.fileno())
                os.fsync(fd)
                require(identity_key(before) == identity_key(after)
                        and identity_key(after) == identity_key(part.stat())
                        and consumed == record["bytes_durable"]
                        and h.hexdigest() == record["sha256"],
                        "exact retained part consumed without mutation")
            require(count == window["end"] + 1, "exact assembled window endpoint")
            g.event("WINDOW_ASSEMBLED", {"asset": row["rfilename"],
                    "index": window["index"], "complete_prefix_bytes": count})
        require(count == row["size"], "complete fixed asset extent")
    finally:
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    identity = stream_identity(target, row["size"], exact=row["size"])
    if "lfs" in row:
        require(identity["sha256"] == row["lfs"]["sha256"],
                "complete fixed LFS SHA256")
    else:
        raw = stable(target, 1048576)
        require(hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" +
                            raw).hexdigest() == row["blobId"], "fixed Git asset bytes")
    final = g.root / "assets" / row["rfilename"]
    require(not final.exists(), "one fresh complete asset")
    os.rename(target, final)
    sync_directory(final.parent)
    g.put("ASSET_%s.json" % row["rfilename"].replace("/", "_").replace(".", "_"),
          {"name": row["rfilename"], "path": str(final), **identity,
           "complete_fixed_identity_verified": True})
    g.increment("assets_completed")
    return identity

def run(g):
    api_raw = g.original_source["MODEL_API.original.json"]
    expected_api = g.plan["model"]["api_identity"]
    require({"bytes": len(api_raw), "sha256": digest(api_raw)} == expected_api,
            "original fixed public model API")
    api = parse(api_raw)
    rows = api["siblings"]
    p = g.plan["model"]
    require(api["id"] == p["repository"] and api["sha"] == p["revision"]
            and api["private"] is False and api["gated"] is False
            and len(rows) == 15 and sum(r["size"] for r in rows) == p["total_bytes"],
            "original fifteen public fixed assets")
    names = [r["rfilename"] for r in rows]
    require(len(set(names)) == 15 and all(not Path(n).is_absolute()
            and ".." not in Path(n).parts for n in names), "unique relative asset names")
    g.head_gate = admit_head(g)
    copy_verified_prefix(g)  # Full original prefix hash before ANY new HTTP operation.
    admit_prior(g)  # Every other previously returned part is also actually hashed before HTTP.
    existing = {r["name"]: r for r in p["small_reused"]}
    answers = {}
    for row in rows:
        name = row["rfilename"]
        g.gate()
        if name in existing:
            original = canonical(Path(p["old_asset_root"]) / name)
            raw = stable(original, 65536)
            saved = g.put_asset_raw(name, raw)
            expected = existing[name]
            require(saved == {"bytes": expected["bytes"], "sha256": expected["sha256"]}
                    and len(raw) == row["size"]
                    and hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" +
                                     raw).hexdigest() == row["blobId"],
                    "exact unchanged original small asset")
            answers[name] = saved
            g.increment("assets_completed")
        elif "lfs" in row:
            require(not (Path(p["old_asset_root"]) / name).exists(),
                    "no already-complete asset is duplicated")
            initial = g.plan["prefix"]["bytes"] if name == "model.safetensors" else 0
            if name == "model.safetensors":
                endpoint = {"etag": p["model_strong_etag"], "cdn_path": p["model_cdn_path"]}
            else:
                endpoint = head_asset(g, row)
            windows = parallel_windows(g, row, initial, endpoint)
            answers[name] = assemble(g, row, windows, initial)
        else:
            ctx = Context(g, row, "GET", "small", 0, 1, start=0, end=row["size"] - 1)
            record, error = _attempt(g, ctx)
            if error is not None:
                raise original_error(error)
            answers[name] = assemble(g, row, [{
                "start": 0, "end": row["size"] - 1, "index": 0, "attempts": [record]}], 0)
    actual_names = {x.relative_to(g.root / "assets").as_posix()
                    for x in (g.root / "assets").rglob("*") if x.is_file()}
    require(actual_names == set(names) and len(answers) == 15, "complete fifteen assets")
    require(identity_key(canonical(g.plan["prefix"]["path"]).stat()) == g.prefix_stat,
            "original prefix metadata remains unchanged")
    require(g.counts["range_windows_completed"] == 117
            and g.counts["assets_completed"] == 15
            and g.counts["small_open_admissions"] == 5
            and g.counts["head_open_admissions"] == 2,
            "fixed completed asset partition")
    answer = {"schema": "hepta.model-bounded-resume.assets.v1",
              "model_root": str(g.root / "assets"), "revision": p["revision"],
              "assets": answers, "members": 15,
              "reused_prefix_bytes": g.plan["prefix"]["bytes"],
              "old_bounded_run_body_bytes_reused": g.counts["prior_body_bytes_verified"],
              "old_bounded_run_status": "FAILED",
              "complete_model_windows_original_plus_new": 483,
              "new_range_windows_completed": g.counts["range_windows_completed"],
              "new_asset_bytes_expected": p["remaining_bytes"],
              "new_asset_bytes_durable": g.counts["new_asset_bytes_durable"],
              "models_created": 1, "model_imports": 0, "science_calls": 0,
              "all_fifteen_complete_fixed_hashes_verified": True,
              "old_failed_attempts_preserved": True}
    require(answer["new_asset_bytes_durable"] == p["remaining_bytes"],
            "no successful-path duplicate or missing network asset byte")
    g.put("ASSETS_COMPLETE.json", answer)
    return answer

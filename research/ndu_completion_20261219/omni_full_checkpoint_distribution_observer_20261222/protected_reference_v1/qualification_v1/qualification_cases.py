"""Fixed finite guard cases: real official bytes, explicitly synthetic OS/maps."""
import ast
import copy
import struct
import time
import traceback
from types import SimpleNamespace
from fixture_fs import FakeOS, patched
from fixture_reference import ReferenceFS, OUTPUT


def need(ok, code):
    if not ok:
        raise ValueError(code)


def base_objects(helper, fs, official):
    fixed = copy.deepcopy(official)
    fixed['protected_reference'] = copy.deepcopy(fs.proof)
    st = fs.nodes[helper.REFERENCE]
    known = {"owner": helper.NAME, "identity": dict(helper.IDENTITY), "stat": [
        st.st_dev, st.st_ino, st.st_mode, st.st_size, st.st_mtime_ns, st.st_ctime_ns]}
    distribution = {"version": helper.VERSION, "base": helper.BASE, "official": fixed["receipt"]}
    regions = [["10000000-10001000", "r-xp", "00000000", "08:00", "20"]]
    return fixed, distribution, known, regions


def alter_official(name, fixed, dist, known, helper):
    if name == "missing_official":
        fixed = None
    elif name == "distribution_missing":
        dist = None
    elif name == "known_missing":
        known = None
    elif name in {"wheel_name", "wheel_version", "wheel_url", "wheel_sha", "record_sha"}:
        key = {"wheel_name": "name", "wheel_version": "version", "wheel_url": "url",
               "wheel_sha": "sha256", "record_sha": "record_sha256"}[name]
        fixed["receipt"][key] = "wrong"
    elif name == "full_sha_false":
        fixed["receipt"]["full_sha_verified"] = False
    elif name == "record_row":
        fixed["rows"][helper.MEMBER] = {"bytes": 704288, "sha256": "0" * 64}
    elif name == "record_count":
        key = next(k for k in sorted(fixed["rows"]) if k not in {helper.MEMBER, helper.WHEEL["record_name"]})
        del fixed["rows"][key]
    elif name == "base":
        dist["base"] = "/wrong"
    elif name == "known_owner":
        known["owner"] = "wrong"
    elif name == "known_stat":
        known["stat"][-1] += 1
    return fixed, dist, known


def alter_maps(name, regions):
    rows = copy.deepcopy(regions)
    if name == "empty_regions":
        return []
    if name == "too_many_regions":
        return rows * 65
    if name == "bad_region_shape":
        rows[0].pop()
    edits = {"bad_region_ascii": (0, "1000000\u0660-10001000"),
        "wrong_device": (3, "08:01"), "wrong_inode": (4, "21"),
        "shared_permissions": (1, "r-xs"), "wx_permissions": (1, "rwxp"),
        "no_executable": (1, "r--p"), "reversed_address": (0, "10001000-10000000"),
        "bad_offset": (2, "000z"), "zero_inode": (4, "0")}
    if name in edits:
        column, value = edits[name]
        rows[0][column] = value
    return rows


def alter_elf(name, original):
    body = bytearray(original)
    if name in {"elf_magic", "elf_class", "elf_endian"}:
        body[{"elf_magic": 0, "elf_class": 4, "elf_endian": 5}[name]] ^= 1
    elif name in {"elf_type", "elf_machine"}:
        struct.pack_into("<H", body, 16 if name == "elf_type" else 18, 0)
    elif name == "elf_ph_extent":
        struct.pack_into("<Q", body, 32, len(body) + 1)
    elif name == "elf_sh_extent":
        struct.pack_into("<Q", body, 40, len(body) + 1)
        struct.pack_into("<HHH", body, 58, 64, 1, 0)
    else:
        offset, count = struct.unpack_from("<Q", body, 32)[0], struct.unpack_from("<H", body, 56)[0]
        loads = [offset + i * 56 for i in range(count)
                 if struct.unpack_from("<I", body, offset + i * 56)[0] == 1]
        need(loads, "fixture_expected_real_load_segment")
        if name == "elf_no_load":
            for pos in loads:
                struct.pack_into("<I", body, pos, 0)
        elif name == "elf_wx_load":
            struct.pack_into("<I", body, loads[0] + 4, 7)
        elif name == "elf_file_extent":
            struct.pack_into("<Q", body, loads[0] + 8, len(body) + 1)
        elif name == "elf_memory_extent":
            struct.pack_into("<Q", body, loads[0] + 16, (1 << 64) - 1)
        else:
            need(name == "official_elf", "unknown_elf_case")
    return bytes(body)


def narrow_owner(helper, fs, official, closure_text):
    parsed = ast.parse(closure_text)
    cls = next(n for n in parsed.body if isinstance(n, ast.ClassDef) and n.name == "LoadedClosure")
    names = {"_provider_cuda_copy", "_loaded", "_provider_system", "close"}
    methods = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in names]
    need({n.name for n in methods} == names, "exact_four_original_methods")
    scope = {"require": need, "Path": fs.path,
        "CUDA_COPY_NAME": helper.NAME, "CUDA_COPY_VERSION": helper.VERSION,
        "CUDA_COPY_PATH": helper.PROVIDER, "CUDA_COPY_REFERENCE": helper.REFERENCE,
        "verify_cuda_copy": helper.verify_copy, "identity": fs.legacy_identity,
        "snapshot": lambda p: fs.legacy_identity(p, 1)[1],
        "SYSTEM_ROOTS": tuple(fs.path(p) for p in
            ("/usr/lib", "/usr/lib64-nvidia", "/lib", "/usr/local/lib/python3.13"))}
    exec(compile(ast.Module(body=methods, type_ignores=[]), "fixed-loaded-closure-methods", "exec"), scope)
    kind = type("FiniteGuardOwner", (), {n: scope[n] for n in names})
    owner = kind()
    fixed, dist, known, regions = base_objects(helper, fs, official)
    owner.wheels = SimpleNamespace(cache={(helper.NAME, helper.VERSION): fixed}, wire_bytes=0, requests=[],
        output=fs.path(OUTPUT), protected_reference_attempts=[], retained_reference_bytes=704288)
    owner.distributions, owner.known = {helper.NAME: dist}, {helper.REFERENCE: known}
    owner.provider_cuda_copies, owner.checked, owner.trusted = {}, {}, {}
    owner.provider_system, owner.provider_devices = {}, {}
    owner.virtual_modules, owner.official_source_members = {}, {}
    owner.native_versions, owner.observations, owner.deadline = {}, [], 1.0
    return owner, regions


def integration(name, helper, fs, official, closure_text):
    owner, regions = narrow_owner(helper, fs, official, closure_text)
    context = {"stage": "mapped_file", "mapped_regions": regions}
    if name == "wrong_role":
        context["stage"] = "module_loop"
        return owner._provider_cuda_copy(helper.PROVIDER, fs.path(helper.PROVIDER), context)
    if name == "aliased_filename":
        filename = helper.PROVIDER.replace("/lib/", "/lib/./")
        return owner._loaded(filename, False, context)
    if name == "unknown_neighbor":
        path = helper.PROVIDER + ".unregistered"
        fs.nodes[path] = FakeOS._stat(fs.nodes[helper.PROVIDER].st_mode, 30, len(fs.body))
        fs.contents[path] = fs.body
        return owner._loaded(path, False, context)
    owner._loaded(helper.PROVIDER, False, context)
    need(set(owner.provider_cuda_copies) == {helper.PROVIDER}, "registered_exact_provider_role")
    if name == "close_hash_change":
        fs.contents[helper.PROVIDER] = bytes([fs.body[0] ^ 1]) + fs.body[1:]
    elif name == "repeat_stat_change":
        fs.nodes[helper.PROVIDER].st_mtime_ns += 1
        return owner._loaded(helper.PROVIDER, False, context)
    else:
        need(name == "mapped_register_close", "unknown_integration_case")
    result = owner.close()
    need(result["all_known_files_unchanged"] is True and
         set(result["official_byte_equivalent_provider_files"]) == {helper.PROVIDER},
         "original_close_registered_scope")
    return result


def rejected_directory_saved(name, fs, observation):
    path = fs.reference_parent
    st = fs.nodes[path]
    expected = {key: getattr(st, field) for key, field in (
        ("dev", "st_dev"), ("inode", "st_ino"), ("mode", "st_mode"),
        ("uid", "st_uid"), ("gid", "st_gid"), ("links", "st_nlink"),
        ("bytes", "st_size"), ("mtime_ns", "st_mtime_ns"), ("ctime_ns", "st_ctime_ns"))}
    phase = "recheck" if name.startswith("reference_recheck_") else "open"
    if name == "reference_recheck_uid":
        expected["uid"] = 1000
    elif name == "reference_recheck_write":
        expected["mode"] = 0o40775
    elif name == "reference_recheck_inode":
        expected["inode"] += 1
    ref = observation.get("reference", {})
    return (ref.get("directory_check") == {"path": path, "phase": phase, "stat": expected} and
            observation.get("stage") == "official_reference_gate" and "provider" not in observation)


def run_case(case, helper, body, official, proof, closure_text):
    name, group = case["name"], case["group"]
    fs = ReferenceFS(helper, body, name if group in {"verify", "reference_observation"} else "")
    original = helper.os, helper.Path, helper.time
    observation, error, unexpected_traceback = {}, None, None
    try:
        with patched(helper, fs):
            if group == "fixture":
                need(proof["member"] == helper.IDENTITY and proof["whole_wheel"]["sha256"] ==
                     helper.WHEEL["sha256"], "real_official_fixture")
            elif group == "elf":
                helper.elf(alter_elf(name, body))
            elif group == "integration":
                integration(name, helper, fs, official, closure_text)
            else:
                fixed, dist, known, regions = base_objects(helper, fs, official)
                fixed, dist, known = alter_official(name, fixed, dist, known, helper)
                if group == "maps":
                    regions = alter_maps(name, regions)
                helper.verify_copy(fixed, dist, known, regions, 1.0, observation, fs.registered())
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "notes": getattr(exc, "__notes__", [])}
        if case["accept"] or error["type"] != case["error_type"] or not error["message"].startswith(case["error_rule"]):
            unexpected_traceback = traceback.format_exc()
    accepted = error is None
    rule_ok = accepted if case["accept"] else (error is not None and
        error["type"] == case["error_type"] and error["message"].startswith(case["error_rule"]))
    if name in {"read_and_close_error", "reference_parent_close_error"}:
        rule_ok = rule_ok and any("provider_cuda_close_errors" in n and "fixture_close_error" in n
                                  for n in error.get("notes", []))
    checks = {"expected_classification": accepted == case["accept"], "first_error_rule": bool(rule_ok),
        "bounded_mock_descriptor_lifecycle": fs.lifecycle(),
        "helper_globals_restored": all(a is b for a, b in zip(original, (helper.os, helper.Path, helper.time)))}
    if group == "reference_observation":
        checks["rejected_directory_stat_saved"] = rejected_directory_saved(name, fs, observation)
    observed = {key: {k: v for k, v in observation.get(key, {}).items()
                     if k in {"stage", "identity", "reads", "eof", "descriptors_closed", "close_errors",
                              "directory_check", "read_calls", "requested_bytes", "returned_bytes",
                              "open_attempts", "open_returns", "close_attempts", "close_returns"}}
                for key in ("reference", "provider")}
    return {"case": name, "scope": group, "accepted": accepted, "checks": checks, "error": error,
        "unexpected_traceback": unexpected_traceback, "mock_reads": fs.reads,
        "mock_opened": len(fs.opened), "mock_close_attempts": len(fs.close_attempts),
        "mock_unclosed_after_injected_failure": len(fs.fds), "observed": observed,
        "real_provider_opened": False, "native_library_loaded": False}


def run_all(helper, body, official, proof, closure_text, plan, deadline, records):
    need(plan["cases"] == 78 and plan["checks"] == 318 and plan["expected_accepts"] == 5
         and plan["expected_rejects"] == 73 and len(plan["items"]) == 78, "fixed_case_plan")
    need(len({x["name"] for x in plan["items"]}) == 78, "unique_case_names")
    for case in plan["items"]:
        need(time.monotonic() < deadline, "qualification_program_deadline")
        records.append(run_case(case, helper, body, official, proof, closure_text))
    need(time.monotonic() < deadline, "qualification_return_deadline")
    return {"cases": len(records), "checks": sum(len(x["checks"]) for x in records),
        "accepted": sum(x["accepted"] for x in records), "rejected": sum(not x["accepted"] for x in records),
        "all_checks_true": all(all(x["checks"].values()) for x in records),
        "mock_reads": sum(x["mock_reads"] for x in records), "model_calls": 0,
        "provider_files_opened": 0, "native_library_loads": 0}

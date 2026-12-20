"""Independent saved-data assembly. Never imports or runs scientific modules."""
from pathlib import Path
from fractions import Fraction as F
import gc, hashlib, json, os, resource, shlex, signal, stat, sys, time, zlib

SCHEMA = "hepta.fixed677d.promise-staged-menu-assembly.v3"
SCIENCE = "hepta.fixed677d.promise-saved-driver.v3"
SUFFIX = "hepta.fixed677d.promise-visible-unknown-suffix.v1"
VIS = ("hidden_J", "J_visible_at_first_continuation")
MODES = ("declared_exact", "unknown_preaction_error_rate")
LAST = "replay_J_visible_at_first_continuation_unknown_preaction_error_rate.json.gz"
BULKS = tuple("catalog_"+v+"_"+p+".json.gz" for v in VIS for p in ("p64", "all_A")) + tuple(
    "replay_"+v+"_"+m+".json.gz" for v in VIS for m in MODES)
PUBLIC_FIELDS = (
    "profile", "promise_process_id", "promise_family_id", "domain", "policy_root_key_hex",
    "phase", "remaining_refines", "pending_action", "public_event_schema", "public_event_sha256",
    "evaluator_information", "column_revealed_to_evaluator", "revealed_column_id",
    "probability_mode", "probability_A", "probability_A_interval", "initial_quality_commitment",
    "promise_value", "promise_intervals", "promise_measure", "promise_status",
    "evaluator_posterior", "evaluator_posterior_intervals", "recursive_value_intervals",
    "source_conditional_law_is_interface_assumption", "source_cost_and_physical_duration",
    "terminal_truth_observed", "new_recursive_operator_calls_during_episode", "permissions")
PRIVATE_FIELDS = ("private_column_id", "private_column_promise", "preaction_source_outcome",
    "preaction_source_call_cap", "source_result", "source_word", "source_error", "native",
    "inner", "private_key_for_promise", "execution_mode")
CAPS = {name: 4 << 20 for name in BULKS}
CAPS.update({"source.original.py": 65536, "input.original.json": 65536,
             "REPORT.json": 262144, "RECEIPT.json": 65536, "ARTIFACT_MANIFEST.json": 65536})
READS, CHECKS, START, CPU, PUBLISH, PHASE_COUNT = [], 0, None, None, False, 0


class Limited(Exception):
    pass


def check(ok, reason):
    global CHECKS
    CHECKS += 1
    if START is not None:
        wall, cpu = (96, 85) if PUBLISH else (90, 80)
        if time.monotonic()-START > wall or time.process_time()-CPU > cpu or CHECKS > 5000000:
            raise Limited("shared_saved_data_budget")
    if not ok:
        raise ValueError(reason)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}


def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            check(k not in out, "duplicate_json_key")
            out[k] = v
        return out
    return json.loads(raw, object_pairs_hook=pairs,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_json")))


def frac(words):
    check(type(words) is list and len(words) == 2 and all(type(x) is str for x in words),
          "rational_pair_words")
    check(all(1 <= len(x) <= 620 for x in words), "bounded_rational_words")
    a, b = map(int, words)
    check(b > 0 and max(abs(a).bit_length(), b.bit_length()) <= 2048, "rational_domain")
    return F(a, b)


def qualities(words):
    q = tuple(map(frac, words))
    check(len(q) == 4 and all(0 <= x <= 1 for x in q), "four_quality_domain")
    return q


def fp(value):
    return [str(value.numerator), str(value.denominator)]


def stamp(s):
    return tuple(getattr(s, k) for k in ("st_dev", "st_ino", "st_size", "st_mode",
                 "st_mtime_ns", "st_ctime_ns", "st_nlink"))


def read(path, pin, cap=4 << 20):
    check(path.is_absolute() and path.resolve() == path and not path.is_symlink(),
          "fixed_physical_input")
    check(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= cap, "input_cap")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        before = os.fstat(f.fileno())
        check(stat.S_ISREG(before.st_mode) and before.st_size == pin["bytes"], "regular_input")
        raw = f.read(cap+1)
        after = os.fstat(f.fileno())
    check(stamp(before) == stamp(after) == stamp(path.lstat()), "input_stable")
    check(ident(raw) == {k: pin[k] for k in ("bytes", "sha256", "git_blob")}, "input_identity")
    READS.append((path, pin, cap, stamp(before)))
    return raw


def configure():
    global START, CPU
    START, CPU = time.monotonic(), time.process_time()
    check(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16),
          "fixed_local_CPython31216")
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(98)
    signal.signal(signal.SIGXCPU, lambda *_: (_ for _ in ()).throw(Limited("CPU_soft_limit")))
    observed = {}
    for name, kind, soft, hard in (
        ("AS", resource.RLIMIT_AS, 1 << 30, 1 << 30), ("CPU", resource.RLIMIT_CPU, 90, 91),
        ("FSIZE", resource.RLIMIT_FSIZE, 4 << 20, 4 << 20),
        ("NOFILE", resource.RLIMIT_NOFILE, 48, 48), ("CORE", resource.RLIMIT_CORE, 0, 0)):
        old_s, old_h = resource.getrlimit(kind)
        h = hard if old_h == resource.RLIM_INFINITY else min(old_h, hard)
        s = min(soft, h) if old_s == resource.RLIM_INFINITY else min(old_s, soft, h)
        resource.setrlimit(kind, (s, h))
        observed[name] = list(resource.getrlimit(kind))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    return {"python": sys.version, "executable": sys.executable, "limits": observed,
            "affinity": sorted(os.sched_getaffinity(0)), "nice": os.getpriority(os.PRIO_PROCESS, 0),
            "self_alarm_seconds": 98, "child_processes": 0, "cgroup_enforced": False,
            "external_watchdog_enforced": False}


class Output:
    def __init__(self, root):
        check(root.is_absolute() and root.parent.resolve() == root.parent
              and not root.exists() and not root.is_symlink(), "fresh_output_directory")
        root.mkdir(mode=0o700)
        self.root, self.rows, self.total = root, {}, 0

    def save(self, name, raw):
        check(name in CAPS and name not in self.rows and len(raw) <= CAPS[name]
              and self.total+len(raw) <= 28 << 20, "bounded_create_only_output")
        p = self.root/name
        with p.open("xb") as f:
            check(f.write(raw) == len(raw), "whole_write")
            f.flush()
            os.fsync(f.fileno())
        check(p.read_bytes() == raw, "whole_readback")
        self.rows[name] = ident(raw)
        self.total += len(raw)

    def json(self, name, value):
        self.save(name, canonical(value))

    def finish(self, complete):
        self.json("ARTIFACT_MANIFEST.json", {"schema": SCHEMA+".manifest", "complete": complete,
            "complete_scope": "staged_saved_menu_only", "original_one_shot_exit_code": 2,
            "files": [{"name": n, **v} for n, v in sorted(self.rows.items())],
            "manifest_excludes_itself": True, "total_before_manifest": self.total,
            "success_file_count": len(CAPS), "caps": CAPS, "joint_cap": 28 << 20})
        check({p.name for p in self.root.iterdir() if p.is_file() and not p.is_symlink()}
              == set(self.rows) and all(p.is_file() and not p.is_symlink()
              for p in self.root.iterdir()), "final_exact_namespace")
        check(not complete or set(self.rows) == set(CAPS), "all13_complete_outputs")


def prefix(role, spec, data_root):
    root, pins = Path(spec["root"]), spec["files"]
    count, exit_code = (19, 2) if role == "original" else (16, 0)
    check(type(pins) is list and len(pins) == count and len({p["path"] for p in pins}) == count,
          "exact_prefix_pin_count")
    files, dirs = set(), set()
    for p, ds, ns in os.walk(root, followlinks=False):
        for n in ds:
            x = Path(p)/n
            check(not x.is_symlink(), "prefix_no_directory_symlink")
            dirs.add(x.relative_to(root).as_posix())
        files.update((Path(p)/n).relative_to(root).as_posix() for n in ns)
    check(files == {p["path"] for p in pins} and dirs == {"source_originals"}, "prefix_namespace")
    raw, observed_identities = {}, {}
    for pin in pins:
        name = pin["path"]
        check(not Path(name).is_absolute() and ".." not in Path(name).parts, "relative_member")
        value = read(root/name, pin)
        observed_identities[name] = ident(value)
        if not name.endswith(".gz"):
            raw[name] = value
        del value
    manifest = parse(raw["ARTIFACT_MANIFEST.json"])
    rows = {p["name"]: p for p in manifest["files"]}
    check(len(rows) == len(manifest["files"]) == count-1
          and set(rows) == files-{"ARTIFACT_MANIFEST.json"}, "complete_prefix_manifest_rows")
    for name, p in rows.items():
        check(observed_identities[name] == {k: p[k] for k in ("bytes", "sha256", "git_blob")},
              "every_prefix_original_exact")
    total = sum(x["bytes"] for x in observed_identities.values())
    check(total-len(raw["ARTIFACT_MANIFEST.json"]) == manifest["total_before_manifest"],
          "prefix_bytes_sum")
    source, inp = ident(raw["source.original.py"]), ident(raw["input.original.json"])
    check(source == spec["producer_source"] and inp == spec["producer_input"], "producer_identity")
    normal_pin = spec["normal"]
    normal = parse(read(Path(normal_pin["path"]), normal_pin, 32768))
    check(normal["terminal"]["exit_code"] == exit_code and
          normal["request"]["login"] is False and normal["request"]["shell"] == "bash",
          "actual_normal_terminal")
    stdout = parse(normal["terminal"]["output"].encode())
    check(stdout["namespace_verified"] is True and stdout["files"] == count
          and stdout["bytes"] == total and stdout["complete"] == (role == "suffix"),
          "actual_normal_namespace_stdout")
    argv = shlex.split(normal["request"]["cmd"])
    check(len(argv) == 11 and argv[:5] == [spec["python"], "-I", "-S", "-B", "-u"]
          and argv[5] == str(root.parent/"promise_saved_driver.py")
          and argv[6:8] == [source["sha256"], inp["sha256"]]
          and argv[8:] == [data_root, str(root), "SAVED_ONLY_NO_MODEL"], "normal_exact_source_input_argv")
    result, receipt = parse(raw["RESULT.json"]), parse(raw["RECEIPT.json"])
    if role == "original":
        check(manifest["complete"] is False and result["complete"] is False
              and receipt["complete"] is False and receipt["program_exit_code"] == 2
              and result["status"] == "UNKNOWN_PARTIAL", "original_exit2_stays_failure")
        c = result["counters"]
        check(c["catalogs_returned"] == 4 and c["replays_returned"] == 70
              and c["replayed_events"] == 8890 and c["bulk_files_written"] == 7
              and c["public_alias_comparisons"] == 8382, "original_only66_published")
    else:
        check(manifest["complete"] is True and result["complete"] is True
              and receipt["complete"] is True and receipt["program_exit_code"] == 0
              and result["status"] == "SUFFIX_SAVED_EVENT_BRIDGE_VERIFIED"
              and manifest["execution_unit_profile"] == result["execution_unit_profile"] == SUFFIX
              and manifest["complete_scope"] == result["complete_scope"] == "suffix_unit_only",
              "independently_complete_suffix_only")
        c = result["counters"]
        check(c["catalogs_returned"] == 2 and c["replays_returned"] == 22
              and c["replayed_events"] == 2794 and c["bulk_files_written"] == 3
              and c["adapter_after_checks"] == c["catalog_byte_comparisons"] == 2
              and c["public_alias_comparisons"] == 2794, "complete22_suffix_menu")
    return raw, rows, parse(raw["input.original.json"]), result, receipt


def phase(label, name):
    global PHASE_COUNT
    PHASE_COUNT += 1
    check(PHASE_COUNT <= 16, "bounded_stderr_phase_records")
    row = {"phase": label, "bulk": name, "phase_record": PHASE_COUNT,
           "cpu_seconds": time.process_time()-CPU, "wall_seconds": time.monotonic()-START,
           "ru_maxrss_kib_process_high_water_not_cgroup": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    line = json.dumps(row, sort_keys=True, separators=(",", ":"))+"\n"
    check(len(line.encode()) <= 512, "bounded_phase_line")
    sys.stderr.write(line)
    sys.stderr.flush()


def decode_bulk(raw, row):
    check(len(raw) <= 4 << 20 and raw[:2] == b"\x1f\x8b" and raw[4:8] == b"\0"*4,
          "original_gzip_mtime0")
    decoder = zlib.decompressobj(31)
    decoded = decoder.decompress(raw, (12 << 20)+1)
    check(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
          and len(decoded) <= 12 << 20, "bounded_full_single_member_CRC")
    check(ident(decoded) == row["decoded"] and row["decoded_cap_bytes"] == 12 << 20
          and row["encoding"] == {"format": "gzip", "compresslevel": 1, "mtime": 0,
                                  "single_member": True, "full_original_roundtrip_equal": True},
          "full_decoded_identity_and_original_encoding")
    return parse(decoded)


def row_key(row):
    d = row["key_index"]
    check(set(d) == {"kind", "public_frame_bytes", "public_frame_sha256", "action", "disclosed_column"}
          and hashlib.sha256(canonical(d)).hexdigest() == row["state_id"], "descriptor_index")
    return (d["kind"], d["public_frame_sha256"], d["action"], d["disclosed_column"])


def table_checks(table, private, columns):
    rows = {r["state_id"]: r for r in table}
    check(len(rows) == len(table) <= 512, "unique_bounded_promise_table")
    by_key, qmap, post, incoming, means, visiting = {}, {}, {}, {}, {}, set()
    for token, r in rows.items():
        key = row_key(r)
        check(key not in by_key and key[0] in ("BEGIN", "ACTION", "OBSERVE", "TERMINAL"),
              "unambiguous_fixed_descriptor_lookup")
        by_key[key] = r
        qmap[token] = qualities(r["conditional_quality"])
        check(0 < frac(r["reach"]) <= 1, "physical_reach_domain")
        post[token] = {j: frac(p) for j, p in r["posterior"]}
        check(len(post[token]) == len(r["posterior"]) and set(post[token]) <= set(columns)
              and all(p > 0 for p in post[token].values()) and sum(post[token].values(), F()) == 1,
              "full_conditional_column_posterior")
        check(not private or (key[3] in columns and post[token] == {key[3]: F(1)}),
              "private_exact_condition_on_J")
        if private or key[0] in ("ACTION", "TERMINAL"):
            check(r["recursive_values"] == {}, "no_extra_economic_phase")
    def mean(token, depth=0):
        check(depth <= 5 and token not in visiting, "finite_acyclic_promise_graph")
        if token in means:
            return means[token]
        visiting.add(token)
        r, q = rows[token], qmap[token]
        edges = [(c, frac(p)) for c, p in r["children"]]
        if edges:
            check(not r["terminal_support"] and all(c in rows and p > 0 for c, p in edges)
                  and sum((p for _, p in edges), F()) == 1, "physical_conditional_child_law")
            for m in range(4):
                check(sum((p*qmap[c][m] for c, p in edges), F()) == q[m], "quality_tower")
            for j in columns:
                check(sum((p*post[c].get(j, F()) for c, p in edges), F()) == post[token].get(j, F()),
                      "posterior_tower")
            value = sum((p*mean(c, depth+1) for c, p in edges), F())
        else:
            check(r["key_index"]["kind"] == "TERMINAL" and r["terminal_support"], "terminal_support")
            support = [(frac(x["probability"]), qualities(x["quality"]), frac(x["net_q32_reward"]))
                       for x in r["terminal_support"]]
            check(all(p > 0 and 0 <= z <= 1 for p, _, z in support)
                  and sum((p for p, _, _ in support), F()) == 1, "complete_settlement_law")
            for m in range(4):
                check(sum((p*v[m] for p, v, _ in support), F()) == q[m], "terminal_conditional_quality")
            for _, v, z in support:
                gross = sum(v, F())/8+min(v)/2
                check(any(abs(z-(gross-F(fee, 64))) <= F(1, 1 << 33) for fee in (10, 15, 19)),
                      "original_net_Q32_one_fee_only")
            value = sum((p*z for p, _, z in support), F())
        if not private and r["key_index"]["kind"] in ("BEGIN", "OBSERVE"):
            vals = r["recursive_values"]
            check(set(vals) == {"mean", "recursive_mean_variance", "implicit_cubic_q8over9"}
                  and list(map(frac, vals["mean"])) == [value, value], "saved_mean_tower")
            for interval in vals.values():
                lo, hi = map(frac, interval)
                check(0 <= lo <= hi <= 1, "stored_recursive_interval_domain_only")
        visiting.remove(token)
        means[token] = value
        return value
    for token, r in rows.items():
        mean(token)
        for child, p in r["children"]:
            incoming[child] = incoming.get(child, F())+frac(r["reach"])*frac(p)
    for token, r in rows.items():
        check((r["key_index"]["kind"] == "BEGIN" and token not in incoming)
              or incoming.get(token) == frac(r["reach"]), "all_physical_incoming_mass")
    del mean  # Break the recursive closure cycle before returning retained row lookups.
    return by_key


def catalogue(value, visibility, endpoint, expected_graphs, floors):
    check(value["visibility"] == visibility and value["record_visibility"] == "private_audit_only"
          and value["new_recursive_evaluations"] == 0 and value["hashes_are_indices_only"] is True
          and value["actual_random_source_or_physical_clock_verified"] is False, "catalogue_scope")
    check(value["summary"]["input_graphs"] == expected_graphs, "all22_original_graph_bindings")
    families, order = {}, {}
    for family in value["families"]:
        key = family["domain"], family["policy_root_key_hex"]
        check(key not in families and key in floors and qualities(family["original_kappa"]) == floors[key],
              "original32_floors_per_domain")
        probability = frac(family["probability_A"])
        check(0 < probability <= 1 and (endpoint != "all_A" or probability == 1), "catalogue_probability")
        columns = family["columns"]
        check(len(columns) in (1, 2) and len(set(columns)) == len(columns)
              and len(family["saved_column_bindings"]) == len(columns), "full_column_support")
        public = table_checks(family["tables"]["public"], False, columns)
        private = table_checks(family["tables"]["private"], True, columns)
        roots = [r for r in family["tables"]["public"] if r["state_id"] == family["root_state_id"]]
        check(len(roots) == 1 and frac(roots[0]["reach"]) == 1
              and all(a >= b for a, b in zip(qualities(roots[0]["conditional_quality"]), floors[key])),
              "root_physical_mean_floors")
        for j, pin in zip(columns, family["saved_column_bindings"]):
            check(pin["sha256"] not in order, "one_graph_per_column")
            order[pin["sha256"]] = (*key, j)
        families[key] = (family, public, private, roots[0])
    check(set(families) == set(floors) and len(families) == 16 and len(order) == 22,
          "two_domains_eight_roots_22_columns")
    return families, [order[p["sha256"]] for p in expected_graphs]


def replay_checks(value, visibility, mode, low, high, catalog_id, expected_order, signatures):
    check(value["schema"] == SCIENCE+".replays" and value["record_visibility"] == "private_audit_only"
          and value["new_model_or_entropy_calls"] == 0 and len(value["columns"]) == 22,
          "whole_replay_bulk")
    views, used, aliases, total = value["public_views"], set(), {}, 0
    for token, v in views.items():
        check(set(v) == set(PUBLIC_FIELDS) and not any(k in v for k in PRIVATE_FIELDS)
              and hashlib.sha256(canonical(v)).hexdigest() == token, "public_whitelist_and_identity")
    actual_order = []
    for column in value["columns"]:
        key = column["domain"], column["policy_root_key_hex"]
        family, public, private, root = low[key]
        all_a, hi_public, hi_private, _ = high[key]
        cid = column["column_id"]
        actual_order.append((*key, cid))
        check(column["catalog_id"] == catalog_id and column["probability_mode"] == mode
              and column["original_kappa"] == family["original_kappa"]
              and column["deployment"] is False and column["terminal_truth_observed"] is False
              and column["physical_source_probabilities_verified"] is False
              and column["new_model_or_decoder_or_entropy_calls"] == column["new_recursive_calls_during_replay"] == 0,
              "column_scope")
        events = column["events"]
        check(len(events) == 127, "all127_events")
        counts, physical = {}, []
        for i, event in enumerate(events):
            check(event["event_for_audit_only"] == i and event["private_column_id"] == cid
                  and event["record_visibility"] == "private_audit_only", "ordered_private_audit")
            v = views[event["public_view_id"]]
            used.add(event["public_view_id"])
            kind, action, frame = event["kind"], event["action"], event["public_event_sha256"]
            counts[kind] = counts.get(kind, 0)+1
            reveal = visibility == "J_visible_at_first_continuation" and v["remaining_refines"] < 2
            disclosed = cid if reveal else None
            check(v["remaining_refines"] in {"BEGIN": (2,), "ACTION": (1, 2),
                  "OBSERVE": (1,), "TERMINAL": (0, 1, 2)}.get(kind, ())
                  and v["column_revealed_to_evaluator"] == reveal
                  and v["revealed_column_id"] == disclosed and v["evaluator_information"] == visibility
                  and v["probability_mode"] == mode and v["domain"] == key[0]
                  and v["policy_root_key_hex"] == key[1] and v["promise_family_id"] == family["family_id"]
                  and v["promise_process_id"] == catalog_id
                  and v["public_event_sha256"] == frame and v["phase"] == event["phase"],
                  "same_declared_observation_and_reveal_time")
            action_key = action if kind == "ACTION" else None
            pk = (kind, frame, action_key, disclosed)
            jk = (kind, frame, action_key, cid)
            lo, private_row = public[pk], private[jk]
            check(event["private_column_promise"] == private_row["conditional_quality"],
                  "private_exact_promise_not_public")
            check(v["initial_quality_commitment"] == family["original_kappa"]
                  and v["promise_measure"] == "original physical law; never risk-tilted"
                  and v["source_conditional_law_is_interface_assumption"] is True
                  and v["source_cost_and_physical_duration"] is None
                  and v["terminal_truth_observed"] is False
                  and v["new_recursive_operator_calls_during_episode"] == 0
                  and v["permissions"] == "DENY_ALL", "physical_promise_and_scope")
            if mode == "declared_exact":
                check(v["promise_value"] == lo["conditional_quality"] and
                      v["promise_intervals"] == [[x, x] for x in lo["conditional_quality"]]
                      and v["evaluator_posterior"] == lo["posterior"]
                      and v["evaluator_posterior_intervals"] == [[j, p, p] for j, p in lo["posterior"]]
                      and v["probability_A"] == family["probability_A"]
                      and v["probability_A_interval"] == [family["probability_A"]]*2
                      and v["recursive_value_intervals"] == lo["recursive_values"], "exact_public_law_view")
            else:
                check(all(v[k] is None for k in ("promise_value", "probability_A",
                      "evaluator_posterior", "recursive_value_intervals")), "unknown_rate_no_point")
                hi = hi_public.get(pk)
                if hi is None:
                    check(disclosed is not None and pk in hi_private, "zero_endpoint_conditional_limit")
                    hi = hi_private[pk]
                qlo, qhi = qualities(lo["conditional_quality"]), qualities(hi["conditional_quality"])
                expected = [[fp(min(a, b)), fp(max(a, b))] for a, b in zip(qlo, qhi)]
                pl, ph = {j: frac(p) for j, p in lo["posterior"]}, {j: frac(p) for j, p in hi["posterior"]}
                post = [[j, fp(min(pl.get(j, F()), ph.get(j, F()))),
                         fp(max(pl.get(j, F()), ph.get(j, F())))] for j in family["columns"]]
                check(v["promise_intervals"] == expected and v["evaluator_posterior_intervals"] == post
                      and v["probability_A_interval"] == [family["probability_A"], ["1", "1"]],
                      "same_fixed_parameter_endpoint_envelope")
                check(hi_private[jk]["conditional_quality"] == private_row["conditional_quality"],
                      "private_quality_independent_of_error_probability")
            alias = (*key, kind, frame, action, disclosed)
            check(aliases.setdefault(alias, event["public_view_id"]) == event["public_view_id"],
                  "same_public_information_same_view")
            physical.append((kind, action, event["phase"], frame, cid, event["private_column_promise"]))
            total += 1
        check(counts == {"BEGIN": 1, "ACTION": 45, "OBSERVE": 8, "TERMINAL": 73}, "full_event_kind_counts")
        physical_bytes = canonical(physical)
        check(signatures.setdefault((*key, cid), physical_bytes) == physical_bytes,
              "same_four_replay_physical_sequences_full_bytes")
        check(column["root_quality"] == (root["conditional_quality"] if mode == "declared_exact" else None)
              and column["root_quality_intervals"] == views[events[0]["public_view_id"]]["promise_intervals"],
              "same_root_quality_scope")
    check(actual_order == expected_order and used == set(views) and total == 2794,
          "all22_original_columns_no_unused_public_export")
    return {"visibility": visibility, "probability_mode": mode, "columns": 22,
            "events": total, "public_views": len(views), "all_physical_promise_checks": True}


def main():
    global PUBLISH
    runtime = configure()
    out, complete, error, report = None, False, None, {}
    try:
        check(len(sys.argv) == 4, "argv_sourceSHA_inputSHA_output")
        source_path = Path(__file__).resolve()
        input_path = source_path.parent/"INPUT.json"
        source_stamp, input_stamp = stamp(source_path.stat()), stamp(input_path.stat())
        source, inp_raw = source_path.read_bytes(), input_path.read_bytes()
        check(len(source) <= 65536 and len(inp_raw) <= 65536 and
              ident(source)["sha256"] == sys.argv[1] and ident(inp_raw)["sha256"] == sys.argv[2],
              "source_input_exact")
        spec = parse(inp_raw)
        check(spec["schema"] == SCHEMA+".input" and spec["root_is_sole_launcher"] is True,
              "fixed_independent_data_profile")
        out = Output(Path(sys.argv[3]))
        out.save("source.original.py", source)
        out.save("input.original.json", inp_raw)
        old, oldrows, oldspec, oldresult, oldreceipt = prefix("original", spec["original"], spec["data_root"])
        new, newrows, newspec, newresult, newreceipt = prefix("suffix", spec["suffix"], spec["data_root"])
        comparable = dict(newspec)
        comparable.pop("suffix_profile")
        comparable.pop("prior_prefix")
        comparable["output_caps"] = oldspec["output_caps"]
        check(comparable == oldspec and oldspec["modules"] == spec["six_modules"],
              "same_complete_original_inputs_and_six_modules")
        for module, pin in spec["six_modules"].items():
            name = "source_originals/"+module+".py"
            check(old[name] == new[name] and ident(old[name]) == {k: pin[k]
                  for k in ("bytes", "sha256", "git_blob")}, "six_module_full_bytes")
        for endpoint in ("p64", "all_A"):
            name = "catalog_J_visible_at_first_continuation_"+endpoint+".json.gz"
            original_raw = read(Path(spec["original"]["root"])/name, oldrows[name])
            suffix_raw = read(Path(spec["suffix"]["root"])/name, newrows[name])
            check(original_raw == suffix_raw and oldrows[name] == newrows[name],
                  "both_rebuilt_catalogues_full_byte_equality")
            del original_raw, suffix_raw
        comparison = parse(new["prior_catalog_comparison.json"])
        check(comparison["complete"] is True and len(comparison["rows"]) == 2
              and comparison["prior_one_shot_exit_code"] == 2
              and comparison["prior_manifest_git"] == ident(old["ARTIFACT_MANIFEST.json"])["git_blob"],
              "bound_suffix_comparison_record")
        data_root = Path(spec["data_root"])
        data = {}
        for role, pin in oldspec["metadata"].items():
            data[role] = read(data_root/pin["path"], pin, 2 << 20)
        for pin in oldspec["graphs"]:
            read(data_root/pin["path"], pin)
        audit = parse(data["audit"])
        floors = {(r["domain"], r["root_public_key"]): qualities(r["original_kappa"]) for r in audit["roots"]}
        check(len(floors) == len(audit["roots"]) == 16, "full_original_floor_table")
        expected_graphs = [{k: p[k] for k in ("bytes", "sha256", "git_blob")} for p in oldspec["graphs"]]
        catalog_report, replay_report, signatures, order = [], [], {}, None
        for v in VIS:
            # Only this visibility's two catalogues remain live. Prefix gzip bytes
            # are reopened one bulk at a time with their complete identity checks.
            catalogues = {}
            for endpoint in ("p64", "all_A"):
                name = "catalog_"+v+"_"+endpoint+".json.gz"
                raw = read(Path(spec["original"]["root"])/name, oldrows[name])
                phase("before_catalogue_parse", name)
                obj = decode_bulk(raw, oldrows[name])
                phase("after_catalogue_parse", name)
                families, this_order = catalogue(obj, v, endpoint, expected_graphs, floors)
                check(order is None or order == this_order, "same_original_column_order")
                order = this_order
                catalogues[endpoint] = (families, obj["catalog_id"])
                catalog_report.append({"visibility": v, "endpoint": endpoint,
                                       "catalog_id": obj["catalog_id"], "families": len(families)})
                out.save(name, raw)
                del obj, raw
            for mode in MODES:
                name = "replay_"+v+"_"+mode+".json.gz"
                stage = "suffix" if name == LAST else "original"
                row = newrows[name] if name == LAST else oldrows[name]
                raw = read(Path(spec[stage]["root"])/name, row)
                phase("before_replay_parse", name)
                obj = decode_bulk(raw, row)
                phase("after_replay_parse", name)
                replay_report.append(replay_checks(obj, v, mode, catalogues["p64"][0],
                    catalogues["all_A"][0], catalogues["p64"][1], order, signatures))
                out.save(name, raw)
                del obj, raw
            del catalogues, families
            gc.collect()
        check(len(catalog_report) == 4 and sum(r["columns"] for r in replay_report) == 88
              and sum(r["events"] for r in replay_report) == 11176 and len(signatures) == 22,
              "complete_staged_unique_menu")
        for path, pin, cap, before in tuple(READS):
            count = len(READS)
            read(path, pin, cap)
            check(READS[-1][3] == before, "all_input_before_after")
            del READS[count:]
        check(source_path.read_bytes() == source and input_path.read_bytes() == inp_raw
              and stamp(source_path.stat()) == source_stamp and stamp(input_path.stat()) == input_stamp,
              "source_input_after")
        report = {"catalogues": catalog_report, "replays": replay_report,
            "source_stage_files": {"original": 19, "suffix": 16},
            "original_one_shot": {"complete": False, "exit_code": 2, "returned_replays": 70,
                                 "published_replay_columns": 66, "published_replay_events": 8382},
            "suffix": {"complete": True, "exit_code": 0, "published_replay_columns": 22,
                       "published_replay_events": 2794},
            "bound_two_stages_work_including_unpublished_prefix": {"catalogs_returned": 6,
                "replays_returned": 92, "events_returned": 11684,
                "aggregate_returned": oldresult["counters"]["aggregate_returned"]+
                                      newresult["counters"]["aggregate_returned"]},
            "unique_assembled_menu": {"catalogs": 4, "replays": 88, "events": 11176, "gzip_files": 8},
            "all_original_bytes_and_stats_unchanged": True,
            "all_gzip_original_compressed_bytes_preserved": True,
            "retained_catalogue_visibility_count_at_most": 1,
            "physical_comparison_signatures_are_full_canonical_bytes_not_hashes": True,
            "bounded_stderr_phase_records": PHASE_COUNT,
            "earlier_exit137_cause_not_inferred": True,
            "all_bounded_decoded_CRC_SHA_checks": True,
            "all_quality_and_posterior_physical_towers": True,
            "mean_towers_verified": True, "nonlinear_R_values_not_recomputed": True,
            "full_raw_frame_alias_checks_inherited_from_pinned_scientific_runs": True,
            "this_reader_checks_descriptor_uniqueness_and_all_export_correspondences": True}
        complete = True
    except (Exception, MemoryError) as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    PUBLISH = True
    try:
        if out is None:
            print(json.dumps({"complete": False, "error": error}))
            return 2
        report.update({"schema": SCHEMA+".report", "complete": complete,
            "status": "STAGED_SAVED_MENU_ASSEMBLED" if complete else "UNKNOWN_OR_REJECTED_PREFIX",
            "complete_scope": "staged_saved_menu_only", "original_one_shot_relabelled_success": False,
            "preserved_normal_exec_terminal_and_stdout_checked": complete,
            "new_live_status_request_performed": False, "error": error,
            "runtime": runtime, "checks_before_report": CHECKS, "phase_records_written": PHASE_COUNT,
            "no_source_import_AST_model_sampling_optimizer_exp_log_or_R_calls": True,
            "source_uniformity_or_physical_clock_verified": False,
            "terminal_truth_observed": False, "new_policy_or_adoption": False})
        out.json("REPORT.json", report)
        out.json("RECEIPT.json", {"schema": SCHEMA+".receipt", "complete": complete,
            "program_exit_code": 0 if complete else 2, "runtime": runtime,
            "CPU_seconds": time.process_time()-CPU, "wall_seconds": time.monotonic()-START,
            "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "checks_pre_final": CHECKS, "normal_exit_and_namespace_stdout_required": True})
        out.finish(complete)
        print(json.dumps({"complete": complete, "files": len(out.rows), "bytes": out.total,
                          "checks": CHECKS, "namespace_verified": True, "error": error}, sort_keys=True))
        return 0 if complete else 2
    except (Exception, MemoryError) as exc:
        print(json.dumps({"complete": False, "publication_error": type(exc).__name__, "prefix_only": True}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())


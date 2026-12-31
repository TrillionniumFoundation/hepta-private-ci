"""One frozen native qualification of the finite joint policy adapter.

Actual adopted HIA operators are always used. Instrumentation only records
dispatch or stops a child at a named crash boundary; it never substitutes a
kernel result. Source-model forward, training, LP and DP are not performed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import contextlib
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import selectors
import signal
import sqlite3
import subprocess
import sys
import time
import traceback
from unittest.mock import patch


HERE = Path(__file__).resolve().parent


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def require(value, message):
    if not value:
        raise AssertionError(message)


def persist(path, value):
    raw = value if isinstance(value, bytes) else json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def append(path, value):
    with Path(path).open("ab") as stream:
        stream.write(wire(value) + b"\n")
        stream.flush()
        os.fsync(stream.fileno())


def activate(source_root, protocol_path):
    protocol_raw = Path(protocol_path).read_bytes()
    protocol = json.loads(protocol_raw)
    for name, expected in protocol["local_files"].items():
        require(pin((HERE / name).read_bytes()) == expected, "local source differs: " + name)
    source_root = Path(source_root).resolve(strict=True)
    for name, expected in protocol["installation_source"].items():
        require(pin((source_root / name).read_bytes()) == expected, "installation source differs: " + name)
    for key in list(os.environ):
        if key.startswith("HEPTA_"):
            del os.environ[key]
    sys.path.insert(0, str(source_root))
    # The 324-file compiler snapshot predates this added, separately published
    # module. Extend only this package's search path to its exact pinned copy.
    # Existing compiler/owned source files are not replaced or copied.
    import hepta
    hepta.__path__.append(str(HERE / "additions/hepta"))
    import joint_bundle
    from hepta.hia_agent_service import HIAAgentService
    return protocol, protocol_raw, joint_bundle, HIAAgentService


def instrument(service, native_log):
    original = service._invoke_lease_body
    def actual(lease, function, arguments):
        event = {"pid": os.getpid(), "lease": lease["id"], "function": function,
                 "arguments_sha256": sha256(wire(arguments)).hexdigest()}
        append(native_log, {**event, "phase": "before"})
        result = original(lease, function, arguments)
        append(native_log, {**event, "phase": "after", "result_sha256": sha256(wire(result)).hexdigest(),
                            "termination_confirmed": result.get("termination_confirmed")})
        return result
    service._invoke_lease_body = actual


def sample(draw_log, word, label):
    def draw(size):
        require(size == 4, "root sampler requested a different extent")
        append(draw_log, {"pid": os.getpid(), "word": word, "label": label})
        return word.to_bytes(4, "little")
    return draw


def build(service, source, output, journal, catalog):
    from tools.hia_agent_native_qualification import ToolClient, Session
    from reference import codec
    client = ToolClient(service.call, validate=True, journal=lambda item: append(journal, item))
    descriptors, receipts = {}, {}
    for role, name, target in (("root", "root_coin.hia", "root_action"), ("affine", "affine159.hia", codec.TARGET)):
        session = Session(client, prefix="joint-bundle-" + role)
        if role == "root":
            cases = [{"function": target, "arguments": [0, 0], "expected": {"status": "returned", "values": [4]}},
                     {"function": target, "arguments": [0, 427465620], "expected": {"status": "returned", "values": [1]}}]
            exports = []
        else:
            row = catalog["rows"][0]
            raw = codec.pack(bytes.fromhex(catalog["candidates"]["maxmargin_k32"]["words_hex"]),
                             bytes.fromhex(row["features_hex"]), bytes.fromhex(row["base_hex"]), row["observation"]["tick"], row["mask"])
            cases = [{"function": target, "arguments": [{"bytes_hex": raw.hex()}, {"byte_length": 232, "fill_byte": 165}],
                      "expected": {"status": "returned", "values": [0]}}]
            exports = [{"function": target, "max_buffer_bytes": 4096}]
        workload = {"schema": "hepta.hia.agent.workload.v2" if exports else "hepta.hia.agent.workload.v1",
                    "cases": cases, "warmup_iterations": 0, "repetitions": 1}
        if exports:
            workload["foreign_buffer_exports"] = exports
        session.freeze(workload, budget={"max_candidates": 3, "max_total_wall_ms": 60000, "max_native_wall_ms": 5000})
        candidate = session.import_program((HERE / "reference" / name).read_text(),
                                           format="hia-asm.v2" if role == "root" else "hia-asm.v1")
        verified = session.verify(candidate)
        emitted = session.emit(candidate, receipts=[verified["verification_receipt"]])
        encoding = session.encoding(candidate, emitted)
        require(all(item["status"] == "proved" for item in encoding["checks"]), "unproved encoding")
        verification = [verified["verification_receipt"], encoding["verification_receipt"]]
        evaluated = session.evaluate(emitted, emitted, receipts=verification)
        require(evaluated["outcome"] == "unchanged" and evaluated["termination_confirmed"]
                and evaluated["planned_workload_complete"], "formal operator admission failed")
        slot = "joint-source/" + role
        adopted = client.result("hia_adopt", session.arguments(target_slot=slot,
            expected_current={"generation": "0", "epoch": "0"}, candidate_artifact=emitted["native_artifact"],
            evaluation_receipt=evaluated["evaluation_receipt"], verification_receipts=verification))
        image = session.read(emitted["native_artifact"])
        image_pin = persist(output / (role + ".so"), image)
        descriptors[role] = {"slot": slot, "generation": adopted["current"]["generation"],
                             "artifact": adopted["active_artifact"], "adoption_receipt": adopted["adoption_receipt"]}
        receipts[role] = {"image": image_pin, "adoption": adopted, "evaluation": evaluated,
                          "verification": verified, "encoding": encoding, "formal_case_count": len(cases)}
    return descriptors, receipts


def counters(service, module):
    rows = service.store.db.execute("SELECT state,COUNT(*) FROM " + module.owned_module.CALLS + " GROUP BY state").fetchall()
    return {"owned": dict(rows), "active_leases": service.store.db.execute("SELECT COUNT(*) FROM leases WHERE active=1").fetchone()[0]}


def native_count(path):
    return sum(json.loads(line)["phase"] == "before" for line in Path(path).read_bytes().splitlines()) if Path(path).exists() else 0


def rejected(checks, label, function, codes):
    try:
        function()
    except Exception as error:
        code = getattr(error, "code", type(error).__name__)
        require(code in codes, label + ": unexpected refusal " + code + " " + str(error))
        checks.append({"label": label, "refused": code})
    else:
        raise AssertionError(label + ": expected refusal did not occur")


def snapshot(service, path):
    with sqlite3.connect(path) as target:
        service.store.db.backup(target)
    return pin(Path(path).read_bytes())


def event(label):
    print(json.dumps({"phase": label, "pid": os.getpid()}), flush=True)
    signal.pause()
    raise AssertionError("named SIGKILL boundary resumed")


def child(config_path, mode):
    config = json.loads(Path(config_path).read_bytes())
    _protocol, _raw, module, Service = activate(config["source_root"], config["protocol"])
    service = Service(Path(config["state"]), artifact_roots=(config["state_parent"],))
    instrument(service, config["native_log"])
    coordinator = module.SourcePolicyBundles(service, catalog=(HERE / "SOURCE_CATALOG.private.json").read_bytes(),
        namespace=config["namespace"], expected_authority_sha256=config["authority_sha256"])
    fault = config["faults"][mode]
    if mode.startswith("publish_"):
        if mode == "publish_before_commit":
            service.store.db.set_trace_callback(lambda statement: event(mode) if statement == "COMMIT" else None)
        coordinator.publish(fault["request_id"], fault["bundle_sha256"], expected_head=fault["expected_head"])
        event(mode)
    if mode == "rollback_after_fence":
        original = coordinator._bundle
        def stop_before_ancestor(bundle_sha):
            row = service.store.db.execute("SELECT value FROM " + module.HEAD + " WHERE id=1").fetchone()
            if row and json.loads(row[0])["state"] == "fenced" and bundle_sha == fault["ancestor_bundle"]:
                event(mode)
            return original(bundle_sha)
        coordinator._bundle = stop_before_ancestor
        coordinator.rollback(fault["request_id"], 0, expected_head=fault["expected_head"])
        raise AssertionError("rollback boundary was missed")
    if mode == "before_draw_commit":
        service.store.db.set_trace_callback(lambda statement: event(mode) if statement.startswith("INSERT INTO " + module.gate_module.EPISODES) else None)
    elif mode in ("after_draw_commit", "after_owned_complete"):
        original = module.OwnedSlotLeases.invoke
        def root_boundary(owner, acquire, request, function, arguments):
            if function == "root_action" and mode == "after_draw_commit":
                event(mode)
            result = original(owner, acquire, request, function, arguments)
            if function == "root_action":
                event(mode)
            return result
        module.OwnedSlotLeases.invoke = root_boundary
    elif mode == "after_joint_complete":
        original = coordinator._complete_call
        def joint_boundary(*args):
            result = original(*args)
            event(mode)
            return result
        coordinator._complete_call = joint_boundary
    elif mode == "owned_terminal_lost":
        original = service._invoke_lease_body
        def lose_terminal(lease, function, arguments):
            result = original(lease, function, arguments)
            event(mode)
            return result
        service._invoke_lease_body = lose_terminal
    else:
        raise AssertionError("unknown child boundary")
    with patch.object(module.gate_module, "urandom", sample(config["draw_log"], 427465620, mode)):
        coordinator.begin_episode(fault["request_id"], fault["episode_id"], expected_head=fault["expected_head"],
                                  root_observation=coordinator.catalog["root_observation"])
    raise AssertionError("crash child returned unexpectedly")


def kill_at(output, config_path, mode, while_paused=None):
    process = subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "--child", mode, "--config", str(config_path)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    line, read_errors = b"", b""
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            require(selector.select(30), "child did not reach crash boundary")
            line = process.stdout.readline()
        if not line:
            read_errors = process.stderr.read()
            raise AssertionError("child ended before boundary: " + read_errors.decode())
        observed = json.loads(line)
        require(observed["phase"] == mode, "child reached wrong boundary")
        if while_paused is not None:
            while_paused(observed)
        process.kill()
        require(process.wait(timeout=10) == -signal.SIGKILL, "child did not terminate by SIGKILL")
        remainder, errors = process.communicate(timeout=10)
        persist(output / (mode + ".stdout.txt"), line + remainder)
        persist(output / (mode + ".stderr.txt"), errors)
        require(not errors, "child emitted unexpected stderr")
        return {"mode": mode, "exit_code": process.returncode, "observed": observed}
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        if not (output / (mode + ".stdout.txt")).exists():
            persist(output / (mode + ".stdout.txt"), line + process.stdout.read())
        if not (output / (mode + ".stderr.txt")).exists():
            persist(output / (mode + ".stderr.txt"), read_errors + process.stderr.read())
        process.stdout.close()
        process.stderr.close()


def main(args):
    started, cpu = time.monotonic(), time.process_time()
    protocol, protocol_raw, module, Service = activate(args.source_root, args.protocol)
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    state_parent = args.state_root.resolve()
    require(str(state_parent).startswith("/tmp/hepta-wsp-3b67-joint-"), "qualification state needs its task-private /tmp prefix")
    state_parent.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {"schema": "hepta.joint-source-bundle-qualification.v1", "status": "running", "protocol": pin(protocol_raw),
              "full_resident_or_encoder_forward_calls": 0, "model_backward_calls": 0, "LP_DP_calls": 0,
              "new_worlds": 0, "production_adoption": False,
              "Runtime_provider_registered": False, "new_population_or_source_J_measurement": False,
              "same_source_paths_only": True, "deterministic_draw_injection_not_RNG_validation": True,
              "external_action_consumption_verified": False, "checks": [], "paths": [], "publications": [], "crashes": []}
    checks, services, controllers = report["checks"], [], []
    native_log, draw_log = output / "native_dispatch.private.jsonl", output / "draws.private.jsonl"
    catalog_raw = (HERE / "SOURCE_CATALOG.private.json").read_bytes()
    catalog = json.loads(catalog_raw)
    resource.setrlimit(resource.RLIMIT_CPU, (protocol["CPU_soft_seconds"], protocol["CPU_hard_seconds"]))
    def deadline(_signal, _frame):
        raise TimeoutError("frozen native joint qualification wall limit")
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(protocol["wall_seconds"])
    try:
        service = Service(state_parent / "primary", artifact_roots=(str(state_parent),))
        services.append(service)
        instrument(service, native_log)
        operators, builds = build(service, args.source_root, output, output / "formal_calls.private.jsonl", catalog)
        report["builds"] = builds
        coordinator = module.SourcePolicyBundles(service, catalog=catalog_raw, namespace="first-world-joint-v1",
                                                  operators=operators, create=True)
        controllers.append(coordinator)
        report["authority"] = coordinator.authority
        report["authority_sha256"] = coordinator.authority_sha256
        clean_body = coordinator.make_body("maxmargin_k32")
        mutations = [
            ("old_eta", lambda body: body["control"].update(eta="84307385024375687/72057594037927936")),
            ("unsafe_K_plus_one", lambda body: body.update(threshold=427465621)),
            ("wrong_parameter_bytes", lambda body: body["parameters"].update(sha256="0" * 64)),
            ("wrong_feature_mask_mapping", lambda body: body.update(rows_sha256="0" * 64)),
            ("wrong_catalog", lambda body: body.update(catalog_sha256="0" * 64)),
            ("wrong_quality_scope", lambda body: body["quality_policy"]["scope"].update(population_or_trading_admission=True)),
            ("wrong_operator_generation", lambda body: body["operators"]["affine"].update(generation="99")),
            ("wrong_physical_journal", lambda body: body["physical"].update(inode=body["physical"]["inode"] + 1)),
            ("wrong_namespace", lambda body: body.update(namespace="different-namespace")),
        ]
        for label, mutate in mutations:
            body = module.detached(clean_body)
            mutate(body)
            rejected(checks, label, lambda body=body, label=label: coordinator.stage("negative/" + label, body), ["BODY"])
        exposed = coordinator.make_body("maxmargin_k32")
        exposed["implementation"]["service"].clear()
        require(coordinator.make_body("maxmargin_k32") == clean_body, "manifest view mutated retained implementation")
        rejected(checks, "authority_property_immutable", lambda: setattr(coordinator, "authority_sha256", "0" * 64), ["AttributeError"])
        require(native_count(native_log) == 0, "invalid manifests dispatched native execution")
        base = coordinator.stage("stage/read-reserve", coordinator.make_body("read_reserve_k0"))
        candidate = coordinator.stage("stage/maxmargin", coordinator.make_body("maxmargin_k32"))
        base_sha, candidate_sha = module.digest(base), module.digest(candidate)
        require(native_count(native_log) == 16, "quality requires sixteen actual owned rows")
        require(coordinator.stage("stage/maxmargin", coordinator.make_body("maxmargin_k32")) == candidate, "qualified stage replay differs")
        require(native_count(native_log) == 16, "stage replay dispatched native")
        report["staged"] = {"baseline": base, "candidate": candidate}
        initial = coordinator.publish("publish/initial", base_sha, expected_head=None)
        report["publications"].append(initial)
        h0 = initial["head"]
        baseline_parameters, baseline_body = coordinator.selected_parameters()
        require(pin(baseline_parameters) == catalog["candidates"]["read_reserve_k0"]["parameters"] and baseline_body["threshold"] == 0,
                "initial bundle differs")
        root_observation = catalog["root_observation"]
        def begin(key, episode, head, draw, label):
            with patch.object(module.gate_module, "urandom", sample(draw_log, draw, label)):
                return coordinator.begin_episode(key, episode, expected_head=head, root_observation=root_observation)
        def finish(key, episode, result):
            return coordinator.finish_episode(key, episode, terminal_receipt_sha256=module.digest(result))
        b0 = begin("root/base", "base", h0, 0, "baseline_K0")
        require(b0["action"] == 4, "baseline root action differs")
        base_closed = finish("finish/base", "base", b0)
        require(finish("finish/base", "base", b0) == base_closed, "closed acknowledgement replay differs")
        publication = coordinator.publish("publish/candidate", candidate_sha, expected_head=h0)
        report["publications"].append(publication)
        h1 = publication["head"]
        require(coordinator.publish("publish/candidate", candidate_sha, expected_head=h0) == publication, "publication replay differs")
        rejected(checks, "stale_publication", lambda: coordinator.publish("publish/stale", base_sha, expected_head=h0), ["STALE_HEAD"])
        typed_head = module.detached(h1)
        typed_head["generation"] = float(typed_head["generation"])
        rejected(checks, "noninteger_head_CAS", lambda: coordinator.publish("publish/float", base_sha, expected_head=typed_head), ["STALE_HEAD"])
        rejected(checks, "cross_class_request_reuse", lambda: coordinator.publish("stage/maxmargin", candidate_sha, expected_head=h1), ["CONFLICT"])
        rows = {row["observation"]["node"]: row for row in catalog["rows"]}
        for terminal, last_emission in ((389, 10), (391, 39), (392, 38)):
            episode = "path-" + str(terminal)
            key = "root/" + episode
            if terminal == 389:
                with patch.object(module.gate_module, "urandom", sample(draw_log, 0, episode)):
                    with ThreadPoolExecutor(max_workers=8) as executor:
                        replies = list(executor.map(lambda _index: coordinator.begin_episode(key, episode, expected_head=h1,
                                                       root_observation=root_observation), range(16)))
                require(all(item == replies[0] for item in replies), "same-key concurrent roots differ")
                result = replies[0]
                rejected(checks, "active_episode_publication", lambda: coordinator.publish("publish/active", base_sha, expected_head=h1), ["ACTIVE_EPISODE"])
                rejected(checks, "active_episode_rollback", lambda: coordinator.rollback("rollback/active", 0, expected_head=h1), ["ACTIVE_EPISODE"])
                rejected(checks, "nonterminal_ack", lambda: finish("finish/nonterminal", episode, result), ["NOT_TERMINAL"])
                changed = module.detached(rows[2]["observation"])
                changed["fee"] = "0"
                rejected(checks, "changed_host_fee", lambda: coordinator.continue_episode("row/bad-fee", episode, node=2, emission=8, observation=changed), ["OBSERVATION"])
                rejected(checks, "illegal_source_successor", lambda: coordinator.continue_episode("row/skip", episode, node=9, emission=8, observation=rows[9]["observation"]), ["ORDER"])
                rejected(checks, "illegal_emission", lambda: coordinator.continue_episode("row/emission", episode, node=2, emission=0, observation=rows[2]["observation"]), ["ORDER"])
            else:
                result = begin(key, episode, h1, 0, episode)
            require(result["action"] == 1, "source WAIT branch was not entered")
            path = [result]
            for node in (2, 9, 23, 66, 149, terminal):
                row = rows[node]
                result = coordinator.continue_episode("row/" + episode + "/" + str(node), episode, node=node,
                    emission=last_emission if node == terminal else 8, observation=row["observation"])
                require(result["action"] == row["target"], "source path action differs")
                path.append(result)
            if terminal == 389:
                rejected(checks, "terminal_not_yet_acknowledged", lambda: coordinator.publish("publish/unacked", base_sha, expected_head=h1), ["ACTIVE_EPISODE"])
                rejected(checks, "wrong_terminal_receipt", lambda: coordinator.finish_episode("finish/wrong", episode, terminal_receipt_sha256="0" * 64), ["TERMINAL_BINDING"])
            closed = finish("finish/" + episode, episode, result)
            report["paths"].append({"episode": episode, "decisions": path, "close": closed})
        stopped = begin("root/at-K", "at-K", h1, 427465620, "at_K_boundary")
        require(stopped["action"] == 4, "strict unsigned gate boundary differs")
        finish("finish/at-K", "at-K", stopped)
        restored = coordinator.rollback("rollback/base", 0, expected_head=h1)
        report["publications"].append(restored)
        h2 = restored["head"]
        parameters, body = coordinator.selected_parameters()
        require(parameters == baseline_parameters and body == baseline_body and h2["generation"] > h1["generation"],
                "complete ancestor bytes/control/K were not restored as a new generation")
        restored_root = begin("root/restored", "restored", h2, 0, "restored_K0")
        require(restored_root["action"] == 4, "restored complete bundle retained candidate K")
        finish("finish/restored", "restored", restored_root)
        before = native_count(native_log)
        with patch.object(module.gate_module, "urandom", side_effect=AssertionError("closed replay redrew")):
            require(coordinator.begin_episode("root/path-389", "path-389", expected_head=h1, root_observation=root_observation)
                    == report["paths"][0]["decisions"][0], "historical root replay changed lineage")
        require(native_count(native_log) == before == 40, "normal joint workload or replay count differs")
        rejected(checks, "old_episode_new_request", lambda: coordinator.begin_episode("root/reinterpret", "path-389", expected_head=h2, root_observation=root_observation), ["CONFLICT"])

        # Child processes reopen the same physical journal and source identity.
        # They are killed sequentially; no multi-process serving is claimed.
        next_publication = coordinator.publish("publish/crash-candidate", candidate_sha, expected_head=h2)
        report["publications"].append(next_publication)
        crash_head = next_publication["head"]
        def child_config(mode, fault, subject=coordinator, state=state_parent / "primary", nlog=native_log, dlog=draw_log):
            value = {"source_root": str(args.source_root.resolve()), "protocol": str(args.protocol.resolve()),
                     "state": str(state), "state_parent": str(state_parent), "namespace": subject.namespace,
                     "authority_sha256": subject.authority_sha256, "native_log": str(nlog), "draw_log": str(dlog), "faults": {mode: fault}}
            target = output / ("child_" + mode + ".private.json")
            persist(target, value)
            return target
        for mode in ("before_draw_commit", "after_draw_commit", "after_owned_complete", "after_joint_complete"):
            fault = {"request_id": "root/" + mode, "episode_id": mode, "expected_head": crash_head}
            before = native_count(native_log)
            def competing_controller(_observed):
                count_before = native_count(native_log)
                with patch.object(module.gate_module, "urandom", side_effect=AssertionError("BUSY controller drew")):
                    rejected(checks, "cross_process_begin_BUSY", lambda: coordinator.begin_episode("root/competing", "competing",
                        expected_head=crash_head, root_observation=root_observation), ["BUSY"])
                    rejected(checks, "cross_process_publication_BUSY", lambda: coordinator.publish("publish/competing", base_sha,
                        expected_head=crash_head), ["BUSY"])
                require(coordinator.inspect()["read_only"], "read-only observer unavailable during native mutation fence")
                require(service.store.db.execute("SELECT 1 FROM " + module.EPISODES + " WHERE episode_id='competing'").fetchone() is None,
                        "BUSY competitor created episode ownership")
                require(native_count(native_log) == count_before, "BUSY competitor dispatched native")
                checks.append({"label": "cross_process_readonly_observation", "observed": True, "new_owner_RNG_native": False})
            observed = kill_at(output, child_config(mode, fault), mode,
                               while_paused=competing_controller if mode == "before_draw_commit" else None)
            before_recovery = coordinator.inspect_episode(mode)
            if mode == "before_draw_commit":
                sampler = sample(draw_log, 427465621, "recover_uncommitted_draw")
            else:
                sampler = lambda _size: (_ for _ in ()).throw(AssertionError("committed draw was replaced"))
            with patch.object(module.gate_module, "urandom", sampler):
                result = coordinator.begin_episode(fault["request_id"], mode, expected_head=crash_head, root_observation=root_observation)
            require(result["action"] == 4 and result["evidence"]["draw"] == (427465621 if mode == "before_draw_commit" else 427465620),
                    "original crash draw/request changed")
            require(native_count(native_log) == before + 1, "crash recovery repeated or skipped native execution")
            finish("finish/" + mode, mode, result)
            report["crashes"].append({**observed, "before_recovery": before_recovery,
                                      "recovered": result, "additional_actual_native_dispatches_total": 1})
        for mode, target in (("publish_before_commit", base_sha), ("publish_after_commit", candidate_sha)):
            prior = coordinator.inspect()["head"]
            fault = {"request_id": "publication/" + mode, "bundle_sha256": target, "expected_head": prior}
            observed = kill_at(output, child_config(mode, fault), mode)
            after_kill = coordinator.inspect()["head"]
            require(after_kill == prior if mode == "publish_before_commit" else after_kill["generation"] == prior["generation"] + 1,
                    "publication crash did not preserve one atomic generation")
            recovered = coordinator.publish(fault["request_id"], target, expected_head=prior)
            require(recovered["head"]["generation"] == prior["generation"] + 1 and recovered["head"]["bundle_sha256"] == target,
                    "publication replay skipped or duplicated generation")
            require(coordinator.publish(fault["request_id"], target, expected_head=prior) == recovered, "publication second replay differs")
            report["crashes"].append({**observed, "head_after_kill": after_kill, "recovered": recovered})
            report["publications"].append(recovered)
        prior = coordinator.inspect()["head"]
        mode = "rollback_after_fence"
        fault = {"request_id": "rollback/crash-fence", "expected_head": prior, "ancestor_bundle": base_sha}
        observed = kill_at(output, child_config(mode, fault), mode)
        fenced = coordinator.inspect()["head"]
        require(fenced["state"] == "fenced" and fenced["generation"] == prior["generation"], "rollback fence was not durable")
        rejected(checks, "new_publication_while_fenced", lambda: coordinator.publish("publication/fence-bypass", candidate_sha, expected_head=fenced), ["FENCED"])
        recovered = coordinator.rollback(fault["request_id"], 0, expected_head=prior)
        report["crashes"].append({**observed, "fenced": fenced, "recovered": recovered})
        report["publications"].append(recovered)

        # Corrupt only ancestor metadata in the isolated fixture. Restore its
        # exact saved row explicitly after observing the durable failure fence.
        # The product itself does not have an automatic source-repair API.
        prior = coordinator.inspect()["head"]
        recovered = coordinator.publish("publication/corrupt-ancestor-fixture", candidate_sha, expected_head=prior)
        report["publications"].append(recovered)
        prior = recovered["head"]
        saved_stage = tuple(service.store.db.execute("SELECT * FROM " + module.STAGES + " WHERE bundle_sha=?", (base_sha,)).fetchone())
        with service.store.transaction():
            service.store.db.execute("DELETE FROM " + module.STAGES + " WHERE bundle_sha=?", (base_sha,))
        rejected(checks, "missing_ancestor_retains_fence", lambda: coordinator.rollback("rollback/missing-ancestor", 0, expected_head=prior), ["BUNDLE"])
        require(coordinator.inspect()["head"]["state"] == "fenced", "missing ancestor cleared recovery fence")
        with service.store.transaction():
            service.store.db.execute("INSERT INTO " + module.STAGES + " VALUES(?,?,?,?,?,?,?)", saved_stage)
        recovered = coordinator.rollback("rollback/missing-ancestor", 0, expected_head=prior)
        report["publications"].append(recovered)
        parameters, body = coordinator.selected_parameters()
        require(parameters == baseline_parameters and body == baseline_body, "repaired-source recovery changed ancestor bundle")
        report["ancestor_fixture"] = {"removed_metadata_sha256": sha256(wire(saved_stage)).hexdigest(),
                                     "explicit_exact_metadata_restore": True, "product_automatic_repair": False}

        # Only the root slot is removed. The affine lease commits first, and no
        # gate draw or native request is dispatched before acquisition refuses.
        head = coordinator.inspect()["head"]
        root_slot = operators["root"]["slot"]
        saved_slot = tuple(service.store.db.execute("SELECT * FROM slots WHERE name=?", (root_slot,)).fetchone())
        with service.store.transaction():
            service.store.db.execute("DELETE FROM slots WHERE name=?", (root_slot,))
        before = native_count(native_log)
        rejected(checks, "partial_role_acquisition", lambda: begin("root/partial", "partial", head, 0, "partial-should-not-draw"), ["E_HIA_SLOT"])
        episode = coordinator.inspect_episode("partial")
        acquired = service.store.db.execute("SELECT request_id,state FROM " + module.owned_module.LEASES + " WHERE owner=?", (episode["record"]["owner"],)).fetchall()
        require([tuple(item) for item in acquired] == [("affine", "active")], "intended partial acquisition did not occur")
        aborted = coordinator.abort_unstarted_episode("abort/partial", "partial")
        require(aborted["closed"] and native_count(native_log) == before, "partial acquisition abort executed a kernel")
        with service.store.transaction():
            service.store.db.execute("INSERT INTO slots VALUES(?,?,?,?,?)", saved_slot)
        rejected(checks, "aborted_original_request_not_reopened", lambda: begin("root/partial", "partial", head, 0, "abort-no-draw"), ["CANCELLED"])
        report["partial_acquisition"] = aborted
        require(counters(service, module) == {"owned": {"complete": 44}, "active_leases": 0}, "clean native/lease counts differ")
        require(native_count(native_log) == 44 and not coordinator.inspect()["blocking_episodes"], "clean qualification did not drain")

        # SQLite copy, not a repository/model copy: its new inode must refuse old
        # episode authority, even though all journal content is byte-identical.
        copy_state = state_parent / "copied-journal"
        copy_state.mkdir(mode=0o700)
        copied = Service(copy_state, artifact_roots=(str(state_parent),))
        services.append(copied)
        service.store.db.backup(copied.store.db)
        copied_lock = Path(str(copied.store.database) + ".joint-policy.lock")
        descriptor = os.open(copied_lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        copied_pin = snapshot(copied, output / "copied_metadata.sqlite")
        rejected(checks, "copied_physical_journal", lambda: module.SourcePolicyBundles(copied, catalog=catalog_raw,
            namespace=coordinator.namespace, expected_authority_sha256=coordinator.authority_sha256), ["PHYSICAL"])
        rejected(checks, "changed_namespace_recovery", lambda: module.SourcePolicyBundles(service, catalog=catalog_raw,
            namespace="another-namespace", expected_authority_sha256=coordinator.authority_sha256), ["PHYSICAL"])
        report["copied_database_fixture"] = copied_pin
        report["main_final"] = {"status": coordinator.inspect(), "counters": counters(service, module),
                                "actual_native_dispatches": native_count(native_log),
                                "sqlite": snapshot(service, output / "main_state.sqlite"),
                                "restored_parameters": pin(parameters), "restored_body": body}

        unknown_out = output / "unknown"
        unknown_out.mkdir()
        unknown_native, unknown_draws = unknown_out / "native_dispatch.private.jsonl", unknown_out / "draws.private.jsonl"
        unknown_service = Service(state_parent / "unknown", artifact_roots=(str(state_parent),))
        services.append(unknown_service)
        instrument(unknown_service, unknown_native)
        unknown_ops, unknown_builds = build(unknown_service, args.source_root, unknown_out,
                                          unknown_out / "formal_calls.private.jsonl", catalog)
        unknown = module.SourcePolicyBundles(unknown_service, catalog=catalog_raw, namespace="first-world-joint-v1",
                                             operators=unknown_ops, create=True)
        controllers.append(unknown)
        unknown_bundle = unknown.stage("stage/unknown-candidate", unknown.make_body("maxmargin_k32"))
        unknown_sha = module.digest(unknown_bundle)
        unknown_head = unknown.publish("publish/unknown-initial", unknown_sha, expected_head=None)["head"]
        mode = "owned_terminal_lost"
        fault = {"request_id": "root/unknown", "episode_id": "unknown", "expected_head": unknown_head}
        observed = kill_at(output, child_config(mode, fault, unknown, state_parent / "unknown", unknown_native, unknown_draws), mode)
        require(native_count(unknown_native) == 9, "lost-terminal fixture did not actually execute one root plus eight source rows")
        def original_unknown():
            return unknown.begin_episode("root/unknown", "unknown", expected_head=unknown_head, root_observation=root_observation)
        with patch.object(module.gate_module, "urandom", side_effect=AssertionError("UNKNOWN redrew")):
            rejected(checks, "UNKNOWN_original_request", original_unknown, ["UNKNOWN"])
            rejected(checks, "UNKNOWN_original_request_repeated", original_unknown, ["UNKNOWN"])
            rejected(checks, "UNKNOWN_new_episode", lambda: unknown.begin_episode("root/new-after-unknown", "after-unknown",
                expected_head=unknown_head, root_observation=root_observation), ["UNKNOWN"])
        rejected(checks, "UNKNOWN_publication", lambda: unknown.publish("publish/unknown-bypass", unknown_sha, expected_head=unknown_head), ["ACTIVE_EPISODE"])
        rejected(checks, "UNKNOWN_new_stage", lambda: unknown.stage("stage/new-after-unknown", unknown.make_body("read_reserve_k0")), ["UNKNOWN"])
        rejected(checks, "UNKNOWN_terminal_ack", lambda: unknown.finish_episode("finish/unknown", "unknown", terminal_receipt_sha256="0" * 64), ["NOT_TERMINAL"])
        rejected(checks, "UNKNOWN_unstarted_abort", lambda: unknown.abort_unstarted_episode("abort/unknown", "unknown"), ["STARTED"])
        retained = unknown.inspect_episode("unknown")
        require(retained["effective_state"] == "unknown" and len(retained["pending_owned"]) == 1, "UNKNOWN state is not visible")
        record = retained["record"]
        owner = module.OwnedSlotLeases(unknown_service, record["owner"], record["binding"])
        rejected(checks, "UNKNOWN_root_release", lambda: owner.release("root"), ["E_HIA_OWNED_INVOCATION_UNKNOWN"])
        close = module.OwnedSlotLeases.close_existing(unknown_service, record["owner"], record["binding"], expected_acquisitions=unknown._plan(("root", "affine")))
        require(not close["closed"] and close["active"] == ["root"] and close["released"] == ["affine"], "cleanup discarded UNKNOWN root or skipped safe affine")
        require(counters(unknown_service, module) == {"owned": {"complete": 8, "pending": 1}, "active_leases": 1}, "UNKNOWN reservation was not retained")
        require(native_count(unknown_native) == 9, "UNKNOWN checks executed native again")
        report["unknown"] = {"crash": observed, "authority": unknown.authority, "builds": unknown_builds,
                             "episode": retained, "incomplete_close": close, "counters": counters(unknown_service, module),
                             "actual_native_dispatches": native_count(unknown_native),
                             "sqlite": snapshot(unknown_service, unknown_out / "unknown_state.sqlite"),
                             "intentional_retained_root_lease": True,
                             "child_return_observation_is_not_owned_termination_authority": True}
        report.update(status="passed", total_actual_owned_dispatches=53, main_complete_calls=44,
                      unknown_complete_calls=8, unknown_pending_calls=1, main_active_leases=0,
                      intentionally_retained_UNKNOWN_root_leases=1, native_parameter_inputs_unmodified=True)
    except BaseException as error:
        report.update(status="failed", error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
        raise
    finally:
        signal.alarm(0)
        failures = []
        for controller in reversed(controllers):
            try:
                controller.close_handle()
            except BaseException as error:
                failures.append({"type": type(error).__name__, "message": str(error)})
        for service in reversed(services):
            try:
                service.close()
            except BaseException as error:
                failures.append({"type": type(error).__name__, "message": str(error)})
        if failures:
            report["service_handle_close_failures"] = failures
            report["status"] = "failed"
        report["wall_seconds"] = time.monotonic() - started
        report["CPU_seconds_self"] = time.process_time() - cpu
        report["max_RSS_KiB_self"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        report["state_parent_private"] = str(state_parent)
        report["retained_state_not_deleted"] = True
        persist(output / "RESULT.json", report)
        print(json.dumps({key: report.get(key) for key in ("status", "total_actual_owned_dispatches", "main_active_leases",
              "intentionally_retained_UNKNOWN_root_leases", "wall_seconds", "error")}), flush=True)
        if failures and sys.exc_info()[0] is None:
            raise RuntimeError("qualification handle cleanup failed; see retained RESULT")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--child")
    parser.add_argument("--config", type=Path)
    for field in ("source-root", "protocol", "output", "state-root"):
        parser.add_argument("--" + field, type=Path)
    arguments = parser.parse_args()
    if arguments.child:
        require(arguments.config is not None, "child configuration required")
        child(arguments.config, arguments.child)
    else:
        require(all(getattr(arguments, field) is not None for field in ("source_root", "protocol", "output", "state_root")),
                "source-root/protocol/output/state-root are required")
        main(arguments)

"""Read-only verification of frozen router execution receipts and predictions."""
import hashlib
import json
from pathlib import Path
import struct

Q = 1 << 24
MODES = ("intact", "cut_parent", "cut_child", "mismatch")
KEYS = ("index", "child_selected", "parent", "child", "predicted", "route_margin_q24")
def require(condition, message):
    if not condition:
        raise ValueError(message)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def read(path):
    return json.loads(Path(path).read_bytes())
def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
def cost(value, terms, divisions, forwards):
    for key, expected in (("distance_terms", terms), ("integer_divisions", divisions), ("forward_calls", forwards)):
        require(type(value[key]) is int and value[key] == expected, "operation counter: " + key)
    require(type(value["elapsed_nanos"]) is int and value["elapsed_nanos"] >= 0, "elapsed counter")
def manifest(root):
    raw = (root / "MANIFEST.json").read_bytes()
    entries = json.loads(raw)
    present = set()
    for path in root.rglob("*"):
        require(not path.is_symlink(), "symlink in execution")
        if path.is_file():
            present.add(str(path.relative_to(root)))
    require(present == set(entries) | {"MANIFEST.json"}, "complete execution inventory")
    total = 0
    for name, pin in entries.items():
        path = Path(name)
        require(not path.is_absolute() and ".." not in path.parts, "manifest path")
        data = (root / path).read_bytes()
        require(len(data) == pin["bytes"] and sha(data) == pin["sha256"], "manifest byte identity: " + name)
        total += len(data)
    return dict(manifest_sha256=sha(raw), entries=len(entries), files=len(present), raw_bytes=total + len(raw))
def score(predictions):
    old = [p for p in predictions if p["actual"] < 5]
    new = [p for p in predictions if p["actual"] >= 5]
    regressions = sum(p["parent"] == p["actual"] and p["predicted"] != p["actual"] for p in old)
    count = sum(p["predicted"] == p["actual"] for p in new)
    return dict(old_rows=len(old), new_rows=len(new),
                old_correct=sum(p["predicted"] == p["actual"] for p in old),
                new_correct=count, old_regressions=regressions,
                eligible=regressions == 0 and count >= 48)
def training_commitment(rows):
    raw = bytearray(b"hepta.digits-router.cauchy-training-input.v1")
    raw.extend(struct.pack(">Q", len(rows)))
    for row in rows:
        feature = b"hepta.neuron.shared-encoder.input.q24.v1" + struct.pack(">Q", 64)
        feature += b"".join(struct.pack(">q", pixel * (Q // 16)) for pixel in row["pixels"])
        raw.extend(struct.pack(">Q", row["index"]))
        raw.extend(hashlib.sha256(feature).digest())
    return sha(raw)
def native_baseline(study, name):
    result = read(study / "evaluations" / (name + "-baseline") / "result.json")
    rows = [row for key in ("heldout", "retention") for row in result[key]["predictions"]]
    require(len(rows) == 160 and len({row["index"] for row in rows}) == 160, "baseline cardinality")
    return {row["index"]: row["predicted"] for row in rows}

def verify_study(root, expected_commit, kernel):
    root = Path(root)
    inventory = manifest(root)
    source = read(root / "SOURCE.json")
    require(source["commit"] == expected_commit, "exact source commit")
    execution = read(root / "EXECUTION.json")
    require(execution["status"] == "completed" and not execution["tests_after_fix_or_format"], "wrapper completion")
    require(all(row["exit_code"] == 0 for row in execution["commands"]), "wrapper command failure")
    names = [row["name"] for row in execution["commands"]]
    require(names.index("router-study") < names.index("scoped-fix") < names.index("final-format"), "tool order")
    require("239 tests run: 239 passed, 0 skipped" in (root / "logs/native-tests.log").read_text(), "original tests")
    if kernel:
        require("3 tests run: 3 passed, 0 skipped" in (root / "logs/encoder-tests.log").read_text(), "example controls")
        require((root / "FINAL_DIFF.patch").read_bytes() == b"", "kernel post-tool diff")
        for name in ("digits_kernel_router.rs", "digits_kernel_router/encoder.rs", "digits_kernel_router/encoder_tests.rs"):
            path = "codex-rs/hepta-neuron/examples/" + name
            require(sha((root / "SOURCE_AFTER_TOOLS" / Path(name).name).read_bytes()) == source["files"][path], "unchanged formatted kernel source")
    study = root / "router-study"
    result = read(study / "RESULT.json")
    protocol = read(study / "PROTOCOL.json")
    require(result["execution_complete"] and not result["final"]["scored"] and not result["adoption"] and not result["reward"], "result scope")
    selection = read(study / "SELECTION.json")
    require(selection == result["selection"] and not selection["final_loaded"] and not selection["final_scored"], "selection/final scope")
    evaluated = read(study / "evaluation.json")
    rows = evaluated["rows"]
    expected = {row["index"]: row for row in rows}
    require(len(rows) == 160 and len(expected) == 160 and sum(row["label"] < 5 for row in rows) == 100, "evaluation split")
    baseline = {name: native_baseline(study, name) for name in ("parent", "child")}
    parent = sha((study / "fits/parent/artifact.json").read_bytes())
    child = sha((study / "fits/child/artifact.json").read_bytes())
    require(parent == protocol["expected_artifacts"]["parent_sha256"] and child == protocol["expected_artifacts"]["source_child_sha256"], "frozen original branches")
    training_hash = sha((study / "router-training.json").read_bytes())
    evaluation_hash = sha((study / "evaluation.json").read_bytes())
    encoder_hash = commitment = None
    preparations = []
    if kernel:
        main_bytes = (study / "encoder/encoder.json").read_bytes()
        encoder_hash = sha(main_bytes)
        for name, input_name in (("encoder", "router-training.json"), ("encoder-label-control", "training-labels-permuted.json"), ("encoder-index-control", "training-indices-shifted.json")):
            data = read(study / input_name)
            prepared = read(study / name / "RESULT.json")
            artifact = (study / name / "encoder.json").read_bytes()
            identity = sha(artifact)
            require(prepared["schema"] == "hepta.digits-kernel-router.prepare.v1" and prepared["authority"] == "DENY_ALL", "prepare schema/authority")
            require(prepared["input_sha256"] == sha((study / input_name).read_bytes()) and prepared["rows"] == 160 and prepared["centers"] == 64, "prepare source/count")
            require(prepared["encoder_sha256"] == prepared["encoder_digest"] == identity and prepared["encoder_artifact_bytes"] == len(artifact) and prepared["center_word_bytes"] == 32768, "prepare artifact")
            require(prepared["training_input_digest"] == training_commitment(data["rows"]), "independent training commitment")
            cost(prepared["encoder_preparation"], 645120, 0, 0)
            cost(prepared["encoder_cold_decode"], 129024, 0, 0)
            preparations.append(prepared)
        commitment = preparations[0]["training_input_digest"]
        require(main_bytes == (study / "encoder-label-control/encoder.json").read_bytes(), "training label isolation")
        require(main_bytes != (study / "encoder-index-control/encoder.json").read_bytes(), "index source binding")
        original_training = read(study / "router-training.json")["rows"]
        require(read(study / "training-labels-permuted.json")["rows"] == [dict(row, label=(row["label"] + 3) % 10) for row in original_training], "training label intervention identity")
        require(read(study / "training-indices-shifted.json")["rows"] == [dict(row, index=row["index"] + 10000000) for row in original_training], "index intervention identity")
        require((study / "encoder-noncanonical.json").read_bytes() == main_bytes + b" ", "noncanonical intervention identity")
    fits = {}
    prefix = "hepta.digits-kernel-router" if kernel else "hepta.digits-router"
    for fit in result["fits"]:
        directory = study / "fits" / fit["name"]
        receipt = read(directory / "RESULT.json")
        artifact_hash = sha((directory / "artifact.json").read_bytes())
        require(fit["exit_code"] == 0 and receipt["schema"] == prefix + ".fit.v1" and receipt["authority"] == "DENY_ALL", "fit schema/completion")
        require(receipt["input_sha256"] == training_hash and receipt["ridge"] == fit["ridge"] and receipt["artifact_sha256"] == artifact_hash, "fit input/ridge/artifact receipt")
        require(receipt["rows"] == receipt["encoder_forwards"] == 160, "fit forward cardinality")
        if kernel:
            require(receipt["encoder_sha256"] == receipt["encoder_digest"] == encoder_hash and receipt["training_input_digest"] == commitment, "fit encoder binding")
            cost(receipt["encoder_preparation"], 645120, 0, 0)
            cost(receipt["encoder_cold_decode"], 129024, 0, 0)
            cost(receipt["router_encoder"], 655360, 10240, 160)
        fits[str(fit["ridge"])] = (fit["name"], artifact_hash)
    require(len(fits) == 4, "fit cardinality")
    groups, signatures, frozen = {}, {}, []
    attempts = result["attempts"]
    require(len(attempts) == 56 and len({a["name"] for a in attempts}) == 56, "candidate cardinality")
    for attempt in attempts:
        require(sha((study / (attempt["name"] + "-ATTEMPT.json")).read_bytes()) == selection["attempts_sha256"][attempt["name"]], "frozen attempt commitment")
        require(read(study / (attempt["name"] + "-ATTEMPT.json")) == attempt, "attempt/readback equality")
        ridge, variant, threshold = str(attempt["ridge"]), attempt["variant"], attempt["threshold_q24"]
        require(ridge in fits and variant in ("full", "new_only") and threshold in protocol["candidates"]["threshold_q24"], "candidate coordinates")
        require(attempt["router_artifact_sha256"] == fits[ridge][1] and set(attempt["modes"]) == set(MODES), "candidate artifact/modes")
        mode_rows = {}
        for mode in MODES:
            info = attempt["modes"][mode]
            raw = (study / info["result_path"]).read_bytes()
            require(sha(raw) == info["result_sha256"], "prediction commitment")
            observed = json.loads(raw)
            require(observed["schema"] == prefix + ".predictions.v1" and observed["authority"] == "DENY_ALL", "prediction schema/authority")
            require(observed["input_sha256"] == evaluation_hash and observed["parent_sha256"] == parent and observed["child_sha256"] == child and observed["router_sha256"] == fits[ridge][1], "prediction input/three artifacts")
            require(observed["variant"] == variant and observed["threshold_q24"] == threshold and observed["intervention"] == mode, "prediction coordinate")
            require(observed["encoder_forwards"] == observed["head_forwards"] == 480, "all three head/encoder forward counts")
            if kernel:
                require(observed["encoder_sha256"] == observed["encoder_digest"] == encoder_hash and observed["training_input_digest"] == commitment, "prediction encoder binding")
                cost(observed["encoder_cold_decode"], 129024, 0, 0)
                cost(observed["router_encoder"], 655360, 10240, 160)
            predictions = observed["predictions"]
            require(len(predictions) == 160 and [p["index"] for p in predictions] == [r["index"] for r in rows], "exact row order/cardinality")
            for p in predictions:
                require(p["actual"] == expected[p["index"]]["label"] and p["parent"] == baseline["parent"][p["index"]], "actual label/parent baseline")
                require(0 <= p["child"] < 10 and (variant == "full" or p["child"] >= 5), "child domain")
                if variant == "full":
                    require(p["child"] == baseline["child"][p["index"]], "full child baseline")
                margin = int(p["route_margin_q24"])
                selected = True if mode == "cut_parent" else False if mode == "cut_child" else margin > threshold
                require(type(p["child_selected"]) is bool and p["child_selected"] == selected and p["predicted"] == (p["child"] if selected else p["parent"]), "exact logged route relation")
            require(score(predictions) == info["score"], "score/raw relation")
            mode_rows[mode] = predictions
            signatures[attempt["name"] + "/" + mode] = sha(canonical(predictions))
        intact = mode_rows["intact"]
        canonical_rows = [dict(index=p["index"], actual=p["actual"], parent=p["parent"], child=p["child"], margin=int(p["route_margin_q24"])) for p in intact]
        key = ridge + "/" + variant
        if key in groups:
            require(groups[key] == canonical_rows, "same-head margins/branches changed across grid")
        else:
            groups[key] = canonical_rows
        for mode in MODES[1:]:
            for index, p in enumerate(mode_rows[mode]):
                require(all(p[k] == intact[index][k] for k in ("index", "actual", "parent", "child")), "intervention changed branch")
                target = intact[(index + 80) % 160] if mode == "mismatch" else intact[index]
                require(p["route_margin_q24"] == target["route_margin_q24"], "intervention margin relation")
        require(attempt["eligible"] == score(intact)["eligible"], "candidate eligibility")
        frozen.append(dict(name=attempt["name"], ridge=attempt["ridge"], variant=variant, threshold_q24=threshold, **score(intact)))
    require(len(groups) == 8 and len(signatures) == 224, "group/mode coverage")
    require({a["name"] for a in frozen if a["eligible"]} == set(selection["eligible_names"]) and result["development_gate_passed"] == bool(selection["eligible_names"]), "selection relation")
    label_rows = read(study / "labels-permuted.json")["rows"]
    require(label_rows == [dict(row, label=(row["label"] + 3) % 10) for row in rows], "evaluation label intervention")
    changed = read(study / "evaluations/labels-permuted/RESULT.json")
    first = next(a for a in attempts if a["ridge"] == .01 and a["threshold_q24"] == 0 and a["variant"] == "full")
    original = read(study / first["modes"]["intact"]["result_path"])
    require(changed["input_sha256"] == sha((study / "labels-permuted.json").read_bytes()), "label-control input binding")
    require([{k:p[k] for k in KEYS} for p in changed["predictions"]] == [{k:p[k] for k in KEYS} for p in original["predictions"]], "evaluation label isolation")
    require([p["actual"] for p in changed["predictions"]] == [row["label"] for row in label_rows], "changed report labels")
    if kernel:
        require(changed["head_forwards"] == changed["encoder_forwards"] == 480, "label-control cost")
        cost(changed["router_encoder"], 655360, 10240, 160)
        for name, reason in (("encoder-identity-substitution", "kernel router encoder identity"), ("encoder-noncanonical", "kernel canonical profile")):
            command = read(study / "commands" / (name + ".json"))
            require(command["exit_code"] == 1 and reason in (study / "commands" / (name + ".stderr")).read_text(), "specific encoder refusal")
            require(not (study / "evaluations" / name / "RESULT.json").exists(), "refusal published result")
    commands = [read(p) for p in sorted((study / "commands").glob("*.json"))]
    return dict(inventory=inventory, source=source["commit"], tree=source["tree"], execution=execution,
                source_sha256=sha((root / "SOURCE.json").read_bytes()), outcome=read(root / "OUTCOME.json"),
                final_diff_bytes=(root / "FINAL_DIFF.patch").stat().st_size,
                parent_sha256=parent, child_sha256=child, encoder_sha256=encoder_hash,
                receipt_relations_passed=True, label_controls_passed=True,
                encoder_refusals_passed=kernel, raw_prediction_rows_verified=224 * 160,
                preparations=preparations, native_commands=len(commands),
                native_child_wall_seconds=sum(row["wall_seconds"] for row in commands),
                native_child_cpu_seconds=sum(row["child_cpu_seconds"] for row in commands),
                nested_cost_scopes_not_added=True), groups, frozen, signatures, rows

"""Original successful phase receipts and complete upstream input snapshots."""

from pathlib import Path

from reg_io import cases, pinned, read, sha, write


def phase_receipt(root, label, phase, source_pin):
    root = Path(root)
    if Path(label).name != label:
        raise ValueError("single phase-directory name required")
    directory = root / "PHASE_RUNS" / label
    if (directory / "FAILURE.json").exists():
        raise ValueError("original phase failed: " + label)
    intent, result = read(directory / "INTENT.json"), read(directory / "RESULT.json")
    if (
        intent["phase"] != phase
        or intent["source_pin"] != source_pin
        or result["status"] != "completed"
        or result["phase"] != phase
        or result["source_pin"] != source_pin
        or result["protocol_sha256"] != sha(root / "PROTOCOL.json")
        or result["intent_pin"] != sha(directory / "INTENT.json")
        or result["postchecks"]
        != {"source": "passed", "origins": "passed", "upstream": "passed"}
    ):
        raise ValueError("original successful phase binding differs: " + label)
    return intent, result


def fit_phase_registry(root, p, source_pin):
    root = Path(root)
    registry, bindings = cases(p), {}
    directories = sorted(
        x for x in (root / "PHASE_RUNS").iterdir() if x.name.startswith("fit-")
    )
    for directory in directories:
        intent, result = phase_receipt(root, directory.name, "fit", source_pin)
        indices = intent["indices"]
        if (
            not indices
            or len(set(indices)) != len(indices)
            or len(result["value"]) != len(indices)
        ):
            raise ValueError("fit phase has invalid intended or completed indices")
        if directory.name != "fit-" + "-".join(map(str, indices)):
            raise ValueError("fit phase label differs from its original intent")
        for index, item in zip(indices, result["value"], strict=True):
            if (
                type(index) is not int
                or not 0 <= index < len(registry)
                or index in bindings
            ):
                raise ValueError("duplicate or out-of-registry completed case")
            if item["case"] != registry[index]:
                raise ValueError("fit phase case differs from original index")
            bindings[index] = {
                "phase": directory.name,
                "intent_pin": sha(directory / "INTENT.json"),
                "result_pin": sha(directory / "RESULT.json"),
                "case_result": item,
            }
    if set(bindings) != set(range(len(registry))):
        raise ValueError("all cases require unique successful original fit phases")
    return bindings


def require_final(root, name, pin, phase, source_pin):
    root = Path(root)
    sealed = pinned(root / name, pin)
    binding = sealed["phase_binding"]
    if sealed["status"] != "completed" or sealed["source_pin"] != source_pin:
        raise ValueError("upstream seal is not a completed matching result")
    intent, result = phase_receipt(root, binding["label"], phase, source_pin)
    if (
        result["artifact"] != {"path": name, "sha256": pin}
        or result["intent_pin"] != binding["intent_pin"]
        or result["value"]["prepared_pin"] != binding["prepared_pin"]
        or intent["fit_pin"] != sealed.get("fit_pin")
        or intent["calibration_pin"] != sealed.get("calibration_pin")
    ):
        raise ValueError("seal does not bind its original completed phase")
    provisional = pinned(root / binding["prepared_path"], binding["prepared_pin"])
    expected = dict(provisional, status="completed", phase_binding=binding)
    if expected != sealed:
        raise ValueError("final seal differs from the checked provisional output")
    return sealed


def fixture_ready(root, source_pin):
    _, result = phase_receipt(root, "fixture", "fixture", source_pin)
    value = result["value"]
    fixture = pinned(Path(root) / "fixture" / "RESULT.json", value["sha256"])
    if value["status"] != "PASS" or fixture["status"] != "PASS":
        raise ValueError("the original fixture did not pass")


def tree_files(root, relative):
    directory = root / relative
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("regular retained input directory required")
    result = []
    for path in sorted(directory.rglob("*")):
        if path.is_symlink():
            raise ValueError("upstream symlink is not a retained input")
        if path.is_file():
            result.append(str(path.relative_to(root)))
    return result


def capture_inputs(root, phase, p, source_pin, fit_pin, cal_pin):
    root = Path(root)
    trees, paths, fit_names = [], [], None
    if phase != "fixture":
        fixture_ready(root, source_pin)
        trees += ["fixture", "PHASE_RUNS/fixture"]
    if phase in ("seal-fit", "calibrate", "confirm"):
        fit_phase_registry(root, p, source_pin)
        fit_names = sorted(
            x.name for x in (root / "PHASE_RUNS").iterdir() if x.name.startswith("fit-")
        )
        trees += ["fit", *("PHASE_RUNS/" + name for name in fit_names)]
    if phase in ("calibrate", "confirm"):
        require_final(root, "FIT_SEAL.json", fit_pin, "seal-fit", source_pin)
        paths += ["FIT_SEAL.json", "PROPOSED_FIT_SEAL.json"]
        trees += ["PHASE_RUNS/seal-fit"]
    if phase == "confirm":
        require_final(root, "CALIBRATION_SEAL.json", cal_pin, "calibrate", source_pin)
        paths += ["CALIBRATION_SEAL.json", "PROPOSED_CALIBRATION_SEAL.json"]
        trees += ["calibration", "PHASE_RUNS/calibrate"]
    tree_sets = {name: tree_files(root, name) for name in trees}
    for values in tree_sets.values():
        paths.extend(values)
    files = {}
    for name in sorted(set(paths)):
        path = root / name
        if path.is_symlink():
            raise ValueError("regular upstream input required")
        files[name] = {"bytes": path.stat().st_size, "sha256": sha(path)}
    return {"files": files, "trees": tree_sets, "fit_phase_names": fit_names}


def check_inputs(root, snapshot):
    root = Path(root)
    for name, expected in snapshot["trees"].items():
        if tree_files(root, name) != expected:
            raise ValueError("upstream file set changed: " + name)
    for name, expected in snapshot["files"].items():
        path = root / name
        if (
            path.is_symlink()
            or path.stat().st_size != expected["bytes"]
            or sha(path) != expected["sha256"]
        ):
            raise ValueError("upstream bytes changed: " + name)
    if snapshot["fit_phase_names"] is not None:
        actual = sorted(
            x.name for x in (root / "PHASE_RUNS").iterdir() if x.name.startswith("fit-")
        )
        if actual != snapshot["fit_phase_names"]:
            raise ValueError("upstream fit phase registry changed")


def publish_final(root, label, phase, intent_pin, value):
    names = {
        "seal-fit": "FIT_SEAL.json",
        "calibrate": "CALIBRATION_SEAL.json",
        "confirm": "RESULT.json",
    }
    if phase not in names:
        return None
    name = names[phase]
    if value["prepared_path"] != "PROPOSED_" + name:
        raise ValueError("unexpected provisional output path")
    body = pinned(Path(root) / value["prepared_path"], value["prepared_pin"])
    if body["status"] != "prepared":
        raise ValueError("provisional output status differs")
    binding = {"label": label, "intent_pin": intent_pin, **value}
    body = dict(body, status="completed", phase_binding=binding)
    return {"path": name, "sha256": write(Path(root) / name, body)}

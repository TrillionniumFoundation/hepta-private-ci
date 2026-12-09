"""Original inventory, all media, native value and risk-primal readback."""

from fractions import Fraction as F
import gzip
import json

from admission import read, require, sha


def verify_inventory(root):
    declared = read(root / "ALL_FILES.json")["files"]
    paths = list(root.rglob("*"))
    require(not any(path.is_symlink() for path in paths)
            and {path.relative_to(root).as_posix() for path in paths if path.is_file()} == set(declared) | {"ALL_FILES.json"},
            "Missing, extra or aliased original scientific evidence")
    for name, row in declared.items():
        path = root / name
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "An original scientific artifact changed: " + name)
    return sha(root / "ALL_FILES.json")


def verify_case(directory, declared, row):
    require(read(directory / "CASE.json") == declared, "Original case identity changed")
    objective = read(directory / "NDU_OBJECTIVE.json")
    require(sha(directory / "NDU_OBJECTIVE.json") == row["ndu_receipt_sha256"]
            and sha(directory / "RISK_LOSS.json.gz") == row["risk_loss_sha256"]
            and sha(directory / "TARGETS.json") == row["target_receipt_sha256"], "Native loss or full-target binding changed")
    with gzip.open(directory / "RISK_LOSS.json.gz", "rt") as handle:
        risk = json.load(handle)
    require(risk["complete_form_count"] == 8, "Complete original risk forms were not retained")
    for metric, arm, estimator in (("joint", "joint", "target_text_rb"), ("marginal", "marginal", "target_text_rb"),
                                   ("joint_sampled_text", "joint", "target_rb")):
        form = next(form for form in risk["new_forms"] if form["arm"] == arm and form["estimator"] == estimator)
        require(form["risk"]["actual_cpu_hex"] == row[metric].hex(), "Reported risk differs from original full loss")
    require(objective["root_inverse_intervals"] == row["root_inverse_intervals"]
            and objective["case_mean_inverse_hex"] == row["ndu_J"].hex() and objective["root_count"] == 4,
            "Reported recursive value differs from its original four-root value")
    intervals = [tuple(map(F, pair)) for pair in row["root_inverse_intervals"]]
    average = [sum(pair[k] for pair in intervals) / 4 for k in (0, 1)]
    require([str(value) for value in average] == objective["case_mean_inverse_interval"]
            and max(abs(F.from_float(row["ndu_J"]) - value) for value in average) <= F(1, 10**12),
            "Reported actual NDU primal left its outward native interval")
    leaves = list(directory.glob("tree-*/**/DELIVERY.json"))
    require(len(leaves) == row["actual_outputs"], "An actual RR output is missing or duplicated")
    filenames = {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}
    for file in leaves:
        receipt = read(file)
        require(receipt["status"] == "delivered" and receipt["service_account"]["spent_service_credits"] == 185
                and {name: sha(file.parent / "media" / filename) for name, filename in filenames.items()} == receipt["media_sha256"],
                "An original complete delivered media bundle changed")
    return {"native_outputs_rechecked": len(leaves), "original_loss_forms": 8}

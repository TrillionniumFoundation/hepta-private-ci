"""One saved-pixel extraction and one continuous empirical diagnostic."""
from video_quadratic_coefficients import extract_saved_coefficients
from video_quadratic_io import error_record
from video_continuous_ndu_v2 import solve

EXPECTED_COUNTS = {
    "windows_completed": 34, "fp32_words_validated": 1671168,
    "fp32_dyadic_decodes": 3342336, "pixel_tuples_reduced": 417792,
    "model_calls": 0, "torch_imports": 0, "pickle_executions": 0,
    "optimizer_calls": 0, "root_calls": 0,
}


def qualify(inputs, report):
    if type(report) is not dict or report:
        raise ValueError("fresh combined diagnostic report required")
    report.update({
        "schema": "hepta.video.continuous-diagnostic.work.v1",
        "status": "ENTERED", "input": inputs,
        "reader_calls": 0, "reader_returns": 0, "reader_journal": {},
        "optimizer_calls": 0, "optimizer_returns": 0, "optimizer_journal": {},
        "first_error": None, "secondary_errors": [],
        "original_policy_changed": False, "new_holdout": False,
        "model_calls": 0, "training_updates": 0, "policy_activations": 0,
    })
    try:
        if inputs["schema"] != "hepta.video.continuous-diagnostic.inputs.v1":
            raise ValueError("combined fixed input schema")
        report["reader_calls"] += 1
        document = extract_saved_coefficients(inputs["archive_path"], inputs["binding_path"],
                                             report["reader_journal"])
        report["reader_result"] = document
        report["reader_returns"] += 1
        if document["w0"] != ["263664964253", "2199023255552"]:
            raise ValueError("original fixed weight changed")
        if any(document["counts"][k] != n for k, n in EXPECTED_COUNTS.items()):
            raise ValueError("fixed pixel reader count mismatch")
        if document["reading_scope"]["new_heldout_claim"] is not False:
            raise ValueError("diagnostic scope changed")
        report["optimizer_calls"] += 1
        output = solve(document, report["optimizer_journal"])
        report["optimizer_result"] = output
        report["optimizer_returns"] += 1
        if output["status"] != "TARGET_GAP_REACHED":
            report["status"] = "BOUNDED_INCOMPLETE"
            raise ValueError("continuous target gap not reached; valid returned bounds retained")
        if (output["budget"]["root_calls"] > 48 or output["budget"]["midpoints"] > 40
                or output["scope"]["model_calls"] != 0
                or output["scope"]["policy_activations"] != 0):
            raise ValueError("continuous diagnostic scope or resource mismatch")
        report["status"] = "COMPLETE"
        return report
    except BaseException as error:
        report["first_error"] = error_record(error)
        if report["status"] != "BOUNDED_INCOMPLETE":
            report["status"] = "FAILED"
        raise

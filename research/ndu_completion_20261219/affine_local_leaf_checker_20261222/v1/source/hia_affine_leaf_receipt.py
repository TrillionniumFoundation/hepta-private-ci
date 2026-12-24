"""Optional existing ArtifactStore query custody; no new service, owner or claim."""
from hashlib import sha256
from pathlib import Path

from .hia_safe_core import ARTIFACT_OBLIGATIONS, require
from .hia_affine_leaf_binding import SCHEMA, PROFILE, PINS, LEAVES


def check_local_receipt(report, read_query):
    require(type(report) is dict and report.get("schema") == SCHEMA
            and report.get("profile") == PROFILE, "local receipt scope")
    for key in ("whole_affine_lowering_refinement", "machine_checked_hardware_ISA_refinement",
                "production_adoption_authority", "serialized_receipt_authorizes_execution"):
        require(report.get(key) is False, "local receipt must not promote " + key)
    subject = report["subject"]
    require(subject["full_source_sha256"] == PINS["source"][1]
            and subject["full_flat_image_sha256"] == PINS["image"][1]
            and subject["local_functions"] == list(LEAVES), "local receipt subject")
    expected = [(name, obligation, answer) for name in LEAVES
                for obligation, answer in ARTIFACT_OBLIGATIONS]
    rows = report["obligations"]
    require(type(rows) is list and len(rows) <= 15, "local query prefix")
    names = set()
    for position, (row, (name, obligation, answer)) in enumerate(zip(rows, expected)):
        require(row["function"] == name and row["name"] == obligation
                and row["expected"] == answer, "local query order")
        filename = row["query_file"]
        wanted = name + "-" + str(position % 5).zfill(2) + "-" + obligation + ".smt2"
        require(type(filename) is str and filename == wanted and filename not in names,
                "local query filename")
        names.add(filename)
        raw = read_query(filename)
        require(type(raw) is bytes and len(raw) == row["query_bytes"] <= 1048576
                and sha256(raw).hexdigest() == row["query_sha256"],
                "retained local query bytes")
    if report.get("complete") is True:
        require(report.get("status") == "smt_validated_local"
                and report.get("local_ok") is True and report.get("first_error") is None
                and len(rows) == 15 and len(report["leaves"]) == 3,
                "complete local evidence")
        require(all(row.get("started") is True and row.get("returned") is True
                    and row.get("result") == row["expected"] for row in rows),
                "complete local query outcomes")
        require([row["function"] for row in report["leaves"]] == list(LEAVES)
                and all(row["completed"] is True for row in report["leaves"]),
                "complete local body inventory")
    else:
        require(report.get("local_ok") is False, "partial local evidence cannot pass")
    # This reader only verifies custody/shape; it does not prove the solver answer.
    return {"custody_checked": True, "whole_affine_proved": False,
            "execution_or_adoption_authorized": False}


def retain_queries_in_existing_store(store, report, query_directory):
    """Use the same put/get kind as HIAAgentService machine proof custody."""
    root = Path(query_directory)

    def read_query(name):
        with (root / name).open("rb") as stream:
            raw = stream.read(1048577)
        require(len(raw) <= 1048576, "retained query read cap")
        return raw

    check_local_receipt(report, read_query)
    references = []
    for row in report["obligations"]:
        raw = read_query(row["query_file"])
        ref = store.put(raw, "machine-validation-query")
        reread, _metadata = store.get(ref, kind="machine-validation-query")
        require(type(reread) is bytes and reread == raw, "existing store query readback")
        references.append({"name": row["query_file"], "sha256": row["query_sha256"],
                           "artifact": ref})
    return {"scope": PROFILE, "queries": references, "validation": report,
            "lowering_refinement_satisfied": False, "production_adopted": False}

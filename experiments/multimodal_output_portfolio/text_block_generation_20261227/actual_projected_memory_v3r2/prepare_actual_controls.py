"""Bind the qualified T source to its verified GitHub publication."""
import base64
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
SOURCE = WORK / "runtime_hia_text_block_producer_v3r2"

def save_new(name, raw):
    with (HERE / name).open("xb") as stream:
        stream.write(raw)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()

def main():
    state = json.loads((WORK / "root_stage462/PUBLICATION_STATE.json").read_text())
    assert state["verified"] and state["branch_updated"] and state["tree_verified"]
    assert state["parent"] == "ebb97d930c005b252c7def2e144696c0b83870ec"
    assert state["expected_subtrees"]["t_source"] == "c986f621347576dadf95fb29635619b0cb6ae9d3"
    cohort = (SOURCE / "metadata/ROOT_COHORT_INPUT_BINDING.proposed.json").read_bytes()
    cohort_sha = hashlib.sha256(cohort).hexdigest()
    assert len(cohort) == 6628
    assert cohort_sha == "7333bbd1d319627f2eb4c8c4f123c8c5c1afbe2ff13f2a1e33c3b0bc4458c171"
    pub = json.loads((SOURCE / "metadata/ROOT_ACTUAL_PUBLICATION.template.json").read_text())
    pub.update(commit=state["commit"], tree=state["tree"], cohort_binding_sha256=cohort_sha)
    pub_raw = encoded(pub)
    pub_sha = hashlib.sha256(pub_raw).hexdigest()
    request = json.loads((SOURCE / "metadata/NORMAL_START.template.json").read_text())
    replacements = {"PENDING_ACTUAL_PUBLISHED_COMMIT": state["commit"],
                    "PENDING_ACTUAL_PUBLICATION_SHA256": pub_sha,
                    "PENDING_ACTUAL_COHORT_BINDING_SHA256": cohort_sha}
    request["args"] = [replacements.get(arg, arg) for arg in request["args"]]
    assert "PENDING" not in json.dumps([pub, request])
    assert request["idempotency_key"] == "ndu-text-block-first-real-29c21622-20261226-v3"
    uploads = []
    identities = {}
    for name, raw in [("ROOT_ACTUAL_PUBLICATION.json", pub_raw),
                      ("ROOT_COHORT_INPUT_BINDING.json", cohort)]:
        identities[name] = save_new(name, raw)
        uploads.append({"host": "rog", "path": request["cwd"] + "/" + name,
                        "expected_version": "absent",
                        "data_base64": base64.b64encode(raw).decode("ascii")})
    identities["NORMAL_REQUEST.json"] = save_new("NORMAL_REQUEST.json", encoded(request))
    save_new("CONTROL_UPLOAD_REQUESTS.json", encoded(uploads))
    save_new("CONTROL_IDENTITIES.json", encoded(identities))
    print(json.dumps({"commit": state["commit"], "tree": state["tree"],
                      "identities": identities, "scientific_start_performed": False}))

if __name__ == "__main__":
    main()

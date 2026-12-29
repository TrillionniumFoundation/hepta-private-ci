"""Pure frozen-source/actual-Root-port binding; no process or numerical call."""
import hashlib
import json


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _json(text):
    def unique(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON key")
            result[key] = value
        return result
    def reject(value):
        raise ValueError("non-finite JSON constant: "+value)
    return json.loads(text, object_pairs_hook=unique, parse_constant=reject)


def bind(files, root_acceptance_text, root_review_text):
    """Root supplies its actual review/acceptance, including parent actual review."""
    acceptance = _json(root_acceptance_text)
    freeze_text = files["SOURCE_FREEZE.json"]
    freeze = _json(freeze_text)
    expected_torch = _json(files["authority/PARENT_TORCH_RESULT_EXPECTATION.json"])
    original_inputs = _json(files["ORIGINAL_INPUTS.json"])
    if (acceptance.get("schema") != "ndu.hia.torch-full20.root-admission.v1"
            or acceptance.get("accepted") is not True or acceptance.get("accepted_by") != "/root"
            or acceptance.get("review_sha256") != _sha(root_review_text.encode())
            or acceptance.get("source_freeze_sha256") != _sha(freeze_text.encode())
            or acceptance.get("menu_sha256") != _sha(files["FIXED_MENU.json"].encode())
            or acceptance.get("image_binding_template_sha256") != _sha(files["ARTIFACT_BINDING.json"].encode())
            or acceptance.get("torch_environment_extract_sha256") != _sha(files["authority/TORCH_ENVIRONMENT.original-extract.json"].encode())
            or acceptance.get("original_inputs_sha256") != _sha(files["ORIGINAL_INPUTS.json"].encode())
            or acceptance.get("parent_torch_expectation_sha256") != _sha(files["authority/PARENT_TORCH_RESULT_EXPECTATION.json"].encode())
            or acceptance.get("accepted_parent_torch_result") != expected_torch["expected_result"]
            or acceptance.get("accepted_parent_P160_result") != original_inputs["parent_p160_identity"]):
        raise ValueError("actual Root source/menu/input/parent qualification join failed")
    for key, width in (("session_id", 64), ("review_blob", 40),
                       ("parent_torch_actual_review_sha256", 64)):
        value = acceptance.get(key)
        if type(value) is not str or len(value) != width or any(c not in "0123456789abcdef" for c in value):
            raise ValueError("actual Root "+key+" required")
    if len(root_acceptance_text.encode()) > 65536:
        raise ValueError("Root acceptance text cap")
    selected = []
    for pin in freeze["files"]:
        content = files[pin["filename"]]
        raw = content.encode()
        if len(raw) != pin["bytes"] or _sha(raw) != pin["sha256"]:
            raise ValueError("source member changed: "+pin["filename"])
        selected.append({"filename": pin["filename"], "content": content})
    if len(selected) != 36 or sum(len(row["content"].encode()) for row in selected) > 1572864:
        raise ValueError("fixed deployed source count/byte cap")
    payload = {"schema": "ndu.hia.torch-full20.payload.v1", "source_freeze_text": freeze_text,
               "files": selected, "root_acceptance_text": root_acceptance_text}
    stdin = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    if len(stdin.encode()) > 1048576:
        raise ValueError("stdin cap")
    request = _json(files["REQUEST_TEMPLATE.json"])
    request["args"] = ["-I", "-B", "-S", "-c", files["BOOTSTRAP.py"]]
    request["stdin"] = stdin
    return {"request": request, "stdin_bytes": len(stdin.encode()), "stdin_sha256": _sha(stdin.encode()),
            "scope": "bound only; no dispatch, runtime or numerical acceptance"}

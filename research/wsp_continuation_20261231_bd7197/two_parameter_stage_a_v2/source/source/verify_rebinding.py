"""Metadata-only comparison; parses Python but never imports target modules."""
import ast, hashlib, json, sys
from pathlib import Path
def need(ok, message):
    if not ok:
        raise ValueError(message)
def descriptor(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def main():
    root = Path(sys.argv[1]).resolve()
    proof = json.loads((root/"MECHANICAL_REBINDING.json").read_text())
    results = {}
    for path in ("source/stage_a_colab.py","source/two_parameter_contract.py","source/materialize_once.py"):
        old = (root/"history/original_v1"/path).read_bytes()
        new = (root/path).read_bytes()
        need(len(old) <= 128 << 10 and len(new) <= 128 << 10, "Bounded public source")
        need(descriptor(old) == proof["identities"][path]["old"] and
             descriptor(new) == proof["identities"][path]["new"], "Exact comparison inputs")
        normalized = new.decode()
        if path == "source/materialize_once.py":
            for a,b in proof["normalization_pairs"]:
                normalized = normalized.replace(a,b)
        elif path == "source/stage_a_colab.py":
            normalized = normalized.replace(proof["new_execution_id"],proof["old_execution_id"])
        need(normalized.encode() == old, "Only declared whole-source replacements")
        need(ast.dump(ast.parse(normalized),include_attributes=False) ==
             ast.dump(ast.parse(old.decode()),include_attributes=False), "Normalized AST equality")
        results[path] = {"normalized_whole_source_equal":True,"normalized_ast_equal":True}
    print(json.dumps({"schema":"hepta.two-parameter-stage-a.mechanical-ast-check.v2",
                     "checks":results,"target_imports":0,"scientific_calls":0},sort_keys=True))
if __name__ == "__main__":
    main()

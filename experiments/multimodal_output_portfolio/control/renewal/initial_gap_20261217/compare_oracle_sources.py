import ast, hashlib, json, pathlib
root = pathlib.Path("/tmp/hepta-initial-gap-independent-20261217-v2")
old = pathlib.Path("/tmp/hepta-initial-gap-independent-20261217/verify_initial_gap.py")
new = root / "verify_initial_gap.py"
names = {"pi_decimal","reflection_log_density","decimal_reference","compare_float","represented_boundary","hex_inputs","density_check","sampling_check","broadcast_check","reject_check"}
assigns = {"EXPECTED_SHA256","EXPECTED_BYTES","MAX_COUNT","PRECISIONS","FLOAT_TOLERANCE","DIFFERENCE_TOLERANCE","density_cases","sampling_cases","reject"}
def node_hashes(path):
    out = {}
    for n in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(n, ast.FunctionDef) and n.name in names:
            out[n.name] = hashlib.sha256(ast.dump(n).encode()).hexdigest()
        if isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id in assigns:
                    out[t.id] = hashlib.sha256(ast.dump(n).encode()).hexdigest()
    return out
before, after = node_hashes(old), node_hashes(new)
assert before == after and len(before) == 19
result = {"scope":"actual static AST comparison, no additional kernel execution",
          "old_source_sha256":hashlib.sha256(old.read_bytes()).hexdigest(),
          "new_source_sha256":hashlib.sha256(new.read_bytes()).hexdigest(),
          "same_kernel_pin":True, "same_40_cases_and_expected_values":True,
          "same_tolerances":True, "unchanged_ast_sha256":before,
          "allowed_changes":["suite-level progress writes and failure writes",
                             "case timing and prior-attempt metadata",
                             "explicit supervisor CPU15/16 and wall30 limits"]}
(root / "oracle_change_identity.json").write_text(json.dumps(result,indent=2)+"\n")
out = {}
for name in ("README.md","oracle_change_identity.json"):
    b=(root/name).read_bytes()
    out[name]={"content":b.decode(),"bytes":len(b),"lines":len(b.splitlines()),"sha256":hashlib.sha256(b).hexdigest()}
print(json.dumps(out))

"""Read-only source-text comparison; no Hepta import or numerical execution."""
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
KERNEL = HERE.parent / "native_lsq159_kernel_v1"

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def split_functions(text):
    rows = {}
    for match in re.finditer(r"(?ms)^fn ([A-Za-z0-9_]+)\(.*?^end\n", text):
        if match.group(1) in rows:
            raise ValueError("duplicate function")
        rows[match.group(1)] = match.group(0)
    return rows

def alpha_text(text):
    names = {}
    def replace(match):
        token = match.group(0)
        if token not in names:
            names[token] = "v" + str(len(names))
        return names[token]
    return re.sub(r"\bv[0-9]+\b", replace, text)

def main():
    roles = {
        "kernel": (KERNEL / "LDL159.hia", "394f5f65e8806ab1f6b3f92bb091af2b4b1bc60d881e021645647f21a781987e"),
        "builder": (KERNEL / "BUILD_LDL159.py", "ba385115f51cdedd0b3b96d1aeb6a91b0513bf124a17d38435efbe385472b160"),
        "rn64": (HERE / "source_evidence/RN64_PRIMITIVES.hia", "1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2"),
        "division": (HERE / "source_evidence/DIVISION_PRIMITIVES.hia", "81e610a175d8bd9fbeecc363c460929bd0437c2b45d391a7b9508cb97dac67db"),
    }
    raw = {}
    for role, (path, sha) in roles.items():
        raw[role] = path.read_bytes()
        assert pin(raw[role])["sha256"] == sha
    new = split_functions(raw["kernel"].decode())
    old = split_functions(raw["rn64"].decode())
    div = split_functions(raw["division"].decode())
    checks = []
    for name in ("shr_jam64", "round_pack64", "f64_add_word", "f64_mul_word", "load_word64"):
        assert alpha_text(new[name]) == alpha_text(old[name])
        checks.append({"function": name, "exact_text_equal": new[name] == old[name],
                       "alpha_text_equal": True, "source": "rn64"})
    name = "f64_div_word"
    assert alpha_text(new[name]) == alpha_text(div[name])
    checks.append({"function": name, "exact_text_equal": new[name] == div[name],
                   "alpha_text_equal": True, "source": "division"})
    for role, (path, _) in roles.items():
        assert path.read_bytes() == raw[role]
    result = {
        "schema": "hepta.ldl159.static-helper-source-comparison.v1",
        "status": "passed_static_text_only",
        "inputs": {role: {"path": str(roles[role][0]), **pin(data)} for role, data in raw.items()},
        "checks": checks, "new_function_count": len(new), "all_sources_after_equal": True,
        "counts": {"HIA_parse": 0, "HIA_verify": 0, "source_emission": 0, "oracle": 0,
                   "menu": 0, "Core": 0, "native": 0, "model": 0, "solver": 0},
        "scope": "source lexical alpha-renaming identity only; not compilation or execution qualification",
    }
    output = HERE / "STATIC_HELPER_IDENTITY.json"
    data = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with output.open("xb") as f:
        f.write(data)
    print(json.dumps({"path": str(output), **pin(data), "status": result["status"]}))

if __name__ == "__main__":
    main()

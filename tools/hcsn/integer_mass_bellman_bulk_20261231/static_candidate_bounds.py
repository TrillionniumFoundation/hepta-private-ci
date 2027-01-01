"""Source-only loop/CFG tick certificate; imports no Hepta and runs no HIA."""
from pathlib import Path
import functools
import hashlib
import importlib.util
import json
import re

ROOT = Path(__file__).parent
SOURCE = ROOT / "integer_mass_bellman_bulk_v1.hepta"
EXPECTED = "9ab814164f9dd60b3ca60fd955a2dc97bde4657e8e28ec5547118bfac68e9444"
spec = importlib.util.spec_from_file_location("source_counts", ROOT / "source_cost_model.py")
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)


def candidate_functions():
    data = SOURCE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == EXPECTED
    functions = {}
    fn = block = None
    for line in data.decode().splitlines():
        if line.startswith("fn "):
            m = re.match(r"fn (\w+)\(([^)]*)\)", line)
            fn = {"name": m[1], "params": [p.split(":")[0] for p in m[2].split(",") if p],
                  "blocks": {}, "constants": {}}
            functions[m[1]] = fn
        elif line.startswith("block "):
            m = re.match(r"block (\w+)\(([^)]*)\)", line)
            block = {"lines": [], "successors": [], "name": m[1]}
            fn["blocks"][m[1]] = block
        elif line.startswith("  "):
            text = line.strip()
            block["lines"].append(text)
            if " = const() " in text:
                fn["constants"][text.split(":", 1)[0]] = json.loads(text.split("const() ", 1)[1])["value"]
            if text.startswith("jump "):
                block["successors"] = [re.match(r"jump (\w+)\(", text)[1]]
            elif text.startswith("branch "):
                block["successors"] = re.findall(r"(\w+)\(", text)
    return functions


class CandidateBounds(base.Bounds):
    @functools.lru_cache(None)
    def cost(self, name, args=()):
        if name not in {"im_zero", "im_copy", "im_multiply"}:
            return super().cost(name, args)
        f = base.functions[name]
        values = dict(zip(f["params"], args))
        values.update(f["constants"])

        def local(label):
            count = len(f["blocks"][label]["lines"])
            for text in f["blocks"][label]["lines"]:
                m = re.search(r'call\(([^)]*)\) \{"function":"(\w+)"\}', text)
                if m:
                    count += self.cost(m[2], tuple(values.get(x) for x in m[1].split(",") if x))
            return count

        def acyclic(entry, forbidden, special=None):
            special = {} if special is None else special
            visiting = set()

            @functools.lru_cache(None)
            def walk(label):
                if label in special:
                    return special[label]
                assert label not in visiting, (name, label, "unsummarized loop")
                visiting.add(label)
                children = f["blocks"][label]["successors"]
                included = [walk(x) for x in children if x not in forbidden]
                assert not children or included
                result = local(label) + max(included, default=0)
                visiting.remove(label)
                return result

            return walk(entry)

        if name in {"im_zero", "im_copy"}:
            return 1 + acyclic("entry", {"scalar_entry"})
        a, b = min(args[3], self.cap), min(args[5], self.cap)
        high_loop = 177 * local("high_loop") + 176 * local("high_item") + local("high_done")
        tail = acyclic("copy_dispatch", {"copy"}, {"high_loop": high_loop})
        return (1 + local("entry") + (a + 1) * local("outer") + a * local("row")
                + a * (b + 1) * local("inner") + a * b * local("item")
                + a * local("row_end") + tail)


def run():
    original = base.functions
    candidate = candidate_functions()
    assert set(original) == set(candidate)
    changed = [name for name in original if original[name] != candidate[name]]
    assert changed == ["im_zero", "im_copy", "im_multiply"]
    result = {
        "schema": "hepta.audit.bulk-candidate-source-tick-certificate.v1",
        "original_sha256": base.EXPECTED, "candidate_sha256": EXPECTED,
        "runtime_git_blob": "fc63fc236a4cbf56e4445c6b7e14ffc5e08feae4",
        "static_budget_rule_source_git_blob": "d1933d7f903770ca68b5cee99bc9a2617a5bf369",
        "tick_rule": "one tick per invoke, opcode and terminator; no chain/drop in this source",
        "preconditions": [
            "all im_zero/im_copy call sites satisfy the fast-path range/overlap conditions",
            "all im_multiply destinations satisfy product/overflow-disjoint fast-path ranges",
            "small-head certificate additionally requires every multiplication operand below 2^128",
            "small-head magnitude assumption applies only to frozen ordinary 1/2,3/4,1/64,H3 query",
        ],
        "candidate_HIA_verified": False, "HIA_compiler_calls": 0, "CoreVM_calls": 0, "native_calls": 0,
        "changed_functions": changed, "bounds": {},
    }
    for functions, cls, role in [(original, base.Bounds, "original"), (candidate, CandidateBounds, "candidate")]:
        base.functions = functions
        for cap, label in [(176, "full_limb_width"), (4, "conditional_frozen_head_4_active_limbs")]:
            b = cls(cap)
            maximum = b.cost("integer_mass_bellman", (None, None, None))
            result["bounds"][label + ":" + role] = {"max_vm_ticks": maximum,
                "function_maxima": {k: max(v) for k, v in sorted(b.seen.items())}}
    b = CandidateBounds(4)
    result["candidate_primitive_ticks"] = base.P
    result["candidate_fast_helper_ticks"] = {
        "im_zero_max": b.cost("im_zero", (None, 0, 176)),
        "im_copy_max": b.cost("im_copy", (None, 0, 0, 176)),
        "im_multiply_176_by_176_cap4": b.cost("im_multiply", (None, 0, 0, 176, 0, 176)),
    }
    result["producer_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    result["source_cost_model_sha256"] = hashlib.sha256((ROOT / "source_cost_model.py").read_bytes()).hexdigest()
    return result


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, help="optional create-only JSON report path")
    arguments = parser.parse_args()
    result = run()
    if arguments.out is not None:
        with arguments.out.open("x") as stream:
            json.dump(result, stream, sort_keys=True, indent=2)
            stream.write("\n")
    print(json.dumps(result, sort_keys=True, indent=2))

"""Check code equivalence of the CPU and pinned Colab C loops, not equal floats."""
import ast
import hashlib
import json
from pathlib import Path
import sys
from textwrap import dedent

PIN = "1eab1651d73eca62c02b642e9df3c24a006bc0e66d4a8036374436ec0d1c3d5b"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Normalize(ast.NodeTransformer):
    def visit_Constant(self,node):
        if node.value == "cuda":
            return ast.Constant(value="cpu")
        return node

    def visit_Expr(self,node):
        if isinstance(node.value,ast.Call):
            fn = ast.unparse(node.value.func)
            if fn in ("torch.cuda.synchronize", "torch.cuda.empty_cache"):
                assert not node.value.args and not node.value.keywords
                return None
            if fn == "print" and ast.unparse(node.value.args[0]) == "'C'":
                return None
        return self.generic_visit(node)


def segment(data, start, end):
    text = data.decode()
    section = text[text.index(start):text.index(end,text.index(start)+len(start))]
    parsed = ast.parse(dedent(section))
    normalized = ast.dump(Normalize().visit(parsed),include_attributes=False)
    return sha(normalized.encode())


def check(gpu,cpu):
    if sha(gpu) != PIN:
        raise ValueError("Not the original SCAN 0 source")
    result = dict(gpu_sha256=sha(gpu), cpu_sha256=sha(cpu), matching_sections=[])
    for name, start, end in [
        ("data", "    new,old=test_rows", "    out['inputs']"),
        ("mask_and_parity", "    assert PUBLIC_PATCH['base_sha256']", "    del model,xt,yt,direct_grad"),
        ("training_and_selection", "    baseline_c={k:K.predict", "    out['full_study_complete']")]:
        if segment(gpu,start,end) != segment(cpu,start,end):
            raise ValueError("Section differs: " + name)
        result["matching_sections"].append(name)
    return result


if __name__ == "__main__":
    print(json.dumps(check(Path(sys.argv[1]).read_bytes(), Path(__file__).with_name("cpu_shard.py").read_bytes()), indent=2))

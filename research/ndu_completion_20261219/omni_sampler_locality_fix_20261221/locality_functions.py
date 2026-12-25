"""Extract the fixed patched method and unchanged helpers after the byte gate."""
import ast
import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Optional, Union

from locality_common import identity, require
from prepare_candidate import prepare


def load_functions(torch, environment, plan):
    generation = Path(environment["files"]["generation_source"]["path"])
    modeling = Path(environment["files"]["modeling_source"]["path"])
    for path, key in ((generation, "generation_source"), (modeling, "modeling_source")):
        require(identity(path) == {k: environment["files"][key][k] for k in ("bytes", "sha256")}, "Fixed source")
    text, patch = prepare(generation)
    require(hashlib.sha256(text.encode()).hexdigest() == plan["projected_source_sha256"], "Fixed projection")
    require(patch == Path(__file__).with_name("LOCALITY.patch").read_text(), "Exact reviewed patch")
    original_tree, tree = ast.parse(generation.read_bytes()), ast.parse(text)
    old = {n.name: n for n in original_tree.body if isinstance(n, ast.FunctionDef)}
    top = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    names = ("top_p_logits", "top_k_logits", "sample_tokens")
    for name in names:
        require(ast.dump(old[name], include_attributes=True) == ast.dump(top[name], include_attributes=True), "Unchanged helper")
    mixin = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "DreamGenerationMixin"]
    require(len(mixin) == 1, "One mixin")
    methods = [n for n in mixin[0].body if isinstance(n, ast.FunctionDef) and n.name == "_sample"]
    require(len(methods) == 1, "One candidate sample method")
    method, nodes = methods[0], [top[name] for name in names] + methods
    require(all(not n.decorator_list for n in nodes), "No removed decorator")
    menus = [n.lineno for n in ast.walk(method) if isinstance(n, ast.If)
             and isinstance(n.test, ast.Name) and n.test.id == "transfers"]
    require(len(menus) == 1, "One precommit menu observation point")
    interfaces = [n for n in ast.walk(ast.parse(modeling.read_bytes()))
                  if isinstance(n, ast.FunctionDef) and n.name == "forward_dream"]
    require(len(interfaces) == 1, "One original forward interface")
    arguments = [a.arg for a in interfaces[0].args.args]
    require(arguments[:4] == ["self", "input_ids", "attention_mask", "position_ids"]
            and "inputs_embeds" in arguments, "Declared Spy interface")
    namespace = dict(torch=torch, F=torch.nn.functional, dists=torch.distributions,
        Optional=Optional, Union=Union, DreamGenerationConfig=SimpleNamespace,
        DreamModelOutput=SimpleNamespace, tqdm=lambda values: iter(values))
    code = compile(ast.Module(body=nodes, type_ignores=[]), "hepta-locality-candidate/generation_utils.py",
                   "exec", dont_inherit=True, optimize=0)
    exec(code, namespace)
    functions = {n.name: dict(first_line=n.lineno, last_line=n.end_lineno,
        source_segment=ast.get_source_segment(text, n), ast_sha256=hashlib.sha256(
        ast.dump(n, include_attributes=True).encode()).hexdigest()) for n in nodes}
    return namespace, dict(candidate_source=text, patch=patch, functions=functions,
        menu_observation_line=menus[0], model_module_imported=False, real_model_forward=False)

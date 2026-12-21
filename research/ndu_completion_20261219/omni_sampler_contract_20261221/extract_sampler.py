"""Future execution extracts four unchanged AST nodes; never imports the model."""
import ast
import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Optional, Union

from common import identity, require

NAMES = ("top_p_logits", "top_k_logits", "sample_tokens", "_sample")


def load_functions(torch, generation_entry, modeling_entry):
    generation = Path(generation_entry["path"])
    modeling = Path(modeling_entry["path"])
    for path, entry in ((generation, generation_entry), (modeling, modeling_entry)):
        require(identity(path) == {k: entry[k] for k in ("bytes", "sha256")}, "Fixed original source")
    text = generation.read_text(encoding="utf-8")
    tree = ast.parse(text, filename=str(generation))
    top = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    mixins = [node for node in tree.body if isinstance(node, ast.ClassDef)
              and node.name == "DreamGenerationMixin"]
    require(len(mixins) == 1, "One original generation mixin")
    methods = [node for node in mixins[0].body if isinstance(node, ast.FunctionDef) and node.name == "_sample"]
    require(len(methods) == 1, "One original sample method")
    nodes = [top[name] for name in NAMES[:-1]] + methods
    require(all(not node.decorator_list for node in nodes), "No removed decorator")
    provenance = {}
    for node in nodes:
        segment = ast.get_source_segment(text, node)
        require(segment is not None, "Original function source segment exists")
        dump = ast.dump(node, annotate_fields=True, include_attributes=True)
        provenance[node.name] = dict(first_line=node.lineno, last_line=node.end_lineno,
            source_segment_sha256=hashlib.sha256(segment.encode()).hexdigest(),
            ast_sha256=hashlib.sha256(dump.encode()).hexdigest(), source_segment=segment,
            ast_dump=dump)
    model_tree = ast.parse(modeling.read_bytes(), filename=str(modeling))
    interfaces = [node for node in ast.walk(model_tree)
                  if isinstance(node, ast.FunctionDef) and node.name == "forward_dream"]
    require(len(interfaces) == 1, "One original forward_dream interface")
    interface = interfaces[0]
    names = [arg.arg for arg in interface.args.args]
    require(names[:4] == ["self", "input_ids", "attention_mask", "position_ids"]
            and "inputs_embeds" in names, "Spy follows the fixed positional/keyword interface")
    namespace = dict(torch=torch, F=torch.nn.functional, dists=torch.distributions,
        Optional=Optional, Union=Union, DreamGenerationConfig=SimpleNamespace,
        DreamModelOutput=SimpleNamespace, tqdm=lambda values: iter(values))
    # No AST transformation, body replacement, imported model module, or stripped annotation.
    extracted = ast.Module(body=nodes, type_ignores=[])
    code = compile(extracted, str(generation), "exec", dont_inherit=True, optimize=0)
    exec(code, namespace)
    require(set(NAMES).issubset(namespace), "All four original functions available")
    require(all(ast.dump(node, annotate_fields=True, include_attributes=True)
                == provenance[node.name]["ast_dump"] for node in nodes), "AST remains unchanged")
    return namespace, dict(original_generation=identity(generation), original_modeling=identity(modeling),
        functions=provenance, interface=dict(first_line=interface.lineno, arguments=names,
        signature_ast=ast.dump(interface.args, include_attributes=True)),
        model_module_imported=False, model_body_executed=False, extraction_transformations=[])

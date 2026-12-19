"""Exact pinned components with complete state binding; no substitute backbone."""
import ast
from abc import ABC, abstractmethod
import gc
import hashlib
import importlib.util
import math
from pathlib import Path
from typing import Any
import numpy as np
import torch
from torch import nn
from einops import rearrange

import quality_contract as C

def tensor_sha(value):
    x = value.detach().reshape(-1)
    h = hashlib.sha256()
    for start in range(0, x.numel(), 1048576):
        block = x[start:start + 1048576].contiguous().cpu()
        h.update(block.view(torch.uint8).numpy().tobytes())
    return h.hexdigest()

def module_hashes(model):
    return {name: tensor_sha(value) for name, value in model.state_dict().items()}

def import_exact(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def extract(path, names, space):
    tree = ast.parse(Path(path).read_text())
    nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names]
    if [node.name for node in nodes] != names:
        raise AssertionError("Pinned definition order: " + str(path))
    chosen = ast.Module(body=nodes, type_ignores=[])
    digest = hashlib.sha256(ast.dump(chosen, include_attributes=False).encode()).hexdigest()
    exec(compile(ast.fix_missing_locations(chosen), str(path), "exec"), space)
    return digest

def official_preprocess(source_root):
    from PIL import Image
    from torchvision.transforms import Compose, Resize, CenterCrop, ToTensor, Normalize, InterpolationMode
    source_root = Path(source_root)
    for name, expected in C.CLIP_SOURCES.items():
        C.checked(source_root / name, expected)
    space = dict(Image=Image, Compose=Compose, Resize=Resize, CenterCrop=CenterCrop,
                 ToTensor=ToTensor, Normalize=Normalize, BICUBIC=InterpolationMode.BICUBIC)
    ast_sha = extract(source_root / "clip_loader.py", ["_convert_image_to_rgb", "_transform"], space)
    return space["_transform"](224), ast_sha

def load_clip_visual(checkpoint, source_root, device):
    path = C.checked(checkpoint, C.CLIP_SHA)
    module = import_exact(C.checked(Path(source_root) / "clip_model.py", C.CLIP_SOURCES["clip_model.py"]),
                          "pinned_openai_clip_model")
    # This known SHA is the official JIT archive. No pickle fallback and no JIT forward.
    jit_model = torch.jit.load(str(path), map_location="cpu").eval()
    complete = jit_model.state_dict()
    with torch.device("meta"):
        visual = module.VisionTransformer(224, 14, 1024, 24, 16, 768)
        # Mirrors official build_model before load_state_dict, including native target dtypes.
        module.convert_weights(visual)
    schema = visual.state_dict()
    actual = {k[len("visual."):]: v for k, v in complete.items() if k.startswith("visual.")}
    if set(actual) != set(schema):
        raise AssertionError("Exact full CLIP visual parameter/buffer keys")
    expected_parameter_names = set(dict(visual.named_parameters()))
    expected_buffer_names = set(dict(visual.named_buffers()))
    records, native = [], {}
    for name, value in actual.items():
        target = schema[name]
        if value.device.type != "cpu" or tuple(value.shape) != tuple(target.shape):
            raise AssertionError("CLIP visual shape: " + name)
        if not torch.isfinite(value).all():
            raise AssertionError("Nonfinite official visual weight")
        # assign=True must not bypass the dtype casts of official copying load_state_dict.
        converted = value.to(dtype=target.dtype)
        native[name] = converted
        records.append({"name": name, "jit_key": "visual." + name,
                        "kind": "parameter" if name in expected_parameter_names else "buffer",
                        "shape": list(value.shape), "source_dtype": str(value.dtype),
                        "source_sha256": tensor_sha(value), "native_dtype": str(target.dtype),
                        "native_sha256": tensor_sha(converted)})
    visual.load_state_dict(native, strict=True, assign=True)
    if sum(p.numel() for p in visual.parameters()) != C.CLIP_VISUAL_PARAMETERS:
        raise AssertionError("Exact CLIP visual parameter count")
    if (visual.input_resolution != 224 or visual.output_dim != 768
            or tuple(visual.conv1.weight.shape) != (1024, 3, 14, 14)
            or tuple(visual.proj.shape) != (1024, 768)
            or len(visual.transformer.resblocks) != 24):
        raise AssertionError("Exact CLIP ViT-L/14 geometry")
    # Release unneeded text and JIT weights before official CPU upcast.
    del complete, actual, native, schema, jit_model, target, value, converted
    gc.collect()
    if device.type == "cpu":
        visual.float()  # Same CPU post-build operation as official clip.load.
    else:
        visual.to(device)
    visual.eval().requires_grad_(False)
    if any(p.device != device for p in visual.parameters()):
        raise AssertionError("CLIP device binding")
    if device.type == "cpu" and any(p.dtype != torch.float32 for p in visual.parameters()):
        raise AssertionError("Official CPU float behavior")
    active = visual.state_dict()
    for row in records:
        value = active[row["name"]]
        row.update(active_dtype=str(value.dtype), active_sha256=tensor_sha(value))
    del active, value
    return visual, {"source_file_sha256": C.CLIP_SOURCES["clip_model.py"],
                    "official_commit": C.CLIP_CODE, "checkpoint": C.descriptor(path),
                    "architecture": "VisionTransformer(224,14,1024,24,16,768)",
                    "parameters": C.CLIP_VISUAL_PARAMETERS,
                    "named_parameters": sorted(expected_parameter_names),
                    "named_buffers": sorted(expected_buffer_names),
                    "state_bindings": records, "jit_forward_executed": False,
                    "text_model_constructed": False,
                    "loading_equivalence": "Pinned official visual class and canonical build_model target dtype casts, then official CPU float or native CUDA."}

def load_muni(config, device):
    root = Path(config["muni_components_root"])
    loader = import_exact(C.checked(root / "pretrained_components.py", C.LOADER_SHA),
                          "pinned_muni_pretrained_components")
    C.checked(root / "upstream/base.yaml", C.BASE_YAML_SHA)
    space, definitions = loader.load_components(root / "upstream")
    key_map = C.read_json(C.checked(config["key_map"], C.KEY_MAP_SHA))
    invdir = Path(config["inventory_root"])
    manifest = C.read_json(C.checked(invdir / "artifact-manifest.json", C.INVENTORY_SHA))
    for row in manifest["files"]:
        C.checked(invdir / row["path"], row["sha256"], row["bytes"])
    invsummary = C.read_json(invdir / "summary.json")
    if not invsummary["complete"] or not invsummary["checkpoint_loaded"]:
        raise AssertionError("Complete inventory prerequisite")
    inventory = {row["key"]: row for row in C.read_json(invdir / "tensor_inventory.json")["tensors"]}
    weight = C.checked(config["muni_checkpoint"], C.MUNI_SHA, C.MUNI_BYTES)
    cp = torch.load(weight, weights_only=True, mmap=True, map_location="cpu")
    with torch.device("meta"):
        models = {
            "image_encoder_net": space["ResidualMLPFlatEncoder"](
                feat_dim=768, latent_dim=1536, hidden_dim=2048, num_blocks=3, dropout=.1),
            "image_decoder_net": space["MLPFlowDenoiser"](
                token_dim=768, hidden_size=768, depth=10, num_classes=1, label_drop_prob=0.,
                context_dim=768, context_memory_slots=1, context_drop_prob=.1, dropout=.1)}
    bindings = []
    for name in C.SELECTED_COMPONENTS:
        spec = key_map["models"][name]
        container = cp
        for key in spec["container"]:
            container = container[key]
        prefix = spec["prefix"]
        state = {key[len(prefix):]: value for key, value in container.items()
                 if isinstance(key, str) and key.startswith(prefix)}
        schema = models[name].state_dict()
        if set(state) != set(schema) or len(state) != C.COMPONENT_TENSORS[name]:
            raise AssertionError("Exact MUNI selected state keys: " + name)
        tensors = []
        for key, value in state.items():
            invkey = ".".join(spec["container"] + [prefix + key])
            row = inventory[invkey]
            if (value.dtype != torch.float32 or list(value.shape) != list(schema[key].shape)
                    or list(value.shape) != row["shape"] or not row["all_finite"]
                    or tensor_sha(value) != row["logical_bytes_sha256"]):
                raise AssertionError("MUNI inventory binding: " + invkey)
            tensors.append({"parameter": key, "inventory_key": invkey, "shape": row["shape"],
                            "sha256": row["logical_bytes_sha256"]})
        models[name].load_state_dict(state, strict=True, assign=True)
        models[name].eval().requires_grad_(False).to(device=device, dtype=torch.float32)
        if sum(p.numel() for p in models[name].parameters()) != C.COMPONENT_PARAMETERS[name]:
            raise AssertionError("Selected MUNI parameter count")
        bindings.append({"model": name, "parameters": C.COMPONENT_PARAMETERS[name],
                         "state_tensors": C.COMPONENT_TENSORS[name], "tensor_bindings": tensors})
    del cp, container, state, schema, value
    gc.collect()
    # Unchanged sampler and posterior splitter bodies from the pinned upstream files.
    folder = Path(config["cursor_root"]) / "upstream"
    for name, expected in C.FLOW_BLOBS.items():
        if C.git_sha(folder / name) != expected:
            raise AssertionError("Sampler upstream Git identity: " + name)
    flow_space = dict(torch=torch, nn=nn, math=math, Any=Any, ABC=ABC,
                      abstractmethod=abstractmethod, rearrange=rearrange)
    selected = {
        "core.py": ["split_posterior_features", "BaseDecoder"],
        "ops.py": ["make_sequence_grid_pos"],
        "flow.py": ["JiTFlowScheduler", "make_timestep_schedule", "FlowSampler", "FlowDecoderAdapter"]}
    sampler_ast = {name: extract(folder / name, names, flow_space) for name, names in selected.items()}
    return models, flow_space, {"definition_ast_sha256": definitions,
                               "sampler_ast_sha256": sampler_ast, "bindings": bindings}

class LinearMeter:
    def __init__(self, model, is_flow=False):
        self.model, self.is_flow = model, is_flow
        self.calls, self.macs, self.linear_calls = 0, 0, 0
        self.by_layer, self.by_context, self.trace = {}, {}, []
        self.current = None
        self.handles = [model.register_forward_pre_hook(self.root, with_kwargs=True)]
        for name, layer in model.named_modules():
            if isinstance(layer, nn.Linear):
                self.handles.append(layer.register_forward_hook(self.linear_hook(name)))
    def root(self, module, args, kwargs):
        self.calls += 1
        if self.is_flow:
            raw = kwargs.get("raw", args[0] if len(args) > 0 else None)
            context = kwargs.get("context", args[4] if len(args) > 4 else None)
            time_value = kwargs.get("t", args[2] if len(args) > 2 else None)
            y = kwargs.get("y", args[3] if len(args) > 3 else None)
            self.current = "unconditional_context_none" if context is None else "conditional"
            self.by_context.setdefault(self.current, {"batch_calls": 0, "sample_calls": 0, "linear_calls": 0, "mac": 0})
            self.by_context[self.current]["batch_calls"] += 1
            self.by_context[self.current]["sample_calls"] += raw.shape[0]
            self.trace.append({"call": self.calls, "context": self.current, "raw_shape": list(raw.shape),
                               "raw_sha256": tensor_sha(raw), "time": time_value.detach().cpu().tolist(),
                               "class_labels": y.detach().cpu().tolist(),
                               "context_sha256": None if context is None else tensor_sha(context)})
    def linear_hook(self, name):
        def hook(module, inputs, output):
            count = output.numel() // module.out_features * module.in_features * module.out_features
            self.linear_calls += 1
            self.macs += count
            row = self.by_layer.setdefault(name, {"calls": 0, "mac": 0,
                                                  "in_features": module.in_features, "out_features": module.out_features})
            row["calls"] += 1
            row["mac"] += count
            if self.is_flow:
                self.by_context[self.current]["linear_calls"] += 1
                self.by_context[self.current]["mac"] += count
        return hook
    def report(self):
        return {"batch_calls": self.calls, "linear_calls": self.linear_calls, "linear_mac": self.macs,
                "layers": self.by_layer, "contexts": self.by_context, "trace": self.trace}
    def close(self):
        for handle in self.handles:
            handle.remove()
        self.handles.clear()

class ClipMeter:
    """Dense operations implied by actually observed pinned module shapes, not hardware counters."""
    def __init__(self, model):
        self.rows, self.handles = [], []
        for name, layer in model.named_modules():
            if isinstance(layer, nn.Conv2d):
                self.handles.append(layer.register_forward_hook(self.conv(name)))
            elif isinstance(layer, nn.MultiheadAttention):
                self.handles.append(layer.register_forward_hook(self.attention(name)))
            elif isinstance(layer, nn.Linear):
                self.handles.append(layer.register_forward_hook(self.linear(name)))
        self.handles.append(model.register_forward_hook(self.projection))
    def conv(self, name):
        def hook(module, inputs, output):
            if module.groups != 1 or tuple(output.shape[1:]) != (1024, 16, 16):
                raise AssertionError("CLIP patch geometry")
            mac = output.numel() * module.in_channels * math.prod(module.kernel_size)
            self.rows.append({"kind": "patch_conv", "name": name, "input": list(inputs[0].shape),
                              "output": list(output.shape), "mac": mac})
        return hook
    def linear(self, name):
        def hook(module, inputs, output):
            mac = output.numel() // module.out_features * module.in_features * module.out_features
            self.rows.append({"kind": "mlp_linear", "name": name, "input": list(inputs[0].shape),
                              "output": list(output.shape), "mac": mac})
        return hook
    def attention(self, name):
        def hook(module, inputs, output):
            query, key, value = inputs[:3]
            if tuple(query.shape) != (257, 8, 1024) or key.shape != query.shape or value.shape != query.shape:
                raise AssertionError("CLIP self-attention geometry")
            if module.num_heads != 16 or module.embed_dim != 1024 or module.batch_first:
                raise AssertionError("Exact pinned attention geometry")
            length, batch, dim = query.shape
            # Functional MHA QKV/out_proj are not children-forward hooks.
            projection = 4 * batch * length * dim * dim
            pair = 2 * batch * length * length * dim
            self.rows.append({"kind": "attention", "name": name, "input": list(query.shape),
                              "output": list(output[0].shape), "projection_mac": projection,
                              "pair_mac": pair, "mac": projection + pair})
        return hook
    def projection(self, module, inputs, output):
        if tuple(output.shape) != (8, 768) or tuple(module.proj.shape) != (1024, 768):
            raise AssertionError("CLIP projected raw feature")
        self.rows.append({"kind": "final_projection", "name": "visual.proj",
                          "input": [8, 1024], "output": list(output.shape), "mac": 8 * 1024 * 768})
    def report(self):
        kinds = {name: sum(row["kind"] == name for row in self.rows)
                 for name in ("patch_conv", "mlp_linear", "attention", "final_projection")}
        if kinds != {"patch_conv": 1, "mlp_linear": 48, "attention": 24, "final_projection": 1}:
            raise AssertionError("Actual CLIP module coverage: " + str(kinds))
        return {"events": self.rows, "calls": kinds, "dense_mac": sum(row["mac"] for row in self.rows)}
    def close(self):
        for handle in self.handles:
            handle.remove()
        self.handles.clear()

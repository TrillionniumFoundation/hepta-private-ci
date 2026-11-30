"""Load the pinned current ScaleNet source/data/state into an owned study.

Original source extraction is delegated to the reviewed AST loader. No original
top-level main, training loop, broker or live checkpoint is executed or written.
The caller owns the process, source closure, GPU/profile and complete artifact
lifecycle. This module's receipts do not establish those external authorities.
"""
import contextlib
import hashlib
import io
import json
import lzma
import math
import os
from pathlib import Path
import types
import numpy as np
import model_source

SOURCE = dict(bytes=1401539, sha256="434c0cab40491d6049b44ee74d3b7ab57b07bd2676d2a6e365a7f2caf96ae3bb")
FINANCIAL = dict(bytes=2614, sha256="2e3321948f99e6dfebd65d8ea11ab007ba5fca082fe8a6bc34a649a0330f5b28")
STRICT = dict(bytes=1667, sha256="6aeecf6d2687b665bd7b1b2473942ce39d01ab1f9cd7c348047b4d37a394e60a")
DATA_SHA = "612f98bcaf3a61ade11e2504cd0da1620e254e5ad7006d791cd153c37944a65d"
CHECKPOINTS = {
    "full": dict(bytes=4200045, sha256="79afa01977a492080f97022849071cdb5af9e29abea5445a7a51301a3de1fdd3"),
    "noprice": dict(bytes=4200045, sha256="b454fc2115e0be1b5df7e2ac0d7a2ad2e638a178fcad989e7b7601261e267a19"),
}
BINDING = "7e0fba7ae409cdf42092755c0b31e9b81ed8243eb3fc8d34afea51644e27d60e-46e822214f4e8b8cdf10f82d434e349b120d8ecebb4dbc159e0c440bb5bcc442-434c0cab40491d6049b44ee74d3b7ab57b07bd2676d2a6e365a7f2caf96ae3bb"
SELECTED_STEPS = {"full": 2638, "noprice": 2666}
WIDTH = 346


def charge(work, budget, name, amount=1):
    work[name] = work.get(name, 0) + amount
    budget()


def layout():
    out = {"proj": (692, 64), "center": (3, 64), "pos": (8, 346)}
    for j, width in enumerate((48, 48, 7)):
        out["maps."+str(j)+".weight"] = (346, width)
        out["maps."+str(j)+".bias"] = (346,)
        out["head."+str(j)+".weight"] = (16, 64)
    for j in range(2):
        stem = "cells."+str(j)+"."
        for name in ("at", "edges", "equity", "loss", "reset"):
            out[stem+name] = (12,)
        for name in ("inp", "fb"):
            out[stem+name+".weight"] = (692, 346)
            out[stem+name+".bias"] = (692,)
    return out


def raw_words(tensor, torch):
    if (not isinstance(tensor, torch.Tensor) or tensor.dtype != torch.float32
            or tensor.layout != torch.strided or not tensor.is_contiguous()):
        raise ValueError("contiguous original F32 tensor")
    value = tensor.detach().cpu().numpy()
    if value.dtype != np.dtype("<f4") or not np.isfinite(value).all():
        raise ValueError("finite little-endian tensor words")
    return value.tobytes(order="C")


def validate_state(state, torch, work, budget):
    expected = layout()
    if not isinstance(state, dict) or set(state) != set(expected):
        raise ValueError("complete original30-tensor state dictionary")
    records = {}
    words = 0
    for name in sorted(expected):
        charge(work, budget, "state_tensors_checked")
        value = state[name]
        if tuple(value.shape) != expected[name] or value.device.type != "cpu":
            raise ValueError("original complete CPU state layout")
        raw = raw_words(value, torch)
        words += len(raw)//4
        records[name] = dict(shape=list(expected[name]), bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest())
    if words != 1047612:
        raise ValueError("original1047612 stored F32 words")
    return records


def load_state(raw, expected, arm, torch, work, budget):
    model_source.verify(raw, expected, 8 << 20)
    charge(work, budget, "checkpoint_loads_attempted")
    saved = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    charge(work, budget, "checkpoint_loads_completed")
    if (arm not in SELECTED_STEPS or not isinstance(saved, dict)
            or set(saved) != {"binding", "selected_step", "model"}
            or saved["binding"] != BINDING or type(saved["selected_step"]) is not int
            or saved["selected_step"] != SELECTED_STEPS[arm]):
        raise ValueError("exact original three-key checkpoint wrapper/binding/selected step")
    state = saved["model"]
    charge(work, budget, "original_checkpoint_wrappers_verified")
    records = validate_state(state, torch, work, budget)
    return state, records


def compare_all(model, original, torch, work, budget):
    current = model.state_dict()
    if set(current) != set(original):
        raise ValueError("complete model state names changed")
    for name in sorted(original):
        charge(work, budget, "whole_model_tensor_comparisons")
        if raw_words(current[name], torch) != raw_words(original[name], torch):
            raise ValueError("model words differ: "+name)
    return True


def construct(namespace, state, arm, torch, work, budget):
    if arm not in CHECKPOINTS:
        raise ValueError("fixed original full or noprice arm")
    device = torch.device(namespace["dev"])
    devices = [device.index if device.index is not None else torch.cuda.current_device()] if device.type == "cuda" else []
    cpu_rng = torch.get_rng_state().clone()
    gpu_rng = [torch.cuda.get_rng_state(d).clone() for d in devices]
    charge(work, budget, "model_constructions_attempted")
    with torch.random.fork_rng(devices=devices):
        model = namespace["ScaleNet"](arm)
    if not torch.equal(torch.get_rng_state(), cpu_rng) or any(
            not torch.equal(torch.cuda.get_rng_state(d), old) for d, old in zip(devices, gpu_rng)):
        raise ValueError("model construction changed caller RNG")
    charge(work, budget, "model_constructions_completed")
    before = model.state_dict()
    immutable = ["proj", "pos"] + ["cells."+str(j)+"."+key for j in range(2)
        for key in ("at", "edges", "equity", "loss", "reset")]
    for name in immutable:
        charge(work, budget, "constructor_buffer_word_checks")
        if raw_words(before[name], torch) != raw_words(state[name], torch):
            raise ValueError("regenerated original immutable buffer differs: "+name)
    charge(work, budget, "strict_state_loads_attempted")
    result = model.load_state_dict(state, strict=True, assign=False)
    if result.missing_keys or result.unexpected_keys:
        raise ValueError("original state loading incomplete")
    model = model.to(device)
    charge(work, budget, "strict_state_loads_completed")
    compare_all(model, state, torch, work, budget)
    model.eval()
    return model


@contextlib.contextmanager
def exclusive_bank_directory(path):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError("absolute owned bank directory")
    path.mkdir(mode=0o700, exist_ok=False)
    original = Path.cwd()
    try:
        os.chdir(path)
        yield path
    finally:
        os.chdir(original)


def original_namespace(source_raw, device, torch, work, budget):
    import torch.nn as nn
    import torch.nn.functional as F
    from torch.utils.checkpoint import checkpoint
    namespace = dict(np=np, torch=torch, nn=nn, F=F, math=math, io=io, lzma=lzma,
        hashlib=hashlib, Path=Path, json=json, checkpoint=checkpoint,
        dev=torch.device(device), width=WIDTH, fused=False, report={})
    charge(work, budget, "original_definition_extractions_attempted")
    definition_receipt = model_source.execute_definitions(source_raw, SOURCE, namespace)
    matches = [r for r in definition_receipt["definitions"] if r["name"] == "strict_same_wall_option"]
    if len(matches) != 1 or matches[0]["definition_segment"] != STRICT:
        raise ValueError("original strict financial function")
    charge(work, budget, "original_definition_extractions_completed")
    return namespace, definition_receipt


def regenerate_bank(source_raw, namespace, directory, work, budget):
    literal = model_source.financial_literal(source_raw, SOURCE, FINANCIAL)
    fin = types.ModuleType("fin")
    charge(work, budget, "original_financial_module_execs_attempted")
    exec(compile(literal, "original-financial-literal.py", "exec"), fin.__dict__)
    namespace["fin"] = fin
    charge(work, budget, "original_financial_module_execs_completed")
    with exclusive_bank_directory(directory) as owned:
        charge(work, budget, "original_financial_bank_calls_attempted")
        bank = namespace["strict_same_wall_option"](fin.make(64))
        charge(work, budget, "original_financial_bank_calls_completed")
        quote_path = owned / "strict-option.json"
        raw = quote_path.read_bytes()
        if not 1 <= len(raw) <= 65536:
            raise ValueError("bounded original strict quote")
        quote = json.loads(raw)
        if quote != namespace["report"]["strict_contract"] or quote["equity_wall"] != bank[3]["B"]:
            raise ValueError("original strict quote/returned bank identity")
        with quote_path.open("rb") as stream:
            os.fsync(stream.fileno())
        fd = os.open(owned, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    namespace["bank"] = bank
    return dict(financial_literal=FINANCIAL, strict_function=STRICT,
        original_function_calls=1, original_order=64, quote=model_source.pin(raw),
        original_nonstate_B_from_authenticated_financial_kernel=True,
        complete_bank_will_be_checked_against_checkpoint_words=True,
        private_quote_path=str(quote_path))


def decode_data(source_raw, namespace, work, budget):
    wire, wire_receipt = model_source.data_wire(source_raw, SOURCE)
    charge(work, budget, "original_transport_decodes_attempted")
    blob, arrays = namespace["decode_transport"](wire)
    charge(work, budget, "original_transport_decodes_completed")
    if type(blob) is not bytes or len(blob) > 16 << 20 or hashlib.sha256(blob).hexdigest() != DATA_SHA:
        raise ValueError("original reconstructed complete data archive SHA")
    namespace["a"] = arrays
    (block, normalization), receipt = model_source.preprocessing_nodes(source_raw, SOURCE)
    charge(work, budget, "original_preprocessing_blocks_attempted")
    exec(block, namespace)
    charge(work, budget, "original_preprocessing_blocks_completed")
    charge(work, budget, "original_normalization_loops_attempted")
    exec(normalization, namespace)
    charge(work, budget, "original_normalization_loops_completed")
    torch = namespace["torch"]
    B, M = namespace["B"], namespace["M"]
    expected = [(8000, 8, 48), (40000, 8, 48), (40000, 8, 7)]
    if len(B) != 3 or len(M) != 3:
        raise ValueError("three complete original modalities")
    pins = []
    for tensor, shape in zip(B, expected):
        charge(work, budget, "preprocessed_modalities_checked")
        if tuple(tensor.shape) != shape or tensor.dtype != torch.float32 or not torch.isfinite(tensor).all().item():
            raise ValueError("complete finite original normalized modality")
        raw = tensor.detach().cpu().contiguous().numpy().tobytes()
        pins.append(dict(shape=list(shape), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()))
    if (M[0] is not None or M[1] is not None or M[2].dtype != torch.bool
            or tuple(M[2].shape) != (40000, 8)):
        raise ValueError("complete original text mask")
    return dict(transport=wire_receipt, reconstructed_archive=model_source.pin(blob),
        original_preprocessing=receipt, normalized_modalities=pins,
        original_main_executed=False, source_and_data_authority_checked_here=False)


def prepare(source_path, checkpoint_path, arm, device, bank_directory, work, budget):
    import torch
    if work or arm not in CHECKPOINTS:
        raise ValueError("fresh original asset phase and fixed arm")
    source_raw = model_source.read_original(source_path, SOURCE, model_source.SOURCE_CAP)
    checkpoint_raw = model_source.read_original(checkpoint_path, CHECKPOINTS[arm], 8 << 20)
    charge(work, budget, "source_input_bytes_read", len(source_raw))
    charge(work, budget, "checkpoint_input_bytes_read", len(checkpoint_raw))
    state, state_pins = load_state(checkpoint_raw, CHECKPOINTS[arm], arm, torch, work, budget)
    namespace, definitions = original_namespace(source_raw, device, torch, work, budget)
    bank_receipt = regenerate_bank(source_raw, namespace, bank_directory, work, budget)
    data_receipt = decode_data(source_raw, namespace, work, budget)
    model = construct(namespace, state, arm, torch, work, budget)
    # Original files are read-only; recheck complete bytes after all construction.
    model_source.read_original(source_path, SOURCE, model_source.SOURCE_CAP)
    model_source.read_original(checkpoint_path, CHECKPOINTS[arm], 8 << 20)
    charge(work, budget, "original_input_rechecks", 2)
    return dict(model=model, original_state=state, namespace=namespace,
        receipt=dict(arm=arm, original_source=SOURCE, original_checkpoint=CHECKPOINTS[arm],
            original_checkpoint_wrapper=dict(binding=BINDING, selected_step=SELECTED_STEPS[arm],
                state_key="model", root_keys=["binding", "model", "selected_step"]),
            original_state_tensor_pins=state_pins, definitions=definitions,
            bank=bank_receipt, data=data_receipt, all_original_state_words_equal=True,
            source_inputs_unchanged=True, original_main_executed=False,
            training_or_optimizer_called=False, model_forwards=0,
            external_gpu_profile_authenticated_here=False,
            external_execution_owner_authenticated_here=False, production_adoption=False,
            work=dict(work)))

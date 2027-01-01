"""Complete parameter identities and original F32 tensor words."""
import sys

import torch
from state_codec import tree_digest

from .common import digest
from .contract import need, PARAMETERS, ELEMENTS, SHAPES, EDIT_NAME


def tensor_words(value, kind):
    need(sys.byteorder == "little" and type(value) is torch.Tensor
         and value.dtype == torch.float32 and value.device.type == "cpu"
         and tuple(value.shape) == SHAPES[kind]
         and bool(torch.isfinite(value).all()), "EXACT_OUTPUT_TENSOR")
    raw = value.detach().contiguous().numpy().tobytes(order="C")
    need(len(raw) == 4 * ELEMENTS[kind], "COMPLETE_F32_WORDS")
    return raw


def parameter_record(model, kind, m):
    def observe():
        need(not model.training and all(not sub.training for sub in model.modules()),
             "FROZEN_EVALUATION_MODE")
        state = dict(model.state_dict())
        named = dict(model.named_parameters())
        need(len(state) == 22 and set(state) == set(named)
             and not tuple(model.named_buffers()), "EXACT_PARAMETER_TOPOLOGY")
        rows, addresses, elements = [], [], 0
        for name in sorted(state):
            m.work.check()
            p, value = named[name], state[name]
            need(type(name) is str and len(name) <= 128
                 and isinstance(p, torch.nn.Parameter) and not p.requires_grad
                 and value.dtype == torch.float32 and value.device.type == "cpu"
                 and value.is_contiguous() and value.storage_offset() == 0
                 and value.numel() > 0 and bool(torch.isfinite(value).all()),
                 "FINITE_FROZEN_F32_PARAMETERS")
            count = value.numel()
            need(value.untyped_storage().nbytes() == 4 * count, "EXACT_STORAGE_SPAN")
            raw = value.detach().numpy().tobytes(order="C")
            need(len(raw) == 4 * count, "PARAMETER_WORD_COUNT")
            elements += count
            address = value.untyped_storage().data_ptr()
            need(type(address) is int and 0 < address < 1 << 64, "PARAMETER_STORAGE_ADDRESS")
            addresses.append(address)
            rows.append(dict(name=name, shape=tuple(value.shape), elements=count,
                             sha256=digest(raw)))
        need(elements == PARAMETERS[kind] and len(set(addresses)) == 22,
             "PARAMETER_COUNT_OR_ALIAS")
        return dict(kind=kind, elements=elements, tensors=rows,
                    tree_digest=tree_digest(state), addresses=tuple(addresses))
    return m.step("parameters", 4 * PARAMETERS[kind] + 16384, observe)


def all_parameters(models, m):
    rows = {name: parameter_record(model, name.rstrip("01"), m)
            for name, model in models.items()}
    addresses = [p for row in rows.values() for p in row["addresses"]]
    need(len(addresses) == 88 and len(set(addresses)) == 88,
         "FOUR_INDEPENDENT_PARAMETER_STORAGES")
    return rows


def public_parameters(rows):
    return {name: {k: v for k, v in row.items() if k != "addresses"}
            for name, row in rows.items()}


def check_parameter_identity(models, expected, m):
    actual = all_parameters(models, m)
    need(actual == expected, "MODEL_PARAMETERS_CHANGED")
    return actual


def bias_words(model, kind):
    named = dict(model.named_parameters())
    value = named[EDIT_NAME]
    need(tuple(value.shape) == (ELEMENTS[kind],), "FINAL_DECODER_BIAS_SHAPE")
    raw = value.detach().contiguous().numpy().tobytes(order="C")
    need(len(raw) == 4 * ELEMENTS[kind], "EDIT_BIAS_WORD_COUNT")
    return raw

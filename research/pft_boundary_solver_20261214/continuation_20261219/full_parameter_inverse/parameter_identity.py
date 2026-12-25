"""Full CPU parameter/buffer snapshots and reversible F64-add/F32-store arms."""

from contextlib import contextmanager
import hashlib

import numpy as np

from inverse_math import (array_sha, block_direction, installation_block,
                          require, summarize_installation)


def numpy_words(tensor):
    require(tensor.device.type == "cpu", "CPU tensor required")
    return tensor.detach().cpu().contiguous().numpy().copy()


class FullParameterIdentity:
    """Restore every named parameter and buffer, including nonpersistent buffers."""

    def __init__(self, model):
        self.model = model
        self.parameters = dict(model.named_parameters())
        self.buffers = dict(model.named_buffers())
        require(bool(self.parameters), "model has no parameters")
        require(all(parameter.grad is None for parameter in self.parameters.values()), "parent gradient slots must initially be empty")
        self.flags = {name: parameter.requires_grad for name, parameter in self.parameters.items()}
        self.modes = [(module, module.training) for module in model.modules()]
        require(not any(mode for _, mode in self.modes), "registered parent must already be in evaluation mode")
        self.saved = {kind: {name: numpy_words(value) for name, value in tensors.items()}
                      for kind, tensors in (("parameter", self.parameters), ("buffer", self.buffers))}
        require(all(value.dtype == np.dtype("float32") for value in self.saved["parameter"].values()), "all parent parameters must be F32")
        storage = [value.untyped_storage().data_ptr() for value in self.parameters.values() if value.numel()]
        require(len(storage) == len(set(storage)), "distinct parameter objects share storage; unsupported parameter coordinates")
        self.aliases = {}
        for kind, iterator, canonical in (("parameter", model.named_parameters(remove_duplicate=False), self.parameters),
                                          ("buffer", model.named_buffers(remove_duplicate=False), self.buffers)):
            names_by_id = {id(value): name for name, value in canonical.items()}
            self.aliases[kind] = {name: names_by_id[id(value)] for name, value in iterator}
        self.restorations, self.installations = [], []
        self.parent_sha = self.state_sha()
        self.parent_parameter_bytes = sum(value.nbytes for value in self.saved["parameter"].values())
        self.parent_buffer_bytes = sum(value.nbytes for value in self.saved["buffer"].values())

    def state_sha(self):
        digest = hashlib.sha256()
        for kind, tensors in (("parameter", dict(self.model.named_parameters())),
                              ("buffer", dict(self.model.named_buffers()))):
            for name, tensor in sorted(tensors.items()):
                digest.update((kind + ":" + name + "\0" + array_sha(numpy_words(tensor)) + "\n").encode())
        return digest.hexdigest()

    def check_parent(self):
        for kind, actual, original in (("parameter", dict(self.model.named_parameters()), self.parameters),
                                      ("buffer", dict(self.model.named_buffers()), self.buffers)):
            require(list(actual) == list(original), "registered tensor names/order changed: " + kind)
            for name, tensor in actual.items():
                require(tensor is original[name], "registered tensor object replaced: " + name)
                observed, saved = numpy_words(tensor), self.saved[kind][name]
                require(observed.shape == saved.shape and observed.dtype == saved.dtype and observed.tobytes() == saved.tobytes(),
                        "parent tensor words not restored: " + name)
        require(all(value.requires_grad == self.flags[name] and value.grad is None for name, value in self.parameters.items()),
                "parent gradient flags/slots not restored")
        require(all(module.training == mode for module, mode in self.modes), "parent evaluation modes not restored")
        require(self.state_sha() == self.parent_sha, "full parent parameter/buffer hash changed")
        return True

    def enable_all_parameter_gradients(self):
        for parameter in self.parameters.values():
            parameter.requires_grad_(True)

    def restore(self, reason):
        import torch
        errors = []
        with torch.no_grad():
            for kind, tensors in (("parameter", self.parameters), ("buffer", self.buffers)):
                for name, tensor in tensors.items():
                    try:
                        saved = self.saved[kind][name]
                        current = numpy_words(tensor)
                        require(current.shape == saved.shape and current.dtype == saved.dtype, "tensor schema changed before restoration")
                        tensor.copy_(torch.from_numpy(saved))
                    except Exception as error:
                        errors.append(kind + ":" + name + ":" + repr(error))
            for name, parameter in self.parameters.items():
                try:
                    parameter.grad = None
                    parameter.requires_grad_(self.flags[name])
                except Exception as error:
                    errors.append("gradient_metadata:" + name + ":" + repr(error))
            for module, mode in self.modes:
                module.training = mode
        record = {"reason": reason, "verified": False, "errors": errors}
        self.restorations.append(record)
        require(not errors, "one or more full-state restoration operations failed: " + repr(errors))
        self.check_parent()
        record.update(verified=True, full_parameter_buffer_sha256=self.parent_sha)
        return record

    @contextmanager
    def install(self, blocks, coefficients, arm_name):
        import torch
        self.check_parent()
        require(list(blocks) == list(self.parameters), "Jacobian must cover every canonical named parameter in order")
        record = {"arm": arm_name, "restoration_verified": False, "status": "installing"}
        self.installations.append(record)
        per_parameter = []
        try:
            with torch.no_grad():
                for name, parameter in self.parameters.items():
                    delta = block_direction(blocks[name], coefficients)
                    expected, item = installation_block(self.saved["parameter"][name], delta, blocks[name])
                    parameter.copy_(torch.from_numpy(expected))
                    actual = numpy_words(parameter)
                    require(actual.shape == expected.shape and actual.dtype == expected.dtype and actual.tobytes() == expected.tobytes(),
                            "installed parameter word readback mismatch: " + name)
                    item.update(name=name, exact_word_readback_verified=True)
                    per_parameter.append(item)
            record.update(status="installed", summary=summarize_installation(per_parameter),
                          installed_parameter_buffer_sha256=self.state_sha(),
                          arithmetic="RN64(parent_F32 + delta_F64), then RN32 storage for every parameter")
            yield record
        finally:
            self.restore("after_arm:" + arm_name)
            record["restoration_verified"] = True

    def metadata(self):
        return {"canonical_parameter_tensors": len(self.parameters),
                "canonical_parameter_elements": sum(value.size for value in self.saved["parameter"].values()),
                "buffer_tensors": len(self.buffers), "parent_parameter_bytes": self.parent_parameter_bytes,
                "parent_buffer_bytes": self.parent_buffer_bytes, "full_parameter_buffer_sha256": self.parent_sha,
                "aliases": self.aliases, "restorations": self.restorations, "installations": self.installations}

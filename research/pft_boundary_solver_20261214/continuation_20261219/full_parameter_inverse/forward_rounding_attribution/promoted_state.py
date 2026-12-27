"""Independent promoted clone; every installation and restoration checks all words."""

from contextlib import contextmanager
import time
import numpy as np

from inverse_math import array_sha, require
from parameter_identity import numpy_words
from attribution_math import branch_arrays, state_sha_from_entries, word_comparison


class PromotedIdentity:
    def __init__(self, model, original):
        import torch
        require(model is not original.model and original.check_parent(), "independent unchanged parent required")
        self.model, self.original = model, original
        self.parameters, self.buffers = dict(model.named_parameters()), dict(model.named_buffers())
        require(list(self.parameters) == list(original.parameters)
                and list(self.buffers) == list(original.buffers), "clone coordinates changed")
        self.saved = {"parameter": {}, "buffer": {}}
        for kind, source in original.saved.items():
            for name, value in source.items():
                self.saved[kind][name] = value.astype(np.float64) if np.issubdtype(value.dtype, np.floating) else value.copy()
        require(all(v.dtype == np.dtype("float64") for v in self.saved["parameter"].values()),
                "all cloned parameters must be promoted F64")
        self.flags = {name: p.requires_grad for name, p in self.parameters.items()}
        self.modes = [(m, m.training) for m in model.modules()]
        require(not any(mode for _, mode in self.modes)
                and all(p.grad is None for p in self.parameters.values()), "eval clone with empty gradient slots required")
        parent_storage = {p.untyped_storage().data_ptr() for p in
            [*original.parameters.values(), *original.buffers.values()] if p.numel()}
        for module in original.model.modules():
            parent_storage.update(value.untyped_storage().data_ptr() for value in vars(module).values()
                                  if torch.is_tensor(value) and value.numel())
        clone_storage = {p.untyped_storage().data_ptr() for p in
            [*self.parameters.values(), *self.buffers.values()] if p.numel()}
        require(not (parent_storage & clone_storage), "clone shares registered storage with original")
        self.aliases = {}
        for kind, iterator, canonical in (
            ("parameter", model.named_parameters(remove_duplicate=False), self.parameters),
            ("buffer", model.named_buffers(remove_duplicate=False), self.buffers)):
            names = {id(value): name for name, value in canonical.items()}
            self.aliases[kind] = {name: names[id(value)] for name, value in iterator}
        require(self.aliases == original.aliases, "clone parameter/buffer aliases differ")
        self.plain = []
        for module_name, module in model.named_modules():
            for attribute, value in vars(module).items():
                if torch.is_tensor(value):
                    self.plain.append((module_name, module, attribute, value, numpy_words(value)))
                    require(not value.numel() or value.untyped_storage().data_ptr() not in parent_storage,
                            "clone plain tensor shares parent registered storage")
        self.restorations, self.installations = [], []
        self.parent_sha = self.state_sha()
        self.initial_audit = self.audit_parent()
        self.check_parent()

    def schema_check(self, metadata=True):
        for kind, expected, actual in (
            ("parameter", self.parameters, dict(self.model.named_parameters())),
            ("buffer", self.buffers, dict(self.model.named_buffers()))):
            require(list(actual) == list(expected)
                    and all(actual[n] is v for n, v in expected.items()), "clone tensor identity changed: " + kind)
        require(not metadata or all(p.requires_grad == self.flags[n] and p.grad is None for n,p in self.parameters.items()),
                "clone gradient flags or slots changed")
        require(not metadata or all(m.training == mode for m, mode in self.modes), "clone module mode changed")

    def plain_audit(self):
        records = []
        for module_name, module, attribute, value, expected in self.plain:
            require(getattr(module, attribute) is value, "unregistered tensor object changed")
            item = word_comparison(numpy_words(value), expected)
            require(item["exact_word_readback_verified"], "unregistered tensor words changed")
            records.append({"module": module_name, "attribute": attribute, **item})
        return records

    def state_sha(self):
        self.schema_check()
        entries = {kind: {name: array_sha(numpy_words(value)) for name,value in tensors.items()}
            for kind,tensors in (("parameter", self.parameters), ("buffer", self.buffers))}
        return state_sha_from_entries(entries)

    def audit_parent(self):
        self.schema_check()
        records = {}
        for kind,tensors in (("parameter", self.parameters), ("buffer", self.buffers)):
            records[kind] = []
            for name,value in tensors.items():
                item = word_comparison(numpy_words(value), self.saved[kind][name])
                require(item["exact_word_readback_verified"], "clone promoted parent words differ: " + name)
                records[kind].append({"name": name, **item})
        records["plain_tensor_attributes"] = self.plain_audit()
        records["raw_parameter_arrays_saved"] = False
        return records

    def check_parent(self):
        self.audit_parent()
        require(self.state_sha() == self.parent_sha and self.original.check_parent(), "clone or original parent state changed")
        return True

    def restore(self, reason):
        import torch
        started, cpu = time.perf_counter(), time.process_time()
        record = {"reason": reason, "verified": False}
        self.restorations.append(record)
        try:
            self.schema_check(metadata=False)
            with torch.no_grad():
                for kind,tensors in (("parameter", self.parameters), ("buffer", self.buffers)):
                    for name,value in tensors.items():
                        value.copy_(torch.from_numpy(self.saved[kind][name]))
                for _,module,attribute,value,expected in self.plain:
                    require(getattr(module, attribute) is value, "plain tensor replaced before restoration")
                    value.copy_(torch.from_numpy(expected))
                for name,parameter in self.parameters.items():
                    parameter.grad = None
                    parameter.requires_grad_(self.flags[name])
                for module,mode in self.modes:
                    module.training = mode
            self.check_parent()
            record.update(verified=True, clone_parent_sha256=self.parent_sha,
                          original_parent_sha256=self.original.parent_sha,
                          full_word_audit=self.audit_parent())
        except Exception as error:
            record.update(error_type=type(error).__name__, error=str(error))
            raise
        finally:
            record.update(wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)
        return record


    @contextmanager
    def install(self, blocks, coefficients, branch, label, expected_historical_sha, historical_details):
        import torch
        require(branch in ("rounded_F32_lifted", "ideal_F64"), "unregistered promoted branch")
        require(coefficients.dtype == np.dtype("float64") and coefficients.shape == (2,)
                and np.isfinite(coefficients).all(), "stored finite F64 dual required")
        require(list(blocks) == list(self.parameters) and self.check_parent(), "complete J and clean clone required")
        old_rows = historical_details["summary"]["per_parameter"]
        old = {row["name"]: row for row in old_rows}
        require(list(old) == list(self.parameters) and len(old) == len(old_rows)
                and historical_details["restoration_verified"] is True
                and historical_details["installed_parameter_buffer_sha256"] == expected_historical_sha,
                "historical installation audit differs")
        started, cpu = time.perf_counter(), time.process_time()
        record = {"label": label, "branch": branch, "status": "installing",
                  "restoration_verified": False, "per_parameter": [], "per_buffer": [],
                  "raw_parameter_arrays_saved": False}
        self.installations.append(record)
        historical = {"parameter": {}, "buffer": {
            name: array_sha(value) for name,value in self.original.saved["buffer"].items()}}
        try:
            with torch.no_grad():
                for name, parameter in self.parameters.items():
                    ideal, rounded, lifted, derived = branch_arrays(
                        self.original.saved["parameter"][name], blocks[name], coefficients)
                    require(derived["ideal_delta_sha256"] == old[name]["ideal_delta_sha256"]
                            and derived["historical_F32_words_sha256"] == old[name]["installed_words_sha256"],
                            "reconstructed original delta or RN32 words differ: " + name)
                    historical["parameter"][name] = derived["historical_F32_words_sha256"]
                    expected = lifted if branch == "rounded_F32_lifted" else ideal
                    parameter.copy_(torch.from_numpy(expected))
                    checked = word_comparison(numpy_words(parameter), expected)
                    require(checked["exact_word_readback_verified"], "promoted installed words differ: " + name)
                    record["per_parameter"].append({"name": name, **derived, **checked})
                    del ideal, rounded, lifted, expected
                for name, buffer in self.buffers.items():
                    checked = word_comparison(numpy_words(buffer), self.saved["buffer"][name])
                    require(checked["exact_word_readback_verified"], "common promoted buffer changed")
                    record["per_buffer"].append({"name": name, **checked})

            reconstructed = state_sha_from_entries(historical)
            require(reconstructed == expected_historical_sha, "complete historical RN32 state not reconstructed")
            record.update(status="installed", reconstructed_historical_F32_state_sha256=reconstructed,
                installed_promoted_state_sha256=self.state_sha(),
                plain_tensor_attributes=self.plain_audit(),
                nominal_linear_change=np.sum([x["nominal_linear_change"]
                    for x in record["per_parameter"]], axis=0, dtype=np.float64).tolist(),
                parameter_elements=sum(x["elements"] for x in record["per_parameter"]),
                total_unequal_storage_words=sum(x["unequal_storage_words"]
                    for x in record["per_parameter"] + record["per_buffer"]),
                arithmetic="A=F64(RN32(RN64(parent_F32+old_J_times_stored_dual))); "
                           "B=RN64(parent_F32+old_J_times_stored_dual)",
                original_parent_verified_unchanged=self.original.check_parent())
            yield record
            require(self.state_sha() == record["installed_promoted_state_sha256"]
                    and self.original.check_parent(), "forward changed registered tensor words")
            self.plain_audit()
            record["post_forward_state_unchanged"] = True
        except Exception as error:
            record.update(status="failed", error_type=type(error).__name__, error=str(error))
            raise
        finally:
            try:
                restored = self.restore("after_promoted_branch:" + label)
                record.update(restoration_verified=True, restoration=restored)
            finally:
                record.update(wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu)

    def metadata(self):
        return {"canonical_parameter_tensors": len(self.parameters),
                "canonical_parameter_elements": sum(x.size for x in self.saved["parameter"].values()),
                "buffer_tensors": len(self.buffers),
                "clone_parent_sha256": self.parent_sha, "original_parent_sha256": self.original.parent_sha,
                "aliases": self.aliases, "independent_registered_storage": True,
                "full_promoted_parent_word_audit": self.initial_audit,
                "raw_parameter_arrays_saved": False,
                "all_F64_forward_claim": False}


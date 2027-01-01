"""Private full-word checkpoint ownership; no Tensor leaves this component."""
import hashlib
import math
from owned_epoch_support import need, issue

PARAMETER_BYTES = 3583104
KINDS = ("image", "speech")


class _ParameterVault:
    def __init__(self, torch, models, heads, binding, meter, retained):
        self.torch, self.models, self.heads = torch, models, heads
        self.binding, self.meter, self.retained = binding, meter, retained
        self.items = []
        for kind in KINDS:
            self.items.extend((kind+"."+n, p) for n, p in models[kind].named_parameters())
            self.items.extend((kind+".context_head."+n, p)
                              for n, p in heads[kind].named_parameters())
        need(len(self.items) == 48 and len(dict(self.items)) == 48 and
             sum(v.numel()*v.element_size() for _, v in self.items) == PARAMETER_BYTES,
             "exact complete48 allocation")
        self.raw, self.identities = {}, {}
        self.read_index, self.baseline, self.final_attempted = 0, None, False
        retained["parameter_reads"] = []
        retained["initial_parameter_words"] = self.raw
        retained["final_parameter_check"] = None

    def _metadata(self):
        modules, current = [], []
        for kind in KINDS:
            current.extend((kind+"."+n, p) for n, p in self.models[kind].named_parameters())
            current.extend((kind+".context_head."+n, p)
                           for n, p in self.heads[kind].named_parameters())
            need(not list(self.models[kind].named_buffers()) and
                 not list(self.heads[kind].named_buffers()), "no unbound buffers")
            for root in (self.models[kind], self.heads[kind]):
                for module in root.modules():
                    need(not module.training and
                         getattr(module, "_compiled_call_impl", None) is None,
                         "eval original eager modules")
                    for key in ("_forward_hooks", "_forward_pre_hooks", "_backward_hooks",
                                "_backward_pre_hooks", "_state_dict_hooks",
                                "_load_state_dict_pre_hooks"):
                        need(not getattr(module, key, None), "no executable module hook")
                    modules.append((str(id(module)), str(id(type(module).forward))))
        need(tuple((n, id(p)) for n, p in current) ==
             tuple((n, id(p)) for n, p in self.items), "complete original parameter registry objects")
        for kind in KINDS:
            modules.append((str(id(type(self.models[kind]).decode)),
                            str(id(type(self.models[kind].stem)._forward_blocks))))
        global_hooks = self.torch.nn.modules.module
        for key in ("_global_forward_hooks", "_global_forward_pre_hooks",
                    "_global_backward_hooks", "_global_backward_pre_hooks"):
            need(not getattr(global_hooks, key, None), "no global executable hooks")
        words = []
        for name, value in self.items:
            need(value.grad is None and value.is_contiguous() and
                 value.device.type == "cpu" and value.dtype == self.torch.float64,
                 "unchanged CPU binary64 parameter allocation")
            words.append((name, str(id(value)), value._version, value.requires_grad,
                          tuple(value.shape), tuple(value.stride()), str(value.dtype),
                          str(value.device)))
        return tuple(words), tuple(modules)

    def _capture(self, name, value, phase):
        row = dict(name=name, phase=phase, status="STARTED", raw=None, identity=None)
        self.retained["parameter_reads"].append(row)
        need(type(value) in (self.torch.Tensor, self.torch.nn.Parameter) and
             value.device.type == "cpu" and value.dtype == self.torch.float64 and
             value.is_contiguous(), "exact parameter storage")
        size = value.numel()*8
        raw = self.meter.perform(phase, "parameter-copy:"+name,
            {"parameter_word_copy_bytes": size},
            lambda: value.detach().reshape(-1).view(self.torch.uint8).numpy().tobytes())
        row["raw"] = raw
        need(len(raw) == size, "actual full words copied")
        sha = self.meter.perform(phase, "parameter-hash:"+name,
            {"parameter_word_hash_bytes": size}, lambda: hashlib.sha256(raw).hexdigest())
        identity = dict(shape=list(value.shape), dtype=str(value.dtype),
                        device=str(value.device), sha256=sha)
        row.update(identity=identity, status="COMPLETE_RAW")
        return row

    def restore_identity(self, value):
        index = self.read_index
        self.read_index += 1
        need(index < 96, "two original full48 restore read passes")
        name = self.items[index % 48][0]
        phase = "RESTORE_SOURCE" if index < 48 else "RESTORE_TARGET"
        row = self._capture(name, value, phase)
        need(row["identity"] == self.binding["tensor_identities"][name],
             "actual words equal original four-field registry")
        if index < 48:
            self.raw[name] = row["raw"]
            self.identities[name] = row["identity"]
        else:
            equal = self.meter.perform(phase, "restored-full-byte-compare:"+name,
                {"parameter_comparison_bytes": 2*len(row["raw"])},
                lambda: row["raw"] == self.raw[name])
            need(equal, "restored raw values equal loaded original full words")
            row["raw_reference"] = name
            row["deduplicated_after_full_bytes_comparison"] = True
            row["raw"] = None
        return dict(row["identity"])

    def restore_complete(self):
        need(self.read_index == 96 and len(self.raw) == 48 and
             sum(map(len, self.raw.values())) == PARAMETER_BYTES,
             "complete actual source and restored48 word retention")
        self.baseline = self._metadata()
        self.retained["initial_parameter_metadata"] = self.baseline

    def observe_restore_copies(self, journal):
        started = journal.get("copies_started", 0)
        completed = journal.get("tensors_copied", 0)
        need(type(started) is int and type(completed) is int and
             0 <= completed <= started <= 48, "original restore copy prefix")
        sizes = [p.numel()*8 for _, p in self.items]
        self.meter.observed("RESTORING", "original-target-copy-prefix",
            {"restore_copy_bytes": sum(sizes[:started])},
            {"restore_copy_bytes": sum(sizes[:completed])})

    def guard(self, stream, phase):
        need(self.baseline is not None, "sealed full-word baseline")
        config = stream._current_configuration()
        module_count = len(self.baseline[1])
        def check():
            need(self._metadata() == self.baseline, "private metadata/code/flags changed")
            need(stream._current_versions() == stream._versions and
                 config == stream._configuration, "original stream contract")
        self.meter.perform(phase, "owned-metadata-guard",
            {"metadata_guard_calls": 1, "metadata_tensor_items": 48,
             "metadata_module_items": module_count,
             "metadata_configuration_bytes": len(config)}, check)

    def finish(self):
        need(not self.final_attempted, "one closing full48 check")
        self.final_attempted = True
        result = dict(status="STARTED", returned=0, differences=[], errors=[],
                      final_fee_phase="CLOSING", moved_to_setup=False)
        self.retained["final_parameter_check"] = result
        result["complete_initial_baseline"] = self.baseline is not None
        for name, value in self.items:
            try:
                row = self._capture(name, value, "CLOSING")
                result["returned"] += 1
                equal = self.meter.perform("CLOSING", "final-full-byte-compare:"+name,
                    {"parameter_comparison_bytes": 2*len(row["raw"])},
                    lambda: name in self.raw and row["raw"] == self.raw[name])
                if equal and row["identity"] == self.identities.get(name):
                    row["raw_reference"] = name
                    row["deduplicated_after_full_bytes_comparison"] = True
                    row["raw"] = None
                else:
                    result["differences"].append(name)
            except BaseException as error:
                result["errors"].append(dict(name=name, error=issue(error)))
        try:
            result["metadata_equal"] = self._metadata() == self.baseline
        except BaseException as error:
            result["metadata_equal"] = False
            result["errors"].append(dict(stage="metadata", error=issue(error)))
        ok = (result["complete_initial_baseline"] and result["returned"] == 48 and not result["differences"] and
              not result["errors"] and result["metadata_equal"])
        result["status"] = "PASS" if ok else "FAILED"
        return ok

    def discard(self):
        self.items.clear()
        self.models.clear()
        self.heads.clear()

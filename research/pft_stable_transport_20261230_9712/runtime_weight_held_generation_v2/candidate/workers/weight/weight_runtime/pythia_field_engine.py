"""Exclusive original-head transaction used by the fixed Pythia provider."""
import hashlib

from .errors import need
from .pythia_field_contract import blob_identity, bump

D, V, ROWS = 128, 50304, (0, 2502, 4797)


def raw_f32(tensor):
    import torch
    need(tensor.device.type == "cpu" and tensor.dtype == torch.float32 and
         tensor.layout == torch.strided, "FIELD_F32", "Expected dense CPU F32")
    return tensor.detach().contiguous().numpy().tobytes(order="C")


def raw_record(tensor):
    return {"shape": list(tensor.shape), "dtype": "float32", **blob_identity(raw_f32(tensor))}


class HeadTransaction:
    """No public load/adoption API; a reviewed loader must supply the fixed pins."""
    def __init__(self, module, body, head, router, candidate, parent_state, candidate_head):
        import torch
        self.module, self.body, self.head, self.router = module, body, head, router
        self.parent_state, self.candidate_head = parent_state, candidate_head
        self.work, self.handles, self.active, self.record = {}, [], False, None
        need(type(head) is torch.nn.Linear and "forward" not in head.__dict__ and
             head.bias is None and tuple(head.weight.shape) == (V, D) and
             tuple(candidate.shape) == (3, D), "FIELD_FULL_HEAD", "Original full head required")
        self.index = torch.tensor(ROWS, dtype=torch.long, device="cpu")
        self.candidate = candidate.detach().clone()
        self.parent_rows = head.weight.detach().index_select(0, self.index).clone()
        self.backup = {k: v.detach().clone() for k, v in module.state_dict().items()}
        need(len(self.backup) == 76, "FIELD_STATE_ROSTER", "Expected all 76 state fields")
        need(self.observe("load_parent") == parent_state,
             "FIELD_PARENT_STATE", "Loaded parent differs from all 76 bound fields")
        self.hidden = self.last_logits = None

    def observe(self, label):
        import torch
        bump(self.work, "state_observation_attempted")
        observed = {}
        state = self.module.state_dict()
        need(set(state) == set(self.parent_state), "FIELD_STATE_ROSTER", "State roster changed")
        for name, value in state.items():
            need(bool(torch.isfinite(value).all()), "FIELD_NONFINITE_STATE", "State is nonfinite")
            observed[name] = raw_record(value)
            bump(self.work, "state_fields_hashed")
            bump(self.work, "state_raw_bytes_hashed", observed[name]["bytes"])
        bump(self.work, "state_observation_validated")
        if self.record is not None:
            self.record.setdefault("state_observations", []).append(
                {"label": label, "fields": len(observed), "state": observed})
        return observed

    def check_clean(self):
        import torch
        need(not self.module.training and all(not x.training for x in self.module.modules()) and
             all(not x.requires_grad and x.grad is None for x in self.module.parameters()),
             "FIELD_EVAL_STATE", "Model must be frozen and evaluated")
        need(not any(x._forward_pre_hooks or x._forward_hooks for x in self.module.modules()),
             "FIELD_FOREIGN_HOOK", "No foreign model hooks are allowed")
        hook_module = torch.nn.modules.module
        need(not hook_module._global_forward_pre_hooks and not hook_module._global_forward_hooks,
             "FIELD_GLOBAL_HOOK", "No global forward hooks are allowed")

    def begin(self, record, length):
        import torch
        need(not self.active and not self.handles, "FIELD_TRANSACTION", "Nested transaction")
        self.active, self.record, self.length = True, record, length
        self.hidden = self.last_logits = None
        record.update(body_invocations=0, head_invocations=0, head_returns=0,
                      selected_route=None, restore_attempted=False,
                      restore_completed=False, all_76_restored=False)
        self.check_clean()
        need(self.observe("before") == self.parent_state,
             "FIELD_PARENT_STATE", "Request did not begin at the parent state")

        def body_pre(module, args):
            record["body_invocations"] += 1
            need(module is self.body and record["body_invocations"] == 1,
                 "FIELD_BODY_COUNT", "Exactly one body invocation is allowed")

        def head_pre(module, args):
            record["head_invocations"] += 1
            need(module is self.head and record["body_invocations"] == 1 and
                 record["head_invocations"] == 1 and len(args) == 1,
                 "FIELD_HEAD_COUNT", "Head invocation is outside the single body path")
            value = args[0]
            need(tuple(value.shape) == (1, length, D) and value.dtype == torch.float32 and
                 value.device.type == "cpu", "FIELD_HIDDEN_SHAPE", "Unexpected head input")
            self.hidden = value[0, -1].detach().contiguous().clone()
            raw = raw_f32(self.hidden)
            before = len(self.router.records)
            bump(self.work, "gate_attempted")
            query = self.router.query(raw)
            bump(self.work, "gate_returned")
            need(type(query) is dict and len(self.router.records) == before + 1 and
                 query is self.router.records[-1] and query["returned"] is True and
                 type(query["route"]) is int and query["route"] in (0, 1),
                 "FIELD_GATE_RESULT", "Frozen router did not return one boolean route")
            route = query["route"]
            record["gate"] = dict(query)
            record["hidden"] = raw_record(self.hidden)
            record["head_input_shape"] = list(value.shape)
            record["head_input_stride"] = list(value.stride())
            record["selected_route"] = route
            selected = self.candidate if route else self.parent_rows
            bump(self.work, "row_copy_attempted")
            with torch.inference_mode():
                self.head.weight.index_copy_(0, self.index, selected)
            bump(self.work, "row_copy_returned")
            bump(self.work, "logical_row_copy_bytes", 1536)
            need(raw_f32(self.head.weight.index_select(0, self.index)) == raw_f32(selected),
                 "FIELD_ROW_COPY", "Stored selected rows differ")
            expected = dict(self.parent_state)
            if route:
                expected["lm_head.weight"] = self.candidate_head
            need(self.observe("selected_before_original_head") == expected,
                 "FIELD_SELECTED_STATE", "Change is not exactly the bound full-head state")

        def head_post(module, args, value):
            record["head_returns"] += 1
            need(module is self.head and record["head_returns"] == 1 and
                 tuple(value.shape) == (1, length, V) and value.dtype == torch.float32 and
                 value.device.type == "cpu" and bool(torch.isfinite(value).all()),
                 "FIELD_FULL_LOGITS", "Original full-head output has invalid shape or values")
            self.last_logits = value[0, -1].detach().contiguous().clone()
            record["full_head_output_shape"] = list(value.shape)
            record["finite_head_output_elements"] = value.numel()
            record["last_logits"] = raw_record(self.last_logits)

        # Store each returned handle immediately. Any later registration failure
        # is cleaned by finish(); no hooks are installed on another model.
        self.handles.append(self.body.register_forward_pre_hook(body_pre))
        self.handles.append(self.head.register_forward_pre_hook(head_pre))
        self.handles.append(self.head.register_forward_hook(head_post))

    def finish(self):
        """Attempt every owned cleanup; caller preserves the primary exception."""
        import torch
        if not self.active:
            return []
        errors = []
        for handle in reversed(self.handles):
            try:
                handle.remove()
            except BaseException as error:
                errors.append({"stage": "remove_hook", "type": type(error).__name__})
        self.handles.clear()
        self.record["restore_attempted"] = True
        try:
            state = self.module.state_dict()
            need(set(state) == set(self.backup), "FIELD_RESTORE_ROSTER", "State roster changed")
            with torch.inference_mode():
                for name, old in self.backup.items():
                    bump(self.work, "restore_field_attempted")
                    state[name].copy_(old)
                    bump(self.work, "restore_field_returned")
                    bump(self.work, "restore_logical_bytes", old.numel() * old.element_size())
            self.record["restore_completed"] = True
            restored = self.observe("restored")
            self.record["all_76_restored"] = restored == self.parent_state
            need(self.record["all_76_restored"], "FIELD_RESTORE_BYTES", "Restoration differs")
            self.check_clean()
        except BaseException as error:
            errors.append({"stage": "restore_or_check", "type": type(error).__name__})
        self.record["cleanup_errors"] = errors
        self.record["work_cumulative"] = dict(self.work)
        self.active = False
        self.record = None
        return errors

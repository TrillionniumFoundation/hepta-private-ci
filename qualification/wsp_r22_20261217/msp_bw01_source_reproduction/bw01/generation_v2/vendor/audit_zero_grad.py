"""Deterministic source and runtime checks for the controlled repair runner.

These hooks cover supported Python/PyTorch submissions. They do not create
filesystem or network isolation. The runner must separately enforce a mount
allowlist and a network namespace, and fail closed if either is unavailable.
Each generation and evaluation worker starts from the original checkpoint and
reruns source. Submitted weights and serialized executable objects are excluded
by the runner's source-only submission interface.
"""

import ast
import contextlib
import time
from pathlib import Path

import torch
from torch import nn

AUDIT_VERSION = "zero-gradient-geometry-20261206-2"


class AuditViolation(RuntimeError):
    pass


def _name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def audit_sources(paths):
    """Reject prohibited operations in every candidate source file.

    Trusted model/library source is mounted read-only by the runner and is not
    candidate source. Model-native geometry autodiff is mediated at runtime.
    Alias imports are resolved for direct calls. Dynamic code execution and
    subprocesses are outside the supported submission interface.
    """
    errors = []
    files = []
    prohibited_roots = {
        "requests", "httpx", "urllib", "socket", "http", "ftplib", "subprocess",
        "ctypes", "importlib", "pickle", "joblib", "ase.calculators.vasp",
        "ase.calculators.espresso", "pyscf", "psi4",
    }
    prohibited_calls = {
        "torch.load", "torch.jit.load", "torch.jit.save", "torch.save",
        "torch.hub.load", "numpy.load", "numpy.save", "numpy.savez",
        "numpy.savez_compressed", "builtins.eval", "builtins.exec",
        "eval", "exec", "compile", "__import__", "os.system", "os.popen",
    }
    for value in paths:
        path = Path(value)
        if path.suffix != ".py" or not path.is_file():
            raise AuditViolation(f"only Python source submissions are accepted {path}")
        files.append(str(path))
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        aliases = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for item in node.names:
                    aliases[item.asname or item.name.split(".")[0]] = item.name if item.asname else item.name.split(".")[0]
                    if any(item.name == root or item.name.startswith(root + ".") for root in prohibited_roots):
                        errors.append(f"{path}:{node.lineno} prohibited import {item.name}")
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for item in node.names:
                    aliases[item.asname or item.name] = module + "." + item.name
                if any(module == root or module.startswith(root + ".") for root in prohibited_roots):
                    errors.append(f"{path}:{node.lineno} prohibited import {module}")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = _name(node.func)
                head, dot, tail = name.partition(".")
                name = aliases.get(head, head) + (dot + tail if dot else "")
                if (name in prohibited_calls or name.startswith("torch.optim.")
                        or name == "torch.optim" or name.endswith(".backward")
                        or name in {"torch.autograd.backward", "torch.autograd.grad"}
                        or name.endswith(".enable_grad")
                        or name.startswith("torch.func.")
                        or name.startswith("torch.autograd.functional.")
                        or name.endswith(".from_pretrained")):
                    errors.append(f"{path}:{node.lineno} prohibited call {name}")
            if isinstance(node, ast.Attribute) and _name(node).startswith("torch.optim"):
                errors.append(f"{path}:{node.lineno} optimizer access is prohibited")
    if errors:
        raise AuditViolation("\n".join(dict.fromkeys(errors)))
    return {"source_files": files, "static_pass": True}


class ZeroGradientAudit(contextlib.AbstractContextManager):
    """Freeze all registered parameters and reject all parameter autodiff.

    The trusted physical-model adapter can register native atom positions and
    cell strain during its official forward call. Candidate source cannot use
    autograd.grad or enable_grad. Legacy coordinate-only adapters remain valid.
    No backward call is allowed. Attempts remain violations even if candidate
    code catches the immediate exception.
    """

    def __init__(self, model, backbone=None, *, stage, model_family=None,
                 allowed_coordinate_tensors=(), include_buffers=False):
        if stage not in {"generation", "evaluation"}:
            raise ValueError("audit stage must be generation or evaluation")
        self.model = model
        self.backbone = model if backbone is None else backbone
        self.stage = stage
        self.model_family = model_family
        self.coordinate_tensors = {}
        self.strain_tensors = {}
        self.violations = []
        self.forward_calls = 0
        self.coordinate_grad_calls = 0
        self.strain_grad_calls = 0
        self.initial_parameter_ids = {id(p) for p in model.parameters()}
        self.allowed_coordinate_tensors = allowed_coordinate_tensors
        self.frozen_parameters = {}
        self.receipt = None
        self.include_buffers = include_buffers
        self.frozen_buffers = {}

    def allow_coordinates(self, *tensors):
        if self.model_family not in {"chgnet", "mace"}:
            self._violate("coordinate autodiff exception applies only to CHGNet/MACE")
        self._check()
        for tensor in tensors:
            self._validate_geometry(tensor)
            self.coordinate_tensors[id(tensor)] = tensor

    def _aliases_parameter(self, tensor):
        if not isinstance(tensor, torch.Tensor):
            return False
        return any(torch._C._is_alias_of(tensor, parameter)
                   for parameter in self.frozen_parameters.values())

    def _validate_geometry(self, tensor):
        if not isinstance(tensor, torch.Tensor) or isinstance(tensor, nn.Parameter):
            self._violate("geometry inputs must be tensors, never parameters")
        if id(tensor) in self.frozen_parameters or self._aliases_parameter(tensor):
            self._violate("a model or branch parameter alias cannot be geometry")
        # Nonleaf disguises such as parameter * 1 retain an AccumulateGrad leaf.
        # Native geometry may be nonleaf, but must not depend on a Parameter.
        pending = [tensor.grad_fn] if tensor.grad_fn is not None else []
        visited = set()
        while pending:
            node = pending.pop()
            if node in visited:
                continue
            visited.add(node)
            leaf = getattr(node, "variable", None)
            if isinstance(leaf, nn.Parameter) or (leaf is not None and self._aliases_parameter(leaf)):
                self._violate("a parameter-derived tensor cannot be geometry")
            pending.extend(parent for parent, _ in node.next_functions if parent is not None)

    @contextlib.contextmanager
    def trusted_geometry(self, *, atomic_positions, cell_strains=()):
        """Runner-only scope for exact native geometry tensors, never candidates.

        The adapter owns the audit object and supplies tensors created by the
        official model's graph builder. Permissions expire when _compute exits.
        """
        if self.model_family not in {"chgnet", "mace"}:
            self._violate("geometry autodiff exception applies only to physical models")
        self._check()
        positions, strains = tuple(atomic_positions), tuple(cell_strains)
        if not positions:
            self._violate("native atomic positions are required")
        for tensor in positions:
            self._validate_geometry(tensor)
            if tensor.ndim != 2 or tensor.shape[1] != 3:
                self._violate("native atomic positions must have N-by-3 shape")
        for tensor in strains:
            self._validate_geometry(tensor)
            if tensor.shape != (3, 3):
                self._violate("native cell strain must have 3-by-3 shape")
        previous_positions, previous_strains = self.coordinate_tensors, self.strain_tensors
        self.coordinate_tensors = {id(tensor): tensor for tensor in positions}
        self.strain_tensors = {id(tensor): tensor for tensor in strains}
        try:
            yield
        finally:
            self.coordinate_tensors, self.strain_tensors = previous_positions, previous_strains

    def _violate(self, message):
        self.violations.append(message)
        raise AuditViolation(message)

    def _freeze(self, parameter):
        if parameter is None:
            return
        if parameter.grad is not None:
            self._violate("pre-existing parameter gradient")
        parameter.requires_grad_(False)
        self.frozen_parameters[id(parameter)] = parameter

    def _check_buffer(self, buffer):
        if buffer is None:
            return
        if buffer.requires_grad or buffer.grad is not None:
            self._violate("registered buffer enabled gradients")
        self.frozen_buffers[id(buffer)] = buffer

    def _check(self):
        for parameter in self.frozen_parameters.values():
            if parameter.requires_grad or parameter.grad is not None:
                self._violate("model or branch parameter enabled gradients")
        for parameter in self.model.parameters():
            self._freeze(parameter)
        if self.include_buffers:
            for buffer in (*self.frozen_buffers.values(), *self.model.buffers()):
                self._check_buffer(buffer)

    def __enter__(self):
        for parameter in self.model.parameters():
            self._freeze(parameter)
        if self.include_buffers:
            for buffer in self.model.buffers():
                self._check_buffer(buffer)
        if self.allowed_coordinate_tensors:
            self.allow_coordinates(*self.allowed_coordinate_tensors)
        self.saved = {
            "tensor_backward": torch.Tensor.backward,
            "autograd_backward": torch.autograd.backward,
            "autograd_grad": torch.autograd.grad,
            "register_parameter": nn.Module.register_parameter,
            "enable_grad": torch.enable_grad,
            "autograd_enable_grad": torch.autograd.enable_grad,
        }
        if self.include_buffers:
            self.saved["register_buffer"] = nn.Module.register_buffer
        self.blocked_functions = []

        def backward(*args, **kwargs):
            self._violate("backward is prohibited for zero-gradient methods")

        def grad(outputs, inputs, *args, **kwargs):
            values = (inputs,) if isinstance(inputs, torch.Tensor) else tuple(inputs)
            self._check()
            positions = values and all(self.coordinate_tensors.get(id(tensor)) is tensor for tensor in values)
            strains = values and all(self.strain_tensors.get(id(tensor)) is tensor for tensor in values)
            if self.model_family not in {"chgnet", "mace"} or not (positions or strains):
                self._violate("autograd.grad inputs are not explicitly allowed native geometry")
            for tensor in values:
                self._validate_geometry(tensor)
            if positions:
                self.coordinate_grad_calls += 1
            else:
                self.strain_grad_calls += 1
            return self.saved["autograd_grad"](outputs, inputs, *args, **kwargs)

        def register(module, name, parameter):
            result = self.saved["register_parameter"](module, name, parameter)
            self._freeze(parameter)
            return result

        def register_buffer(module, name, tensor, persistent=True):
            result = self.saved["register_buffer"](module, name, tensor, persistent=persistent)
            self._check_buffer(tensor)
            return result

        def unsupported_derivative(*args, **kwargs):
            self._violate("only trusted native geometry autograd.grad is permitted")

        def before_forward(module, args):
            self._check()

        def backbone_forward(module, args, output):
            self.forward_calls += 1

        torch.Tensor.backward = backward
        torch.autograd.backward = backward
        torch.autograd.grad = grad
        torch.enable_grad = unsupported_derivative
        torch.autograd.enable_grad = unsupported_derivative
        nn.Module.register_parameter = register
        if self.include_buffers:
            nn.Module.register_buffer = register_buffer
        for namespace in (torch.func, torch.autograd.functional):
            for name in ("grad", "grad_and_value", "jacrev", "jacfwd", "hessian",
                         "jvp", "vjp", "jacobian", "hvp", "vhp"):
                if hasattr(namespace, name):
                    self.blocked_functions.append((namespace, name, getattr(namespace, name)))
                    setattr(namespace, name, unsupported_derivative)
        self.pre_hook = nn.modules.module.register_module_forward_pre_hook(before_forward)
        self.backbone_hook = self.backbone.register_forward_hook(backbone_forward)
        self.started = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        audit_error = None
        try:
            if exc_type is None:
                try:
                    self._check()
                    if self.violations:
                        raise AuditViolation("caught prohibited operation remains an audit failure")
                except AuditViolation as error:
                    audit_error = error
            self.receipt = {
                "code_version": AUDIT_VERSION + "-phase-a-buffers" if self.include_buffers else AUDIT_VERSION,
                "stage": self.stage,
                "runtime_pass": exc_type is None and audit_error is None and not self.violations,
                "original_parameters_numel": sum(p.numel() for key, p in self.frozen_parameters.items()
                                                 if key in self.initial_parameter_ids),
                "new_parameters_numel": sum(p.numel() for key, p in self.frozen_parameters.items()
                                            if key not in self.initial_parameter_ids),
                "backbone_forward_calls": self.forward_calls,
                "coordinate_grad_calls": self.coordinate_grad_calls,
                "strain_grad_calls": self.strain_grad_calls,
                "geometry_grad_calls": self.coordinate_grad_calls + self.strain_grad_calls,
                "coordinate_permissions_bound_to_live_tensor_identity": True,
                "elapsed_seconds": time.perf_counter() - self.started,
                "violations": list(self.violations),
            }
        finally:
            self.coordinate_tensors.clear()
            self.strain_tensors.clear()
            self.pre_hook.remove()
            self.backbone_hook.remove()
            if self.include_buffers:
                nn.Module.register_buffer = self.saved["register_buffer"]
            torch.Tensor.backward = self.saved["tensor_backward"]
            torch.autograd.backward = self.saved["autograd_backward"]
            torch.autograd.grad = self.saved["autograd_grad"]
            torch.enable_grad = self.saved["enable_grad"]
            torch.autograd.enable_grad = self.saved["autograd_enable_grad"]
            nn.Module.register_parameter = self.saved["register_parameter"]
            for namespace, name, function in self.blocked_functions:
                setattr(namespace, name, function)
        if audit_error is not None:
            raise audit_error
        return False


class TrustedCHGNetGeometry(contextlib.AbstractContextManager):
    """Runner-owned adapter around CHGNet 0.3.0's official _compute entry.

    This wrapper grants no parameter permissions and does not change grad mode.
    Its audit reference must not be passed to candidate solve/apply functions.
    """

    def __init__(self, model, audit):
        from chgnet.model.model import CHGNet
        self.model, self.audit = model, audit
        self.original_compute = model._compute
        if getattr(self.original_compute, "__func__", None) is not CHGNet._compute:
            raise AuditViolation("trusted geometry adapter requires official CHGNet _compute")
        if audit.model is not model or audit.model_family != "chgnet":
            raise AuditViolation("trusted geometry adapter requires the audited CHGNet model")

    def __enter__(self):
        self.model._compute = self.compute
        return self

    def compute(self, graph, *args, **kwargs):
        compute_stress = kwargs.get("compute_stress", args[1] if len(args) > 1 else False)
        strains = tuple(graph.strains) if compute_stress else ()
        if not compute_stress and any(strain is not None for strain in graph.strains):
            raise AuditViolation("native strain present without stress request")
        with self.audit.trusted_geometry(atomic_positions=graph.atom_positions,
                                         cell_strains=strains):
            return self.original_compute(graph, *args, **kwargs)

    def __exit__(self, exc_type, exc_value, traceback):
        self.model._compute = self.original_compute
        return False


def assert_zero_initialized_equivalence(original_output, patched_output):
    if not isinstance(original_output, torch.Tensor) or not isinstance(patched_output, torch.Tensor):
        raise TypeError("adapter must extract comparable output tensors")
    if not torch.equal(original_output, patched_output):
        raise AuditViolation("zero-initialized patch does not exactly preserve the original output")
    return {"zero_initialization_exact_equal": True}


def parameter_change_report(original_state, patched_model):
    """Original parameter snapshot must come from the trusted checkpoint loader."""
    parameters = dict(patched_model.named_parameters())
    removed = set(original_state) - set(parameters)
    if removed:
        raise AuditViolation(f"original parameters removed {sorted(removed)}")
    original_numel = sum(value.numel() for value in original_state.values())
    changed = 0
    for name, before in original_state.items():
        after = parameters[name].detach().cpu()
        if before.shape != after.shape:
            raise AuditViolation(f"original parameter shape changed {name}")
        changed += int(torch.count_nonzero(before.cpu() != after))
    added = sum(parameter.numel() for name, parameter in parameters.items() if name not in original_state)
    return {
        "original_parameters_numel": original_numel,
        "changed_original_parameters_numel": changed,
        "changed_original_fraction": changed / original_numel if original_numel else 0.0,
        "new_parameters_numel": added,
    }


def backbone_contribution_check(predict, backbone, *, atol=0.0):
    """Ablate a designated tensor backbone output on the SAME calibration input.

    The trusted adapter supplies a deterministic zero-argument predict callback.
    This check must be paired with native backbone forward-call receipts. It
    detects replacement predictors that execute the backbone but ignore it.
    """
    with torch.no_grad():
        original = predict().detach().cpu()

    def ablate(module, args, output):
        if not isinstance(output, torch.Tensor):
            raise TypeError("choose a tensor-output backbone layer for contribution audit")
        return torch.zeros_like(output)

    handle = backbone.register_forward_hook(ablate)
    try:
        with torch.no_grad():
            ablated = predict().detach().cpu()
    finally:
        handle.remove()
    if original.shape != ablated.shape or not torch.isfinite(original).all() or not torch.isfinite(ablated).all():
        raise AuditViolation("invalid outputs in backbone contribution check")
    difference = float(torch.max(torch.abs(original - ablated))) if original.numel() else 0.0
    if difference <= atol:
        raise AuditViolation("final output does not change when original backbone output is ablated")
    return {"backbone_contribution_pass": True, "max_output_change": difference,
            "numerical_atol": atol}

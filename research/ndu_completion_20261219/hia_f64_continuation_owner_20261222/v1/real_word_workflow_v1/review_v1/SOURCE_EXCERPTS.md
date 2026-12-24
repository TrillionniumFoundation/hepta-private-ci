# Fixed source excerpts; not reobserved installed source

## context workload and budget

Fixed hepta/hia_agent_service.py @17a779bd, lines 1531–1569.

```python
            validate(workload, WORKLOAD_SCHEMA, "workload")
            foreign_buffer_exports = export_manifest(workload)
        if self.hosted_scalar is not None and foreign_buffer_exports:
            reject("E_HIA_HOSTED_SCALAR_PROFILE", "hosted ARM64 contexts admit scalar workloads only", "context")
        if self.producer is not None and foreign_buffer_exports:
            reject("E_HIA_SELFHOST_PROFILE", "selfhost contexts admit scalar workloads only", "context")
        snapshot_bytes = (0 if self.complete_pipeline_source is not None or self.typed_workspace is not None else
            sum(buffer_size(value) for case in workload["cases"]
                for value in case["arguments"] if type(value) is dict))
        if snapshot_bytes > MAX_WORKLOAD_BUFFER_BYTES:
            reject("E_HIA_BUFFER_BUDGET", "frozen workload exceeds 32 MiB of external byte snapshots", "context")
        validate(objective, OBJECTIVE_SCHEMA, "objective")
        if self.complete_pipeline_source is not None and (objective["metric"] != "artifact_bytes"
                or objective["required_claims"] != ["core_admission"]
                or objective.get("require_net_benefit", False)):
            reject("E_HIA_COMPLETE_PIPELINE_PROFILE",
                   "complete pipeline context supports artifact-byte accounting and Core admission only", "context")
        if self.typed_workspace is not None and (objective["metric"] != "artifact_bytes"
                or objective["required_claims"] != ["core_admission"]
                or objective.get("require_net_benefit", False)):
            reject("E_HIA_TYPED_WORKSPACE_PROFILE",
                   "compile-only Typed context supports artifact-byte accounting and Core admission, not execution or net-benefit claims", "context")
        if self.hosted_scalar is not None and any(claim != "core_admission" for claim in objective["required_claims"]):
            reject("E_HIA_HOSTED_SCALAR_PROFILE", "hosted ARM64 supports only Core admission; native proof claims are unavailable", "context")
        validate(cost_policy, COST_POLICY_SCHEMA, "cost_policy")
        for name in ("max_candidates", "max_model_tokens", "max_total_wall_ms", "max_native_wall_ms"):
            args["budget"][name] = int(args["budget"][name])
        uint64(cost_policy["expected_invocations"], "expected_invocations")
        memory = uint64(args["budget"]["max_memory_bytes"], "max_memory_bytes")
        if not 64 * 1024**2 <= memory <= 4 * 1024**3:
            reject("E_HIA_BUDGET", "execution profile admits 64 MiB..4 GiB address-space budgets", "context")
        if args["budget"]["max_native_wall_ms"] > args["budget"]["max_total_wall_ms"]:
            reject("E_HIA_BUDGET", "native wall budget exceeds total wall budget", "context")
        for name in ("model_wall_ns", "discovery_wall_ns"):
            if cost_policy["external_costs"][name] is not None:
                uint64(cost_policy["external_costs"][name], name)
        tokens = cost_policy["external_costs"]["model_tokens"]
        if tokens is not None and tokens > args["budget"]["max_model_tokens"]:
            reject("E_HIA_BUDGET", "reported model tokens exceed the frozen budget", "context")
```

## native context binding

Fixed hepta/hia_agent_service.py @17a779bd, lines 2467–2478.

```python
    def _native(self, ref, context=None, *, program_reader=None):
        data, metadata = self.store.get(ref, kind="native")
        if metadata["installation"] != self.identities or context is not None and metadata["context"] != context:
            reject("E_HIA_RECEIPT_BINDING", "native artifact belongs to a different context or implementation")
        program = (self._program(metadata["candidate"]) if program_reader is None
                   else program_reader(metadata["candidate"]))
        retained_context = self._context(metadata["context"])
        exports = tuple(map(tuple, retained_context.get("foreign_buffer_exports", [])))
        if (metadata["core_sha256"] != program.sha256 or _signatures(program, exports) != metadata["signatures"]
                or metadata.get("foreign_buffer_exports", []) != [list(pair) for pair in exports]):
            reject("E_HIA_RECEIPT_BINDING", "native artifact's admitted Core identity differs")
        return data, metadata, program
```

## evaluate before ABI check

Fixed hepta/hia_agent_service.py @17a779bd, lines 3048–3075.

```python
    def _hia_evaluate(self, args):
        self._reject_hosted_execution()
        if self._scalar_delivery() and not self._selfhost_execution():
            reject("E_HIA_EXECUTION_PROFILE", "this selfhost scalar shared delivery profile does not enable evaluation", "execution")
        from .hia_agent_runner import run_native_batch, run_reference_batch
        from .hia_agent_buffers import validate_cases
        started = time.monotonic_ns()
        context = self._context(args["context"])
        baseline_bytes, baseline_meta, baseline_program = self._native(args["baseline_artifact"], args["context"])
        candidate_bytes, candidate_meta, candidate_program = self._native(args["candidate_artifact"], args["context"])
        built = self._build_receipt(args["build_receipt"], args["context"], args["candidate_artifact"])
        execution_inputs = ({label: self._execution_inputs(args[label + "_artifact"], args["context"])
                             for label in ("baseline", "candidate")} if self._checked_execution() else {})
        execution_fields = ({self._execution_field(): self._execution_profile(),
            "execution_subjects": {label: value["subject_ref"] for label, value in execution_inputs.items()}}
            if execution_inputs else {})
        if baseline_meta["output_kind"] != "shared" or candidate_meta["output_kind"] != "shared":
            reject("E_HIA_EXECUTION_PROFILE", "evaluation requires retained direct shared images", "execution")
        if baseline_meta["signatures"] != candidate_meta["signatures"]:
            reject("E_HIA_ABI", "baseline and candidate frozen public ABI differ", "execution")
        if context["baseline_core_sha256"] is not None and context["baseline_core_sha256"] != baseline_program.sha256:
            reject("E_HIA_BASELINE", "evaluation baseline differs from the frozen Core snapshot", "execution")
        objective = self._required_claims(context, args["candidate_artifact"],
                                         args["verification_receipts"], baseline_program.sha256)
        workload, _ = self.store.get_json(context["workload"])
        validate(workload, WORKLOAD_SCHEMA, "workload")
        validate_cases(baseline_meta["signatures"], workload["cases"])
        exports = tuple(map(tuple, context.get("foreign_buffer_exports", [])))
```

## reference begins after ABI check

Fixed hepta/hia_agent_service.py @17a779bd, lines 3085–3089.

```python
        references = {}
        for label, program in (("baseline", baseline_program), ("candidate", candidate_program)):
            reference = run_reference_batch(program, workload["cases"], timeout_ms=remaining_total_ms(),
                memory_bytes=uint64(context["budget"]["max_memory_bytes"], "max_memory_bytes"),
                foreign_buffer_exports=exports, _temporary_root=self.store.root)
```

## native begins later

Fixed hepta/hia_agent_service.py @17a779bd, lines 3140–3147.

```python
            def run(cases, warmup, repetitions):
                runner = self._run_selfhost_execution if execution_inputs else run_native_batch
                selected = {"execution_inputs": execution_inputs[label]} if execution_inputs else {}
                return budget_claim.run(runner, data, metadata["signatures"], cases,
                    now=time.monotonic_ns(), total_ms=remaining_total_ms(),
                    warmup=int(warmup), repetitions=int(repetitions),
                    memory_bytes=uint64(context["budget"]["max_memory_bytes"], "max_memory_bytes"),
                    _temporary_root=self.store.root, **selected)
```

## existing consumer arguments/lease boundary

Fixed hepta/hia_agent_service.py @17a779bd, lines 3497–3518.

```python
    def invoke_lease(self, lease, function, arguments):
        self._reject_hosted_execution()
        from .hia_agent_runner import run_native_batch
        from .hia_agent_buffers import validate_arguments
        if self._scalar_delivery() and not self._selfhost_execution():
            reject("E_HIA_EXECUTION_PROFILE", "this selfhost shared delivery profile does not enable lease execution", "execution")
        lease = self._lease(lease)
        data, metadata, _program = self._native(lease["artifact"])
        if metadata["output_kind"] != "shared":
            reject("E_HIA_ABI", "slot generation is not an executable shared image")
        signature = metadata["signatures"].get(function) if type(function) is str else None
        if signature is None:
            reject("E_HIA_ARGUMENTS", "call does not match the retained public ABI")
        # Freeze before validation: mutable caller dictionaries/lists must not
        # change between admission and the disposable child's invocation.
        arguments = decode_data(wire(list(arguments) if type(arguments) is tuple else arguments))
        validate_arguments(signature, arguments)
        context = self._context(metadata["context"])
        runner = self._run_selfhost_execution if self._checked_execution() else run_native_batch
        selected = ({"execution_inputs": self._execution_inputs(lease["artifact"], metadata["context"])}
                    if self._checked_execution() else {})
        result = runner(data, metadata["signatures"], [{"function": function, "arguments": arguments}],
```

## Exact scalar guard

Fixed hepta/hia_opcodes.py @17a779bd, git blob 16dd0f0eb9c7d69cc0bbccc64ec28d4d85f58cf5.

```python
def scalar_value_valid(value, typ):
    if typ in WIDTHS:
        bits = WIDTHS[typ]
        low, high = (-(1 << (bits - 1)), (1 << (bits - 1)) - 1) if typ.startswith("i") else (0, (1 << bits) - 1)
        return type(value) is int and low <= value <= high
    return type(value) is bool if typ == "bool" else value is None if typ == "unit" else False
```

"""Fixed refusals with real wrapper entries and exact restoration evidence."""
import hashlib
import json
import traceback
import torch
from initial_state_conditioner import conditioned_stem_forward


def _tensor_identity(value):
    raw = value.detach().cpu().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return dict(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def _snapshot(module):
    values = {name:value.detach().clone() for name,value in module.state_dict().items()}
    flags = {name:bool(value.requires_grad) for name,value in module.named_parameters()}
    gradients = {name:(None if value.grad is None else value.grad.detach().clone())
                 for name,value in module.named_parameters()}
    training = {name:bool(part.training) for name,part in module.named_modules()}
    public = dict(state={name:_tensor_identity(value) for name,value in values.items()},
                  requires_grad=flags, training=training,
                  gradients={name:(None if value is None else _tensor_identity(value))
                             for name,value in gradients.items()})
    return dict(values=values, flags=flags, gradients=gradients, training=training, public=public)

def _restore_dtype_case(module, snapshot):
    module.double()
    module.load_state_dict(snapshot["values"], strict=True)
    with torch.no_grad():
        for name, value in module.named_parameters():
            value.requires_grad_(snapshot["flags"][name])
            old = snapshot["gradients"][name]
            value.grad = None if old is None else old.clone()
    for name, part in module.named_modules():
        part.training = snapshot["training"][name]


def _error(error):
    return dict(type=type(error).__name__, message=str(error)[:1024],
                traceback="".join(traceback.format_exception(type(error),error,error.__traceback__))[-4096:])


def _observation(model, conditioner, adapter, source, lengths, evidence):
    return dict(meter=dict(evidence.meter.totals()), model=_snapshot(model)["public"],
        conditioner=_snapshot(conditioner)["public"], rng=_tensor_identity(torch.get_rng_state()),
        source=_tensor_identity(source), lengths=None if lengths is None else _tensor_identity(lengths),
        model_configuration=json.loads(json.dumps(model.configuration,sort_keys=True,allow_nan=False)),
        conditioner_profile={k:getattr(conditioner,k) for k in ("width","layers","steps","initialization")},
        adapter=dict(kind=adapter.kind, conditioning_mode=adapter.conditioning_mode,
                     training=bool(adapter.training)))


def _cases(kind, model, conditioner, adapter, source, lengths):
    batch = source.shape[0]
    frames = source if kind == "image" else source.reshape(batch,64,64)
    mask = torch.ones(frames.shape[:2],dtype=torch.bool)
    mode = adapter.conditioning_mode
    def helper(value=frames, valid=mask, selected=mode):
        return conditioned_stem_forward(model.stem, conditioner, value, valid,
                                        conditioning_mode=selected, return_edit_cache=True)
    nan_source = source.detach().clone()
    nan_source.reshape(-1)[0] = float("nan")
    nan_frames = frames.detach().clone()
    nan_frames.reshape(-1)[0] = float("nan")
    expanded = source[:1].expand((9,)+tuple(source.shape[1:]))
    nine_lengths = None if lengths is None else lengths[:1].expand(9)
    empty_lengths = None if lengths is None else lengths[:0]
    constructor = type(adapter)
    rows = [
        ("constructor_kind", lambda: constructor(model,conditioner,kind="invalid",conditioning_mode=mode),
         0, "declare image or speech", None),
        ("constructor_mode", lambda: constructor(model,conditioner,kind=kind,conditioning_mode="invalid"),
         0, "declare conditioning mode", None),
        ("adapter_input_float32", lambda: adapter(source.float(),lengths),
         1, "CPU float64 content required", None),
        ("adapter_shape", lambda: adapter(source[..., :-1],lengths),
         1, "bounded original content shape", None),
        ("adapter_empty_batch", lambda: adapter(source[:0],empty_lengths),
         1, "bounded original content shape", None),
        ("adapter_nine_batch", lambda: adapter(expanded,nine_lengths),
         1, "bounded original content shape", None),
        ("adapter_nonfinite", lambda: adapter(nan_source,lengths),
         1, "finite original content required", None),
        ("adapter_lengths", lambda: adapter(source,torch.ones(batch,dtype=torch.int64)) if kind == "image"
         else adapter(source,lengths.to(torch.int32)),
         1, "image profile has no lengths" if kind == "image" else "CPU int64 valid PCM lengths in [1,4096] required", None),
        ("helper_mask_dtype", lambda: helper(valid=mask.float()),
         0, "validity mask before learned projections", None),
        ("helper_mask_shape", lambda: helper(valid=mask[:,:-1]),
         0, "validity mask before learned projections", None),
        ("helper_mask_empty", lambda: helper(valid=torch.zeros_like(mask)),
         0, "validity mask before learned projections", None),
        ("helper_mode", lambda: helper(selected="invalid"),
         0, "declare conditioning mode", None),
        ("helper_nonfinite", lambda: helper(value=nan_frames),
         0, "bounded finite inputs required", None),
        ("conditioner_embedding_float32", lambda: conditioner(
            torch.zeros((batch,conditioner.steps,conditioner.width),dtype=torch.float32),mask),
         0, "CPU float64 embeddings required", None),
        ("helper_conditioner_float32", lambda: helper(),
         0, "conditioner parameters must remain CPU float64", "conditioner"),
        ("adapter_model_float32", lambda: adapter(source,lengths),
         1, "all model and conditioner parameters must be CPU float64", "model"),
    ]
    if kind == "speech":
        rows += [
            ("speech_zero_length", lambda: adapter(source,torch.zeros_like(lengths)), 1,
             "CPU int64 valid PCM lengths in [1,4096] required", None),
            ("speech_over_length", lambda: adapter(source,torch.full_like(lengths,4097)), 1,
             "CPU int64 valid PCM lengths in [1,4096] required", None),
            ("speech_length_shape", lambda: adapter(source,lengths[:,None]), 1,
             "CPU int64 valid PCM lengths in [1,4096] required", None),
        ]
    return rows

def run_negatives(kind, model, conditioner, adapter, source, lengths, evidence):
    if kind not in ("image","speech") or adapter.model is not model or adapter.conditioner is not conditioner or adapter.kind != kind:
        raise ValueError("exact shared model/conditioner/adapter identity")
    key = kind + ".negative_interfaces"
    if key in evidence.live:
        raise ValueError("one fixed negative sequence per modality")
    cases = _cases(kind,model,conditioner,adapter,source,lengths)
    expected = 16 if kind == "image" else 19
    expected_entries = 7 if kind == "image" else 10
    if len(cases) != expected or sum(row[2] for row in cases) != expected_entries:
        raise AssertionError("fixed negative inventory")
    result = dict(records=[], passed=False, expected_count=expected,
                  expected_full_entry_delta=expected_entries, actual_count=0)
    evidence.live[key] = result
    counter_names = {"full_forward_entries","full_forward_completed","stem_entries","decoder_entries",
                     "input_projection_entries","head_entries","completed_block_events",
                     "completed_dense_macs","completed_output_tensor_bytes"}
    for index, (name, call, delta, expected_message, dtype_target) in enumerate(cases):
        before = _observation(model,conditioner,adapter,source,lengths,evidence)
        row = dict(index=index, case=name, before=before, expected_full_entry_delta=delta,
                   expected_error_substring=expected_message, injected_dtype_target=dtype_target,
                   status="STARTED", rejected=False, passed=False)
        result["records"].append(row)
        evidence.emit(kind+".negative."+name+".enter", dict(index=index,expected_full_entry_delta=delta))
        original_error = restore_error = observe_error = None
        changed = {"model":model, "conditioner":conditioner}.get(dtype_target)
        snapshot = _snapshot(changed) if changed is not None else None
        try:
            if changed is not None:
                changed.float()
                row["injected_parameter_dtypes"] = {n:str(p.dtype) for n,p in changed.named_parameters()}
            answer = call()
            row["actual_returned_type"] = type(answer).__name__
            del answer
        except BaseException as error:
            original_error = error
            row["call_error"] = _error(error)
            row["rejected"] = isinstance(error,(TypeError,ValueError)) and expected_message in str(error)
        finally:
            if changed is not None:
                try:
                    _restore_dtype_case(changed,snapshot)
                    row["dtype_restoration_completed"] = True
                except BaseException as error:
                    restore_error = error
                    row["restore_error"] = _error(error)
                    row["dtype_restoration_completed"] = False
        try:
            after = _observation(model,conditioner,adapter,source,lengths,evidence)
            row["after"] = after
            meter_before, meter_after = before["meter"], after["meter"]
            meter_ok = (set(meter_before) == set(meter_after) == counter_names and
                all(meter_after[k] == meter_before[k] + (delta if k == "full_forward_entries" else 0)
                    for k in counter_names))
            row["actual_meter_delta"] = {k:meter_after[k]-meter_before[k] for k in counter_names}
            row["meter_matches_declared_refusal_path"] = meter_ok
            row["state_flags_input_rng_unchanged"] = all(before[k] == after[k] for k in before if k != "meter")
            row["passed"] = (row["rejected"] and restore_error is None and meter_ok and
                             row["state_flags_input_rng_unchanged"])
        except BaseException as error:
            observe_error = error
            row["observation_error"] = _error(error)
        row["status"] = "COMPLETED" if row["passed"] else "FAILED"
        result["actual_count"] = len(result["records"])
        try:
            evidence.emit(kind+".negative."+name+".done", row)
        except BaseException as error:
            row["preservation_error"] = _error(error)
            evidence.retention_errors.append(dict(stage=kind+".negative."+name,type=type(error).__name__,error=str(error)[:512]))
            if original_error is not None:
                raise original_error
            if restore_error is not None:
                raise restore_error
            if observe_error is not None:
                raise observe_error
            raise
        if not row["passed"]:
            if original_error is not None:
                raise original_error
            if restore_error is not None:
                raise restore_error
            if observe_error is not None:
                raise observe_error
            raise AssertionError("negative interface accepted or changed observed state/cost: "+name)
    result["passed"] = len(result["records"]) == expected and all(row["passed"] for row in result["records"])
    return result

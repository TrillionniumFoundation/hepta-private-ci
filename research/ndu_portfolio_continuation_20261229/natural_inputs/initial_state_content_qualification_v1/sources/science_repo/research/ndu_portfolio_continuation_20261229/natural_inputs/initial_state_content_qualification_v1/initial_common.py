"""Frozen real inputs, scalar law and exact snapshots for initial-state qualification."""
import math
import torch
from initial_state_conditioner import BoundedInitialConditioner
from initial_state_modal_adapter import InitialStateModalAdapter
from model_data import EXPECTED
from qualified_implicit_ndu import Profile, ndu_backup

PROFILE = Profile(1., .02, .005, .1, 4., .02)
MODES = ("initial_only", "initial_and_stream")
INIT_SEEDS = {"image":3201, "speech":3202}
DIRECTION_SEEDS = {"image":3211, "speech":3221}
STEPS = (2. ** -10, 2. ** -12)
CHAIN_ATOL, CHAIN_RTOL = 2e-12, 2e-10
FD_ATOL, FD_RTOL, FD_RELATIVE_LIMIT = 2e-8, 2e-4, .002
TERMINAL_DIFFERENCE_FLOOR = 8e-12
EPSILON64 = 2. ** -52


def snapshot(module):
    return {name:value.detach().clone() for name,value in module.state_dict().items()}


def flags(module):
    return {name:value.requires_grad for name,value in module.named_parameters()}


def restore(module, state):
    with torch.no_grad():
        current = module.state_dict()
        if set(current) != set(state):
            raise ValueError("exact state keys for restoration")
        for name,value in current.items():
            if value.dtype != state[name].dtype or value.shape != state[name].shape:
                raise ValueError("restoration dtype/shape must already match")
            value.copy_(state[name])


def same_tensor(first, second):
    return (first.shape==second.shape and first.dtype==second.dtype and first.device==second.device
            and torch.equal(first.detach().contiguous().reshape(-1).view(torch.uint8),
                            second.detach().contiguous().reshape(-1).view(torch.uint8)))


def exact_state(module, state):
    current = module.state_dict()
    return set(current)==set(state) and all(same_tensor(current[k],v) for k,v in state.items())


def construct_adapters(model, kind):
    before = torch.get_rng_state().clone()
    with torch.random.fork_rng(devices=[]):
        torch.manual_seed(INIT_SEEDS[kind])
        learned = BoundedInitialConditioner(32,2,EXPECTED[kind]["tokens"],initialization="torch_default")
        legacy = BoundedInitialConditioner(32,2,EXPECTED[kind]["tokens"],initialization="legacy_half")
    if not torch.equal(before,torch.get_rng_state()):
        raise AssertionError("conditioner construction changed global CPU RNG")
    adapters = {
        "legacy_stream":InitialStateModalAdapter(model,legacy,kind=kind,conditioning_mode="initial_and_stream"),
        "legacy_only":InitialStateModalAdapter(model,legacy,kind=kind,conditioning_mode="initial_only"),
        "initial_only":InitialStateModalAdapter(model,learned,kind=kind,conditioning_mode="initial_only"),
        "initial_and_stream":InitialStateModalAdapter(model,learned,kind=kind,conditioning_mode="initial_and_stream"),
    }
    for adapter in adapters.values():
        adapter.eval()
    return {"legacy":legacy,"learned":learned},adapters


def fixed_directions(conditioner, kind):
    generator = torch.Generator(device="cpu").manual_seed(DIRECTION_SEEDS[kind])
    weight = torch.randn(conditioner.head.weight.shape,generator=generator,dtype=torch.float64)
    weight = weight / torch.linalg.vector_norm(weight)
    bias = torch.ones_like(conditioner.head.bias) / math.sqrt(conditioner.head.bias.numel())
    return {"weight":weight,"bias":bias}


def model_stream(kind, source, lengths):
    if kind=="image":
        return source
    mask = torch.arange(4096)[None,:] < lengths[:,None]
    return (source*mask).reshape(4,64,64)


def private_output(output, capture):
    value = {key:output[key] for key in ("reconstruction","latent","states")}
    if "initial" in output:
        value.update(initial=output["initial"],valid_frames=output["valid_frames"],
                     last_valid_indices=output["last_valid_indices"],
                     conditioning_mode=output["conditioning_mode"])
    elif "encoded" in output:
        value["encoded"] = output["encoded"]
    return {"output":value,"observed_hooks":capture}


def readout_copy(u, output, y, local):
    return dict(utility=u.detach().clone(),continuation=y.detach().clone(),
        reconstruction=output["reconstruction"].detach().clone(),
        latent=output["latent"].detach().clone(),
        states=[x.detach().clone() for x in output["states"]],
        initial_flat=(output["initial"]["flat_state"].detach().clone() if "initial" in output else None),
        local=(local.detach().clone() if local is not None else None))


def equal_readout(first, second, *, include_initial=False):
    names = ("utility","continuation","reconstruction","latent")
    good = all(same_tensor(first[key],second[key]) for key in names)
    good = good and len(first["states"])==len(second["states"])==4
    good = good and all(same_tensor(a,b) for a,b in zip(first["states"],second["states"]))
    if include_initial:
        good = good and same_tensor(first["initial_flat"],second["initial_flat"]) and same_tensor(first["local"],second["local"])
    return good


def forward_value(subject, kind, source, target, lengths, evidence, label, *, original=False):
    evidence.emit(kind+"."+label+".enter")
    before = evidence.meter.totals()
    evidence.meter.start_capture()
    if original:
        output = subject(source,trace=True) if kind=="image" else subject(source,lengths,trace=True)
    else:
        output = subject(source,lengths)
    capture = evidence.meter.capture
    reconstruction = output["reconstruction"]
    if kind=="image":
        losses = (reconstruction-target).square().reshape(4,-1).mean(dim=1)
        y,shape,lower = -.25-losses,(4,28,28),-1.25
    else:
        valid = torch.arange(4096)[None,:] < lengths[:,None]
        losses = ((reconstruction-target).square()*valid).sum(dim=1)/lengths
        y,shape,lower = -.25-.5*losses,(4,4096),-2.25
    local = output["initial"]["flat_state"].mean() if not original else None
    artifact = evidence.save_tensors(kind+"."+label+".pt",
        dict(**private_output(output,capture),continuation=y,per_example_loss=losses,local_readout=local))
    values = [reconstruction,output["latent"],*output["states"],y]
    if not original:
        values += [output["initial"][key] for key in ("embedding","ordered_context","logits","flat_state")]
    if (tuple(reconstruction.shape)!=shape or tuple(output["latent"].shape)!=(4,128)
            or len(output["states"])!=4 or any(tuple(v.shape)!=(4,32) for v in output["states"])
            or any(v.device.type!="cpu" or v.dtype!=torch.float64 or not bool(torch.isfinite(v).all()) for v in values)
            or not bool(((y>=lower)&(y<=-.25)).all())):
        raise ValueError("finite original readout and continuation domain")
    generation = capture["generation"]
    expected_stream = model_stream(kind,source,lengths)
    observations = dict(
        projection_count=len(capture["projection_inputs"]),
        decoder_input_matches_affine_state_readout=same_tensor(capture["decoder_input"],2*output["latent"]-1),
        latent_is_concatenated_layer_states=torch.equal(output["latent"],torch.cat(output["states"],dim=-1)),
    )
    if original:
        observations["original_stream_matches"] = torch.equal(generation,expected_stream)
        observations["original_default_state_argument"] = capture["state_argument"] is None
        routing_ok = all(observations[k] for k in observations if k!="projection_count") and observations["projection_count"]==1
    else:
        initial = output["initial"]
        supplied = capture["state_argument"]
        observations.update(
            initializer_embedding_is_actual_projection=initial["embedding"] is capture["projection_outputs"][0],
            initializer_state_is_actual_stem_state=len(supplied)==2 and all(
                supplied[i][j] is initial["state"][i][j] for i in range(2) for j in range(2)),
            initial_state_in_declared_range=bool(((initial["flat_state"]>=1/16)&(initial["flat_state"]<=15/16)).all()),
            first_projection_input_matches=torch.equal(capture["projection_inputs"][0],expected_stream),
            actual_generation_matches=(bool((generation==0).all()) and not generation.requires_grad
                if subject.conditioning_mode=="initial_only" else torch.equal(generation,expected_stream)),
            declared_mode_matches=output["conditioning_mode"]==subject.conditioning_mode,
        )
        if kind=="speech":
            blocks = output["cache"]["blocks"]
            last = torch.div(lengths-1,64,rounding_mode="floor")
            batch = torch.arange(4)
            observations["last_valid_causal_readout"] = all(torch.equal(output["states"][2*i+j],
                blocks[i][key][batch,last]) for i in range(2) for j,key in enumerate(("b","ready")))
        routing_ok = observations["projection_count"]==2 and all(
            value for key,value in observations.items() if key!="projection_count")
    after = evidence.meter.totals()
    delta = {key:after[key]-before[key] for key in after}
    per_example = EXPECTED[kind]["macs"]+(0 if original else (139776 if kind=="image" else 393216))
    expected = dict(full_forward_entries=1,full_forward_completed=1,stem_entries=1,decoder_entries=1,
        input_projection_entries=1 if original else 2,head_entries=0 if original else 1,
        completed_block_events=8*EXPECTED[kind]["tokens"],completed_dense_macs=4*per_example,
        completed_output_tensor_bytes=4*8*(784 if kind=="image" else 4096))
    if not routing_ok or delta!=expected:
        evidence.emit(kind+"."+label+".routing_failure",dict(observations=observations,actual_delta=delta,expected_delta=expected))
        raise AssertionError("actual initializer/state/stream/readout route or hook work")
    u = ndu_backup(y,torch.zeros(4,dtype=torch.float64),torch.tensor(0.,dtype=torch.float64),PROFILE,evidence.trace)
    detail = dict(utility=float(u.detach()),utility_hex=float(u.detach()).hex(),
        continuation=y.detach().tolist(),per_example_loss=losses.detach().tolist(),
        initial_readout=float(local.detach()) if local is not None else None,
        observations=observations,actual_delta=delta,artifact=artifact)
    evidence.emit(kind+"."+label+".complete",detail)
    return u,output,y,local,capture


def difference_check(autodiff, plus, minus, step, *, terminal):
    finite = all(math.isfinite(value) for value in (autodiff,plus,minus))
    if not finite:
        return dict(passed=False,status="NONFINITE",autodiff=autodiff if math.isfinite(autodiff) else None,
                    plus=plus if math.isfinite(plus) else None,minus=minus if math.isfinite(minus) else None)
    fd = (plus-minus)/(2*step)
    absolute_error = abs(autodiff-fd)
    scale = max(abs(autodiff),abs(fd))
    resolution = 64*EPSILON64*max(1.,abs(plus),abs(minus))
    if terminal:
        resolution = max(resolution,TERMINAL_DIFFERENCE_FLOOR)
    resolved = abs(plus-minus)>resolution and scale>0
    tolerance = FD_ATOL+FD_RTOL*scale
    relative = absolute_error/scale if scale else None
    agreement = absolute_error<=tolerance and relative is not None and relative<=FD_RELATIVE_LIMIT
    status = ("WEAK_SIGNAL_UNRESOLVED" if not resolved else
              "RESOLVED_AND_AGREED" if agreement else "DIRECTIONAL_MISMATCH")
    return dict(passed=resolved and agreement,status=status,autodiff=autodiff,plus=plus,minus=minus,
        step=step,step_hex=step.hex(),finite_difference=fd,absolute_error=absolute_error,
        relative_error=relative,absolute_tolerance=tolerance,relative_limit=FD_RELATIVE_LIMIT,
        actual_pair_difference=abs(plus-minus),pair_resolution_floor=resolution,
        resolved_signal=resolved,numerical_agreement=agreement,
        resolution_is_declared_diagnostic_not_rigorous_forward_error_bound=True)

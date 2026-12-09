"""Fixed original v4 failure, unchanged 31-coordinate control, and v5 jets."""

import dataclasses
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

import torch


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jets(module, data, keep):
    arguments = [data[key][keep].clone().requires_grad_() for key in module.PARAMETERS]
    result = module.sample_interval(*arguments, gaussian=data["gaussian"][keep], uniform=data["uniform"][keep])
    gradients = {field:torch.autograd.grad(getattr(result,field).sum(), arguments, retain_graph=True)
                 for field in ("voltage","log_hit_mass")}
    return result, gradients


def compare_interval(value, interval, relative):
    value = float(value.detach()) if torch.is_tensor(value) else float(value)
    observed = Fraction.from_float(value)
    lower, upper = (Fraction(interval[key]) for key in ("lower","upper"))
    require(lower <= upper, "Reversed original exact reference")
    error = max(abs(observed-lower),abs(observed-upper))
    if lower == upper == 0:
        require(observed == 0, "Exact zero derivative became nonzero")
    else:
        require(lower*upper > 0, "A nonzero original reference interval crossed zero")
        require(error <= Fraction(relative)*min(abs(lower),abs(upper)), "Native v5 jet exceeded the fixed relative qualification gate")
    return {"actual_hex":value.hex(), "absolute_error_upper_exact":str(error), "relative_gate":relative}


def run(output):
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_hepta_torch_logmass_v4 as old
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_hepta_torch_logmass_v5 as new
    root = Path(__file__).resolve().parent
    capture, reference = root/"KERNEL_FAILURE_111.json", root/"KERNEL_EXACT_REFERENCE.json"
    require(sha(capture) == "e69d0fb85497f1b8589065bea21a9d6b95b6692f7fdabd8383ac79820f1edc35"
            and sha(reference) == "2e4336791a8459381b8c36ef58788bb3a7f7dfb502c9e35f75490ba2627be87d", "Original kernel evidence changed")
    require(sha(Path(old.__file__)) == "2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6"
            and sha(Path(new.__file__)) == "a6a0e52efee1692cdc0beb598d71160f237ee00421cbfa730695847c2c9f6672", "Numerical kernel source changed")
    contexts = json.loads(capture.read_bytes())["contexts"]
    raw, truth = contexts[1]["tensors"], json.loads(reference.read_bytes())
    data = {key:torch.tensor([float.fromhex(v) for v in raw[key]["values"]],dtype=torch.float64)
            for key in (*old.PARAMETERS,"gaussian","uniform")}
    bad = torch.tensor(contexts[0]["tensors"]["invalid"]["values"])
    require(bad.nonzero().flatten().tolist() == [27], "The original failed coordinate changed")
    all_rows = torch.ones_like(bad)
    try:
        jets(old,data,all_rows)
    except FloatingPointError as error:
        require("First-passage probabilities" in str(error), "The original failure type changed")
        old_failure = {"exception":type(error).__name__,"message":str(error)}
    else:
        raise ValueError("The current host did not reproduce the original v4 failure; preserve this result before revising qualification")
    original, original_grad = jets(old,data,~bad)
    revised, revised_grad = jets(new,data,all_rows)
    forward, backward = {}, {}
    for field in dataclasses.fields(revised):
        if field.name == "profile":
            continue
        left, right = getattr(original,field.name), getattr(revised,field.name)[~bad]
        require(left.contiguous().view(torch.uint8).equal(right.contiguous().view(torch.uint8)), "Unchanged v4-domain primal bits differ: "+field.name)
        forward[field.name] = left.numel()
    for field in original_grad:
        for key,left,right in zip(new.PARAMETERS,original_grad[field],revised_grad[field],strict=True):
            require(left.contiguous().view(torch.uint8).equal(right[~bad].contiguous().view(torch.uint8)), "Unchanged v4-domain first derivative bits differ")
            backward[field+"/"+key] = left.numel()
    require(not bool(revised.hit[27]) and float(revised.survival_probability[27]).hex() == "0x1.fffffffffffffp-1"
            and float(revised.voltage[27].detach()).hex() == truth["applied_y_as_exact_known_binary64"], "The repaired original point or binary64 endpoint differs")
    comparisons = {}
    for field,key in (("hit_probability","F"),("survival_probability","S"),("log_hit_mass","logS")):
        comparisons[field] = compare_interval(getattr(revised,field)[27],truth[key],"2e-10")
    for field,key in (("log_hit_mass","actual_survivor_global_logscore"),("voltage","actual_quantile_transport")):
        for name,value,interval in zip(new.PARAMETERS,revised_grad[field],truth[key],strict=True):
            comparisons[field+"/"+name] = compare_interval(value[27],interval,"2e-9")
    # The same numerical parameter point also exercises the new-region hit path.
    # This is a deterministic kernel unit test, not an additional random model draw.
    forced = {key:value.clone() for key,value in data.items()}
    forced["gaussian"][27], forced["uniform"][27] = 16.0, 0.5
    hit, hit_grad = jets(new,forced,bad)
    require(bool(hit.hit[0]) and float(hit.voltage[0].detach()) == 0.0
            and math.isfinite(float(hit.log_hit_mass[0].detach())), "The fixed new-region hit path is invalid")
    hit_checks = {}
    for name,value,interval in zip(new.PARAMETERS,hit_grad["log_hit_mass"],truth["rare_hit_logscore_conditional_on_H1"],strict=True):
        hit_checks[name] = compare_interval(value[0],interval,"2e-9")
    for name,value in zip(new.PARAMETERS,hit_grad["voltage"],strict=True):
        require(float(value[0]) == float(name == "reset"), "Hit-path reset transport changed")
    result = {"status":"passed", "kernel_profile":new.PROFILE,
              "original_failure":old_failure, "preserved_coordinates":31,
              "preserved_forward_scalar_bits":sum(forward.values()), "preserved_gradient_scalar_bits":sum(backward.values()),
              "forward_bit_checks":forward, "gradient_bit_checks":backward,
              "original_failure_point_exact_reference_checks":comparisons,
              "same_parameter_forced_hit_global_score_checks":hit_checks,
              "kernel_api_attempts":4,"successful_kernel_returns":3,"autograd_calls":6,
              "neural_model_instantiations":0,"random_draws":0,"optimizer_updates":0,"media_files":0,
              "new_region_uniform_floating_error_certificate_claimed":False,
              "original_exact_reference_sha256":sha(reference),"original_capture_sha256":sha(capture),
              "relative_tolerances_fixed_before_execution":{"mass_and_log_mass":"2e-10","score_and_transport":"2e-9"}}
    with Path(output).open("x") as handle:
        json.dump(result,handle,indent=2,sort_keys=True,allow_nan=False)
        handle.write("\n")
    return result

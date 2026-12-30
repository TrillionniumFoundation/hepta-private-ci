"""Inspect only existing safe Tensor archives; no neural/implicit forward or backward."""
import io
import math
import numpy as np
import torch
from audit_common import GROUPS, INACTIVE, KINDS, STEPS, group


def load_tree(a, relative, expected=None):
    path = a.pin(relative, expected)
    value = torch.load(io.BytesIO(path.read_bytes()), map_location="cpu", weights_only=True)
    def convert(x):
        if type(x) is torch.Tensor:
            a.check("archive_tensor_cpu", x.device.type == "cpu" and not x.requires_grad)
            return x.detach().numpy().copy()
        if isinstance(x, dict):
            a.check("archive_string_keys", all(type(k) is str for k in x))
            return {k: convert(v) for k, v in x.items()}
        if type(x) in (tuple, list):
            return [convert(v) for v in x]
        if x is None or type(x) in (str, int, bool):
            return x
        raise ValueError("unexpected saved archive type")
    return convert(value)


def finite(a, name, value, shape=None):
    a.check("finite_tensor:" + name, isinstance(value, np.ndarray) and
            value.dtype == np.float64 and np.isfinite(value).all() and
            (shape is None or value.shape == shape))


def close_array(a, name, left, right, atol=2e-12, rtol=2e-10):
    a.check(name, left.shape == right.shape and np.isfinite(left).all() and
            np.isfinite(right).all() and np.all(np.abs(left-right) <= atol+rtol*np.abs(right)))


def norm2(value):
    return float(np.sum(value*value, dtype=np.float64))


def summary(a, name, value, row):
    finite(a, name, value)
    a.check("summary_shape_dtype:" + name, row["shape"] == list(value.shape) and
            row["dtype"] == "torch.float64" and row["finite"] is True)
    a.near("summary_squared_norm:" + name, norm2(value), row["squared_l2"])


def inspect_tensors(a, q):
    torch.set_num_threads(1); torch.set_num_interop_threads(1); torch.set_grad_enabled(False)
    a.check("reader_torch_version", str(torch.__version__) == "2.9.1+cpu")
    expected_names = set()
    outcomes = []
    for r in q["reports"]:
        kind, spec = r["kind"], KINDS[r["kind"]]
        def saved(label):
            name = kind+"."+label+".pt"
            expected_names.add(name)
            return load_tree(a, "results/private/"+name, q["private_tensor_files"][name])
        initial, restored = saved("INITIAL"), saved("RESTORED_STATE")
        original = load_tree(a, "private_inputs/"+kind+".pt")
        state = initial["model_state"]
        a.check("twenty_two_state_tensors:" + kind, len(state) == 22 and
                set(state) == set(restored["model_state"]) == set(original))
        for name, value in state.items():
            finite(a, kind+"."+name, value)
            a.check("original_fp32_cast_and_restore:" + kind+"."+name,
                    original[name].dtype == np.float32 and
                    np.array_equal(value, original[name].astype(np.float64)) and
                    np.array_equal(value, restored["model_state"][name]))
        schema = r["model"]["actual_state_dict_schema"]
        a.check("state_schema_names:" + kind, [x["name"] for x in schema] == sorted(state))
        for row in schema:
            a.check("state_schema:" + kind+"."+row["name"], row["shape"] == list(state[row["name"]].shape)
                    and row["active"] == (row["name"] not in INACTIVE))
        active = sorted(set(state)-INACTIVE)
        sizes = {g: sum(state[n].size for n in active if group(n) == g) for g in GROUPS}
        a.check("active_and_allocated_counts:" + kind,
                sum(v.size for v in state.values()) == spec["allocated"] and
                sum(sizes.values()) == spec["active"] and
                tuple(sizes[g] for g in GROUPS) == spec["groups"] and sizes == r["model"]["group_counts"])
        source, target = initial["input"], initial["target"]
        finite(a, kind+".input", source, spec["shape"])
        a.check("detached_target_values:" + kind, np.array_equal(source, target))
        if kind == "image":
            raw = a.pin("private_inputs/image.batch.u8").read_bytes()
            data = np.frombuffer(raw, dtype=np.uint8).reshape(spec["shape"]).astype(np.float32)/np.float32(255)
            mask = np.ones(spec["shape"], dtype=bool)
            lengths = np.full(4, 784, dtype=np.int64)
            a.check("image_no_lengths", initial["lengths"] is None)
        else:
            raw = a.pin("private_inputs/speech.batch.s16le").read_bytes()
            data = np.frombuffer(raw, dtype="<i2").reshape(spec["shape"]).astype(np.float32)/np.float32(32768)
            lengths = initial["lengths"]
            a.check("actual_fixed_lengths", lengths.dtype == np.int64 and
                    lengths.tolist() == [3942,3249,3629,3028])
            mask = np.arange(4096)[None,:] < lengths[:,None]
        a.check("actual_prepared_normalization:" + kind, np.array_equal(source, data.astype(np.float64)))
        base, again = saved("base"), saved("restored")
        a.check("restored_archive_identity:" + kind,
                q["private_tensor_files"][kind+".base.pt"] == q["private_tensor_files"][kind+".restored.pt"])
        sides = {x["label"]:x["utility"] for x in r["fd_sides"]}
        forwards = [("base", base, r["utility"])]
        forwards += [(label, saved(label), value) for label, value in sides.items()]
        forwards += [("restored", again, r["utility"])]
        residuals = []
        for label, snapshot, utility in forwards:
            out = snapshot["output"]
            a.check("output_keys", set(out) == {"reconstruction","latent","encoded","states"})
            finite(a, kind+"."+label+".reconstruction", out["reconstruction"], spec["shape"])
            finite(a, kind+"."+label+".encoded", out["encoded"], (4,spec["tokens"],32))
            finite(a, kind+"."+label+".latent", out["latent"], (4,128))
            a.check("four_readout_states", len(out["states"]) == 4)
            for si, value in enumerate(out["states"]):
                finite(a, kind+"."+label+".state"+str(si), value, (4,32))
            a.check("latent_is_actual_states", np.array_equal(out["latent"], np.concatenate(out["states"], axis=-1)))
            squared = ((out["reconstruction"]-target)**2)*mask
            loss = squared.reshape(4,-1).sum(axis=1)/lengths
            close_array(a, "recomputed_example_loss", snapshot["per_example_loss"], loss, 1e-18, 5e-12)
            y = -.25-spec["scale"]*snapshot["per_example_loss"]
            a.check("exact_saved_continuation", np.array_equal(y, snapshot["continuation"]))
            a.check("continuation_domain", np.all((y >= (-1.25 if kind == "image" else -2.25)) & (y <= -.25)))
            mean = math.fsum(float(x) for x in y)/4
            variance = math.fsum((float(x)-mean)**2 for x in y)/4
            rhs = mean-.1*(math.sqrt(1+variance)-1)
            hvalue = 1.02*utility+.005*(float(np.logaddexp(utility,-utility))-math.log(2))
            residual = abs(hvalue-rhs); residuals.append(residual)
            a.check("saved_value_equation_diagnostic", math.isfinite(residual) and residual <= 2e-12)
        ad, chain = saved("AD_GRADIENTS"), saved("CHAIN_GRADIENTS")
        a.check("exact_active_gradient_names:" + kind, set(ad["parameters"]) == set(chain) == set(active))
        by_group = {g: dict(norm2=0., tensor_count=0, max_abs_diff=0., l2_diff=0.) for g in GROUPS}
        comparisons = {row["name"]: row for row in r["chain"]["tensors"]}
        a.check("chain_contract:" + kind, r["chain"]["atol"] == 2e-12 and r["chain"]["rtol"] == 2e-10
                and len(comparisons) == len(r["chain"]["tensors"]) == 18 and r["chain"]["passed"])
        for name in active:
            left, right = ad["parameters"][name], chain[name]
            finite(a, "gradient:"+name, left, state[name].shape)
            finite(a, "chain:"+name, right, state[name].shape)
            a.check("reported_gradient_present:"+name, r["parameter_gradients"]["tensors"][name]["present"] is True)
            summary(a, name, left, r["parameter_gradients"]["tensors"][name])
            close_array(a, "original_chain_gate:"+name, left, right)
            diff = left-right
            maximum = float(np.max(np.abs(diff)))
            l2 = maximum*math.sqrt(float(np.sum((diff/maximum)**2))) if maximum else 0.
            a.near("chain_max:"+name, maximum, comparisons[name]["max_absolute_error"])
            a.near("chain_l2:"+name, l2, comparisons[name]["l2_diff"])
            a.check("chain_original_pass:"+name, comparisons[name]["passed"] is True)
            acc = by_group[group(name)]
            acc["norm2"] += norm2(left); acc["tensor_count"] += 1
            acc["max_abs_diff"] = max(acc["max_abs_diff"], maximum)
            acc["l2_diff"] = math.hypot(acc["l2_diff"], l2)
        for g, actual in by_group.items():
            a.check("nonzero_group:"+kind+g, actual["norm2"] > 0)
            a.near("group_gradient_norm:"+kind+g, actual["norm2"], r["parameter_gradients"]["squared_l2_by_group"][g])
            recorded = r["chain"]["by_group"][g]
            a.check("group_count_and_finite:"+g, actual["tensor_count"] == recorded["tensor_count"]
                    and recorded["all_differences_finite"] is True)
            for key in ("max_abs_diff","l2_diff"):
                a.near("group_comparison:"+kind+g+key, actual[key], recorded[key])
        expected_paths = {"input","reconstruction","encoded","latent","continuation"} | {"state."+str(i) for i in range(4)}
        a.check("actual_path_names", set(ad["paths"]) == set(r["path_gradients"]) == expected_paths)
        for name, value in ad["paths"].items():
            a.check("path_present:"+name, r["path_gradients"][name]["present"] is True)
            summary(a, name, value, r["path_gradients"][name])
        y, utility = base["continuation"], r["utility"]
        a.check("base_continuation_report", np.array_equal(y, np.array(r["continuation"])))
        mean = math.fsum(float(x) for x in y)/4
        variance = math.fsum((float(x)-mean)**2 for x in y)/4
        alpha = .25*(1-.1*(y-mean)/math.sqrt(1+variance))/(1.02+.005*math.tanh(utility))
        close_array(a, "independent_continuation_derivative", ad["paths"]["continuation"], alpha)
        for key in ("expected","actual"):
            close_array(a, "recorded_alpha:"+key, np.array(r["continuation_derivative_formula"][key]), alpha)
        reshape = (4,)+(1,)*(len(spec["shape"])-1)
        derivative = (-2*spec["scale"]*alpha/lengths).reshape(reshape)*(base["output"]["reconstruction"]-target)*mask
        close_array(a, "independent_reconstruction_derivative", ad["paths"]["reconstruction"], derivative)
        if kind == "speech":
            a.check("actual_padding_gradient_zero", np.all(ad["paths"]["input"][~mask] == 0) and
                    np.all(ad["paths"]["reconstruction"][~mask] == 0))
        for name in ("input","reconstruction","encoded","latent"):
            a.check("nonzero_actual_path:"+kind+name, norm2(ad["paths"][name]) > 0)
        a.check("some_state_gradient_nonzero", sum(norm2(ad["paths"]["state."+str(i)]) for i in range(4)) > 0)
        directions = saved("DIRECTIONS")
        a.check("fixed_direction_metadata", directions["seeds"] == list(spec["seeds"])
                and set(directions["directions"]) == set(GROUPS))
        directional = []
        for gi, g in enumerate(GROUPS):
            vectors = directions["directions"][g]
            a.check("fixed_direction_parameter_set", set(vectors) == {n for n in active if group(n) == g})
            for name, value in vectors.items():
                finite(a, "direction:"+name, value, state[name].shape)
            a.near("saved_direction_unit_norm", sum(norm2(v) for v in vectors.values()), 1, 5e-13, 0)
            derivative = math.fsum(float(np.sum(ad["parameters"][name]*v)) for name,v in vectors.items())
            a.near("directional_gradient_dot_product", derivative, r["directions"][gi]["autodiff"])
            directional.append(dict(group=g, recomputed_dot_product=derivative,
                maximum_original_fd_error=max(row["absolute_error"] for row in r["directions"][gi]["steps"]),
                weak_flags=[row["weak_direction"] for row in r["directions"][gi]["steps"]]))
        outcomes.append(dict(kind=kind, groups=by_group, directions=directional,
            saved_outputs=14, max_independently_evaluated_equation_residual=max(residuals),
            checkpoint_restore_equal=True, saved_archives_inspected=19))
    a.check("all_and_only_thirty_eight_saved_archives", expected_names == set(q["private_tensor_files"]))
    a.report["saved_tensor_review"] = dict(modalities=outcomes, tensor_archives=38,
        audit_methods="NumPy/stdlib arithmetic on existing tensors; Torch weights_only deserialization only.",
        limits=["No new model forward, implicit root solve, backward, random direction generation or optimizer.",
                "Stored AD/explicit-chain tensors are compared; full neural Jacobians are not independently recomputed.",
                "Metadata and observed hooks support original execution provenance, not an independent neural replay.",
                "Arithmetic consistency diagnostics are not outward-rounded floating-point error proofs."])

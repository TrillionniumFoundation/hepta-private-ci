"""CPU-only qualification of unchanged v4 functions; never execute its main.

This file is a new qualification, not a retry of the unknown cloud experiment.
Only synthetic token paths and a finite frozen feature generator are used.
The original actual-tokenizer, Qwen, CUDA and complete tensor gate stay unrun.
"""
import argparse
import hashlib
import importlib.metadata
import itertools
import json
import math
import os
from pathlib import Path
import platform
import sys
import time
import traceback
import types


PRODUCTION_SHA = "64eaff1f0533b7dc303532b09c97e02d0c699006a4816277fd3c4ed9cc61c954"
MODULE_SHA = {
    "mask_fsa": "2300311d6a64447232172bbd58b1706008db8e850f554d98eaabf738a3751e05",
    "adapter": "878729b2963934abfd7985e5d211bbb5d8516bc9246342ca99de1d7680167e7e",
    "objectives": "214211eab76eff00c63c0c2ff01b10391a639ae2489ef7279ee81eb456df3130",
    "policy": "8247ba75fe111c6ff5cb12a476260aa686d930e98750869bf80d9e1832dcb979",
}
VOCAB, WIDTH, RANK = 12, 3, 4
COORDINATES = RANK * WIDTH + VOCAB * RANK
OPTIMIZER = {"weight_decay": 0, "learning_rate": .01,
             "betas": [.9, .999], "epsilon": 1e-8}
ATOL, RTOL, FD_STEP = 2e-6, 2e-5, 1e-5


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def production(path):
    raw = path.read_bytes()
    require(digest(raw) == PRODUCTION_SHA, "extracted production payload changed")
    payload = json.loads(raw)
    require(payload["source_commit"] == "918a6b0d6fa21008e44ad83b87f4c161dd3dad43",
            "original source commit changed")
    require(set(payload["modules"]) == set(MODULE_SHA), "production module set changed")
    loaded = {}
    for name, expected in MODULE_SHA.items():
        row = payload["modules"][name]
        source = row["source"].encode()
        require(digest(source) == row["sha256"] == expected and len(source) == row["bytes"],
                "original module bytes changed: " + name)
        require(name not in sys.modules, "refuse to replace an already imported module: " + name)
        module = types.ModuleType(name)
        module.__file__ = "frozen-v4/" + name + ".py"
        sys.modules[name] = module
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        loaded[name] = module
    return loaded


def compare(label, actual, reference, atol=ATOL, rtol=RTOL):
    require(len(actual) == len(reference), label + ": vector shape differs")
    require(all(math.isfinite(x) for x in actual + reference), label + ": nonfinite vector")
    errors = [abs(a-b) for a,b in zip(actual, reference)]
    ratios = [e/(atol+rtol*abs(b)) for e,b in zip(errors, reference)]
    require(max(ratios, default=0.) <= 1., label + ": tolerance exceeded")
    return {"label": label, "coordinates": len(actual), "maximum_absolute_error": max(errors, default=0.),
            "maximum_tolerance_ratio": max(ratios, default=0.), "absolute_tolerance": atol,
            "relative_tolerance": rtol, "actual": actual, "independent_reference": reference}


def parameter_vector(head):
    return head.A.detach().double().reshape(-1).tolist() + head.B.detach().double().reshape(-1).tolist()


def split_parameters(theta):
    require(len(theta) == COORDINATES, "wrong finite parameter shape")
    a = [theta[i*WIDTH:(i+1)*WIDTH] for i in range(RANK)]
    start = RANK*WIDTH
    b = [theta[start+i*RANK:start+(i+1)*RANK] for i in range(VOCAB)]
    return a,b


def constants(feature):
    """The production backbone is frozen; its observed features are constants."""
    return {"hidden": feature["hidden"].detach().double().reshape(-1).tolist(),
            "base": feature["base"].detach().double().tolist(),
            "ids": feature["indices"].detach().tolist(), "chosen": feature["chosen_index"]}


def reference_path(theta, features):
    """Independent scalar arithmetic, including every legal normalizer and EOS.

    No Torch/autograd or production objective/score implementation is used.
    This is the real-arithmetic finite head at the observed frozen constants;
    the comparison allows the declared float32 forward/backward roundoff.
    """
    a,b = split_parameters(theta)
    value, gradient = 0., [0.]*COORDINATES
    for feature in features:
        h, ids, chosen = feature["hidden"], feature["ids"], feature["chosen"]
        low = [math.fsum(a[r][k]*h[k] for k in range(WIDTH)) for r in range(RANK)]
        logits = [base + math.fsum(b[token][r]*low[r] for r in range(RANK))
                  for base,token in zip(feature["base"], ids)]
        offset = max(logits)
        masses = [math.exp(x-offset) for x in logits]
        total = math.fsum(masses)
        probabilities = [x/total for x in masses]
        value += logits[chosen]-offset-math.log(total)
        for j,token in enumerate(ids):
            score = float(j == chosen)-probabilities[j]
            for r in range(RANK):
                gradient[RANK*WIDTH+token*RANK+r] += score*low[r]
                for k in range(WIDTH):
                    gradient[r*WIDTH+k] += score*b[token][r]*h[k]
    return value,gradient


def finite_difference(function, theta):
    result = []
    for j in range(len(theta)):
        plus, minus = list(theta), list(theta)
        plus[j] += FD_STEP
        minus[j] -= FD_STEP
        result.append((function(plus)-function(minus))/(2*FD_STEP))
    return result


def verify(torch, modules, result, event):
    policy,objectives = modules["policy"],modules["objectives"]
    model,head,contexts = make_fixture(torch,modules)
    binding = FixtureBinding(contexts)
    frozen_identity = policy.frozen_parameter_digest(model)
    frozen_versions = policy.frozen_versions(model)
    require([n for n,p in model.named_parameters() if p.requires_grad] == ["lm_head.A","lm_head.B"],
            "trainable names differ")
    require(head.A.dtype == head.B.dtype == torch.float32 and head.base.weight.dtype == torch.float16,
            "declared CPU dtypes differ")
    initial,_,_ = feature_path(policy,model,head,binding,contexts[0],[4,5,9])
    require(all(torch.equal(head.legal_logits(f["hidden"],f["base"],f["indices"]).detach(),f["base"])
                for f in initial), "zero B did not preserve the base logits")
    initial_gradient = gradient(torch,-policy.teacher_path_logq(head,initial),head)
    require(all(x == 0 for x in initial_gradient[:RANK*WIDTH]), "A gradient must be zero at zero B")
    require(any(x != 0 for x in initial_gradient[RANK*WIDTH:]), "initial B gradient is dead")
    require(all(x == 0 for x in initial_gradient[RANK*WIDTH+11*RANK:]), "unadmitted vocabulary row acquired gradient")
    result["initialization"] = {"only_A_B_trainable": True, "base_logits_exactly_preserved": True,
        "A_initial_gradient_exactly_zero": True, "B_initial_gradient_nonzero": True,
        "unadmitted_row_gradient_zero": True, "frozen_parameter_identity": frozen_identity}
    event("initialization_checks_completed")

    # Nonzero B checks both sides of the low-rank product after initialization.
    with torch.no_grad():
        head.A.copy_(torch.tensor([[((r+1)*(k+2)%9-4)/16 for k in range(WIDTH)] for r in range(RANK)],dtype=torch.float32))
        head.B.copy_(torch.tensor([[((i+2)*(r+3)%7-3)/16 for r in range(RANK)] for i in range(VOCAB)],dtype=torch.float32))
    baseline = policy.state_cpu(head)
    theta = parameter_vector(head)
    cases = [(0,[4,5,9]),(1,[0,1,2,3,10]),(0,[6,7,9]),(1,[0,3,2,1,10])]
    case_features,case_scores,case_reference_gradients,case_rewards = [],[],[],[]
    fixed_rows = []
    targets = ["abcd","adcb"]
    for index,(context_index,path) in enumerate(cases):
        context = contexts[context_index]
        features,receipt,calls = feature_path(policy,model,head,binding,context,path)
        require(all(f["hidden"].dtype == torch.float16 and f["base"].dtype == torch.float32 for f in features),
                "frozen feature dtypes differ")
        raw = [constants(f) for f in features]
        value,reference = reference_path(theta,raw)
        score = policy.teacher_path_logq(head,features)
        actual = gradient(torch,score,head)
        fd = finite_difference(lambda x:reference_path(x,raw)[0],theta)
        text = binding.complete(context,path)
        fixed_rows.append({"case": index,"context": context_index,"ids": path,"raw_text": text,
            "receipt": receipt,"calls": calls,"frozen_constants": raw,
            "score": compare("fixed/score/"+str(index),[float(score.detach())],[value]),
            "gradient": compare("fixed/gradient/"+str(index),actual,reference),
            "reference_FD": compare("fixed/reference_FD/"+str(index),reference,fd,1e-8,1e-7),
            "final_EOS_score_included": True})
        case_features.append(features); case_scores.append(score)
        case_reference_gradients.append(reference)
        case_rewards.append(objectives.missing_accuracy(context.damaged,text,targets[context_index]))
    require(fixed_rows[0]["raw_text"] == fixed_rows[1]["raw_text"] == "abcd", "segmentation fixture differs")
    require(fixed_rows[2]["raw_text"] == fixed_rows[3]["raw_text"] == "adcb", "segmentation fixture differs")
    result["fixed_paths"] = fixed_rows
    order = [0,2,1,3,0,2,1,3]
    result["fixed_eight_path_surrogates"] = score_batch(torch,modules,head,
        [case_scores[i] for i in order],[case_reference_gradients[i] for i in order],
        [case_rewards[i] for i in order],"fixed_eight")
    event("fixed_path_gradient_checks_completed",paths=4,coordinates_per_path=COORDINATES)

    before_version = (head.A._version,head.B._version)
    sampled_rows,sampled_scores,sampled_gradients,sampled_rewards = [],[],[],[]
    for group in range(4):
        context = contexts[group % 2]
        for replicate in range(2):
            seed = 2026124900+group*2+replicate
            row,graph = policy.rollout(model,head,binding,context,seed,True)
            score,error = policy.committed_path_logq(graph)
            features,receipt,calls = feature_path(policy,model,head,binding,context,row["output_token_ids"])
            raw = [constants(f) for f in features]
            value,reference = reference_path(theta,raw)
            teacher = policy.teacher_path_logq(head,features)
            require(abs(float(score.detach()-teacher.detach())) <= 1e-12,
                    "same frozen prefix replay changed sampled log probability")
            sampled_rows.append({"row": row,"group": group,"replicate": replicate,
                "same_logits_error": error,"reconstruction": receipt,"calls": calls,
                "score": compare("sampled/score/"+str(seed),[float(score.detach())],[value]),
                "gradient": compare("sampled/gradient/"+str(seed),gradient(torch,score,head),reference)})
            sampled_scores.append(score); sampled_gradients.append(reference)
            sampled_rewards.append(objectives.missing_accuracy(context.damaged,row["raw_text"],targets[group%2]))
    require(len(sampled_scores) == 8 and before_version == (head.A._version,head.B._version),
            "parameters changed while the eight paths were collected")
    result["sampled_paths"] = sampled_rows
    result["sampled_eight_path_surrogates"] = score_batch(torch,modules,head,sampled_scores,sampled_gradients,
                                                        sampled_rewards,"sampled_eight")
    event("production_rollout_checks_completed",sampled_paths=8,parameters_constant=True)
    result["grouped_exact_expectation"] = grouped_expectation(torch,modules,model,head,theta)
    event("grouped_expectation_completed",joint_batches=4096)

    optimizer_rows = []
    for arm in ("ndu_self_normalized","ndu_unbiased_m"):
        policy.load_state(head,baseline)
        optimizer = policy.make_optimizer(head,OPTIMIZER)
        scores = [policy.teacher_path_logq(head,case_features[i]) for i in order]
        loss,receipt = objectives.risk_surrogate(scores,[.5]*8,arm)
        update = policy.update(head,optimizer,loss,1.)
        require(update["gradient_exactly_zero"] and update["parameters_unchanged"],
                "constant reward moved a fresh-Adam branch")
        optimizer_rows.append({"case": "constant_reward/"+arm,"objective_receipt":receipt,"update":update})
    for scale in (1.,100.):
        policy.load_state(head,baseline)
        optimizer = policy.make_optimizer(head,OPTIMIZER)
        loss = -torch.stack([policy.teacher_path_logq(head,f) for f in case_features]).mean()*scale
        raw_gradient = gradient(torch,loss,head)
        raw_norm = math.sqrt(math.fsum(g*g for g in raw_gradient))
        clip_coefficient = min(1.,1./(raw_norm+1e-6))
        # First-step Adam with empty moments; not an unbiased update claim.
        expected = [x-.01*(g*clip_coefficient)/(abs(g*clip_coefficient)+1e-8)
                    for x,g in zip(theta,raw_gradient)]
        update = policy.update(head,optimizer,loss,1.)
        require(not update["parameters_unchanged"], "nonconstant NLL did not update the adapter")
        if scale == 100.:
            require(update["clip_triggered"], "fixed large-gradient fixture did not exercise clipping")
        optimizer_rows.append({"case":"NLL_scale_"+str(scale),"update":update,
            "raw_gradient_l2_reference":raw_norm,
            "first_Adam_step":compare("optimizer/"+str(scale),parameter_vector(head),expected,2e-7,2e-6)})
    result["optimizer_checks"] = optimizer_rows
    require(policy.frozen_versions(model) == frozen_versions and policy.frozen_parameter_digest(model) == frozen_identity,
            "frozen parameter identity/version changed")
    require(all(p.grad is None for name,p in model.named_parameters() if name not in ("lm_head.A","lm_head.B")),
            "frozen model parameter acquired a gradient")
    require(not torch.cuda.is_initialized(), "CPU qualification initialized CUDA")
    result["frozen_parameter_identity_after"] = policy.frozen_parameter_digest(model)
    result["synthetic_backbone_forward_calls"] = len(model.model.calls)
    result["synthetic_optimizer_step_calls"] = len(optimizer_rows)
    result["all_model_parameters_on_CPU"] = all(p.device.type == "cpu" for p in model.parameters())
    event("optimizer_and_frozen_parameter_checks_completed")


def gradient(torch, loss, head):
    values = torch.autograd.grad(loss, (head.A, head.B), retain_graph=True, allow_unused=False)
    return values[0].detach().double().reshape(-1).tolist()+values[1].detach().double().reshape(-1).tolist()


def make_fixture(torch, modules):
    """A deterministic finite frozen generator, NOT a Qwen implementation."""
    nn = torch.nn

    class FrozenFiniteFeatures(nn.Module):
        def __init__(self):
            super().__init__()
            weights = [[(((i+1)*(j+2)) % 13-6)/32 for j in range(WIDTH)] for i in range(VOCAB)]
            self.embedding = nn.Parameter(torch.tensor(weights, dtype=torch.float16))
            self.calls = []

        def forward(self, input_ids, attention_mask, past_key_values, use_cache, return_dict):
            require(not torch.is_grad_enabled(), "frozen feature call retained a gradient graph")
            require(input_ids.ndim == 2 and input_ids.shape[0] == 1, "fixture is unbatched")
            require(use_cache and return_dict, "incremental call flags differ")
            incoming = tuple(input_ids[0].tolist())
            previous = () if past_key_values is None else past_key_values
            require(isinstance(previous, tuple), "fixture cache must contain committed prefix IDs")
            require(not previous or len(incoming) == 1, "incremental call must receive one token")
            prefix = previous+incoming
            require(tuple(attention_mask.shape) == (1,len(prefix)) and bool((attention_mask == 1).all()),
                    "full token-prefix attention length differs; no padding exists in this fixture")
            hidden = torch.zeros(WIDTH, dtype=torch.float16)
            all_hidden = []
            for token in prefix:
                hidden = hidden*.5+self.embedding[token]
                all_hidden.append(hidden)
            self.calls.append({"input_ids": list(incoming), "cached_prefix_ids": list(previous),
                               "attention_length": len(prefix), "gradient_enabled": False})
            result = torch.stack(all_hidden[-len(incoming):]).unsqueeze(0)
            return types.SimpleNamespace(last_hidden_state=result, past_key_values=prefix)

    class FiniteModel(nn.Module):
        def __init__(self):
            super().__init__()
            self.model = FrozenFiniteFeatures()
            self.lm_head = nn.Linear(WIDTH, VOCAB, bias=False, dtype=torch.float16)
            with torch.no_grad():
                self.lm_head.weight.copy_(torch.tensor(
                    [[(((i+2)*(j+3)) % 11-5)/16 for j in range(WIDTH)] for i in range(VOCAB)],
                    dtype=torch.float16))

        def get_output_embeddings(self):
            return self.lm_head

        def set_output_embeddings(self, head):
            self.lm_head = head

    model = FiniteModel().cpu()
    policy = modules["policy"]
    head = policy.install_head(model, 4, 2026124800, .02)
    fsa = modules["mask_fsa"]
    table = fsa.TokenBytes({0:b"a",1:b"b",2:b"c",3:b"d",4:b"ab",5:b"cd",6:b"ad",7:b"cb",8:b"zz"})
    contexts = [policy.PreparedContext(i, "train", "a_c_", prompt,
                digest(("synthetic_prompt_"+str(i)).encode()), fsa.MaskFSA("a_c_", table, (9,10)))
                for i,prompt in enumerate(((0,2),(1,3,0)))]
    return model,head,contexts


class FixtureBinding:
    """Explicit synthetic tokenization; does not impersonate admitted Qwen data."""
    def __init__(self, contexts):
        self.contexts = {c.packet_index:c for c in contexts}
        self.path = None

    def complete(self, context, ids):
        require(self.contexts[context.packet_index] is context, "unbound synthetic context")
        return context.machine.complete(ids)

    def canonical_tokens(self, context, target):
        require(self.path is not None, "synthetic canonical path was not fixed")
        require(self.complete(context, self.path) == target, "synthetic path target differs")
        return list(self.path)


def feature_path(policy, model, head, binding, context, path):
    binding.path = list(path)
    target = binding.complete(context, path)
    start = len(model.model.calls)
    features,receipt = policy.canonical_features(model, head, binding, context, target)
    calls = model.model.calls[start:]
    require(len(calls) == len(path), "one forward per predicted token, including EOS, is required")
    require(calls[0]["input_ids"] == list(context.prompt_ids), "initial prompt feed differs")
    require([c["input_ids"] for c in calls[1:]] == [[x] for x in path[:-1]],
            "incremental reconstruction lost/duplicated a token or fed final EOS")
    require([c["attention_length"] for c in calls] == list(range(len(context.prompt_ids),len(context.prompt_ids)+len(path))),
            "token attention position was replaced by byte position")
    require(all(not f["hidden"].requires_grad and not f["base"].requires_grad for f in features),
            "frozen constants have a gradient graph")
    return features,receipt,calls


def reference_coefficients(rewards, arm):
    weights = [math.exp(-2*r) for r in rewards]
    if len(set(rewards)) == 1:
        return [0.]*8
    if arm == "ndu_self_normalized":
        total = math.fsum(weights)
        return [(w/total-1/8)/2 for w in weights]
    # Independently expand the leave-one-out baseline; no extra /rho.
    return [(weights[i]-(math.fsum(weights)-weights[i])/7)/8 for i in range(8)]


def score_batch(torch, modules, head, scores, reference_gradients, rewards, label):
    require(len(scores) == len(rewards) == len(reference_gradients) == 8, "exactly eight paths required")
    rows = []
    for arm in ("ndu_self_normalized","ndu_unbiased_m"):
        loss,receipt = modules["objectives"].risk_surrogate(scores, rewards, arm)
        coefficients = reference_coefficients(rewards, arm)
        reference = [math.fsum(coefficients[i]*reference_gradients[i][j] for i in range(8))
                     for j in range(COORDINATES)]
        rows.append({"arm": arm, "receipt": receipt, "rewards": rewards,
                     "independent_coefficients": coefficients,
                     "gradient": compare(label+"/"+arm, gradient(torch,loss,head), reference)})
    return rows


def grouped_expectation(torch, modules, model, head, theta):
    """4096 joint samples of four independent (context, path, path) groups.

    Batch probabilities are detached numerical weights. Differentiating those
    weights again would not give the expectation of the score estimator.
    M is compared to a separate derivative of the exact finite M objective.
    """
    policy,fsa = modules["policy"],modules["mask_fsa"]
    table = fsa.TokenBytes({1:b"b",3:b"d"})
    contexts = [policy.PreparedContext(i,"train","_",prompt,"finite-grouped-prompt",
                fsa.MaskFSA("_",table,(9,))) for i,prompt in enumerate(((0,2),(1,3,0)))]
    binding = FixtureBinding(contexts)
    scores,constants_by_path,reference_values,reference_gradients = [],[],[],[]
    for context in contexts:
        for token in (1,3):
            features,_,_ = feature_path(policy,model,head,binding,context,[token,9])
            raw = [constants(f) for f in features]
            value,reference = reference_path(theta,raw)
            scores.append(policy.teacher_path_logq(head,features))
            constants_by_path.append(raw)
            reference_values.append(value); reference_gradients.append(reference)
    probabilities = [math.exp(float(s.detach())) for s in scores]
    require(max(abs(math.fsum(probabilities[i:i+2])-1) for i in (0,2)) < 1e-12,
            "two-outcome context support does not normalize")
    compare("grouped/forward_probabilities",probabilities,[math.exp(x) for x in reference_values])
    rewards_by_path = [0.,1.,.25,.75]
    options = [(context,a,b) for context in (0,1) for a in (0,1) for b in (0,1)]
    losses = {arm:[] for arm in ("ndu_self_normalized","ndu_unbiased_m")}
    aggregate_coefficients = {arm:[0.]*4 for arm in losses}
    total_probability, count = 0.,0
    for groups in itertools.product(options,repeat=4):
        probability,indices = 1.,[]
        for context,a,b in groups:
            indices.extend((2*context+a,2*context+b))
            probability *= .5*probabilities[2*context+a]*probabilities[2*context+b]
        batch_scores = [scores[i] for i in indices]
        batch_rewards = [rewards_by_path[i] for i in indices]
        for arm in losses:
            loss,_ = modules["objectives"].risk_surrogate(batch_scores,batch_rewards,arm)
            losses[arm].append(loss*probability)
            for index,coefficient in zip(indices,reference_coefficients(batch_rewards,arm)):
                aggregate_coefficients[arm][index] += probability*coefficient
        total_probability += probability
        count += 1
    require(count == 4096 and abs(total_probability-1.) < 2e-12,
            "grouped enumeration is incomplete")

    def exact_m(parameters):
        return math.fsum(.5*math.exp(reference_path(parameters,raw)[0]-2*reward)
                         for raw,reward in zip(constants_by_path,rewards_by_path))

    m = exact_m(theta)
    direct_gradient = [math.fsum(.5*math.exp(reference_values[i]-2*rewards_by_path[i])*
                                  reference_gradients[i][j] for i in range(4))
                       for j in range(COORDINATES)]
    fd = finite_difference(exact_m,theta)
    result = {"contexts": 2, "independent_groups": 4, "paths_per_shared_context": 2,
              "joint_batches": count, "batch_mass": total_probability,
              "path_probabilities": probabilities, "path_rewards": rewards_by_path,
              "M": m, "exact_M_gradient_fd": compare("grouped/M/reference_FD",direct_gradient,fd,1e-8,1e-7),
              "probability_weights_detached": True, "arms": {}}
    for arm in losses:
        actual = gradient(torch,torch.stack(losses[arm]).sum(),head)
        reference = [math.fsum(aggregate_coefficients[arm][i]*reference_gradients[i][j] for i in range(4))
                     for j in range(COORDINATES)]
        row = {"expected_score_gradient": compare("grouped/"+arm,actual,reference)}
        if arm == "ndu_unbiased_m":
            row["direct_M_gradient"] = compare("grouped/M/autograd_vs_target",actual,direct_gradient)
        else:
            ce_loss_gradient = [g/(2*m) for g in direct_gradient]
            row["finite_batch_bias_vs_logM_over_rho"] = [a-b for a,b in zip(actual,ce_loss_gradient)]
            row["maximum_absolute_finite_batch_bias"] = max(abs(a-b) for a,b in zip(actual,ce_loss_gradient))
            row["finite_batch_SN_not_assumed_unbiased"] = True
        result["arms"][arm] = row
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--production", type=Path, default=Path(__file__).with_name("PRODUCTION_MODULES.json"))
    parser.add_argument("--protocol", type=Path, default=Path(__file__).with_name("PROTOCOL.json"))
    parser.add_argument("--expected-torch-version", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(not args.output.exists(), "refuse to overwrite a result")
    journal_path = args.output.with_suffix(args.output.suffix+".events.jsonl")
    require(not journal_path.exists(), "refuse to overwrite an event journal")
    started = time.perf_counter()
    result = {"schema":"hepta.ndu.v4.cpu-autograd-qualification.v1", "passed":False,
        "source_sha256":digest(Path(__file__).read_bytes()),
        "protocol_sha256":digest(args.protocol.read_bytes()),
        "production_payload_sha256":digest(args.production.read_bytes()),
        "original_cloud_experiment_replayed":False, "original_complete_tensor_gate_passed":False,
        "actual_public_Qwen_weights_loaded":False,"actual_tokenizer_admission_performed":False,
        "T4_CUDA_qualification":False,"synthetic_only":True,
        "limitations":["Finite frozen feature generator is not a Transformer/Qwen cache implementation",
                       "CPU half/float/double execution is not the pinned T4 CUDA backend",
                       "No original train/eval labels, public model weights or original main are used",
                       "Finite functional autograd correctness is not neural training effectiveness or convergence"]}
    with journal_path.open("x",encoding="utf-8") as journal:
        def event(kind, **facts):
            row = {"event":kind,"elapsed_seconds":time.perf_counter()-started,**facts}
            line = json.dumps(row,sort_keys=True)
            journal.write(line+"\n"); journal.flush(); os.fsync(journal.fileno())
            print(line,flush=True)
        try:
            protocol = json.loads(args.protocol.read_text())
            require(protocol["production_payload_sha256"] == PRODUCTION_SHA, "protocol production binding differs")
            require(args.expected_torch_version in ("2.14.1","2.14.1+cpu"), "unexpected CPU version binding")
            os.environ["CUDA_VISIBLE_DEVICES"] = ""
            import torch
            require(str(torch.__version__) == args.expected_torch_version, "installed Torch differs from the retained binding")
            require(torch.version.cuda is None, "require CPU build, not a CUDA build masked as CPU")
            torch.set_num_threads(1)
            torch.set_num_interop_threads(1)
            torch.use_deterministic_algorithms(True)
            result["environment"] = {"python":sys.version,"executable":sys.executable,
                "platform":platform.platform(),"torch":str(torch.__version__),
                "torch_metadata":importlib.metadata.version("torch"),
                "numpy_metadata":importlib.metadata.version("numpy"),
                "torch_cuda":torch.version.cuda,"device":"cpu","threads":torch.get_num_threads(),
                "backbone_dtype":"float16","adapter_dtype":"float32","normalizer_dtype":"float64"}
            require(result["environment"]["numpy_metadata"] == "2.4.6", "fixed NumPy dependency differs")
            modules = production(args.production)
            result["production_module_sha256"] = MODULE_SHA
            event("production_functions_loaded",torch=str(torch.__version__),device="cpu")
            verify(torch,modules,result,event)
            result["passed"] = True
            event("qualification_completed")
        except BaseException as exc:
            result["error"] = {"class":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
            event("qualification_failed",error_class=type(exc).__name__,message=str(exc))
        finally:
            result["elapsed_seconds"] = time.perf_counter()-started
            result["event_journal_sha256"] = digest(journal_path.read_bytes())
            raw = (json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
            with args.output.open("xb") as output:
                output.write(raw); output.flush(); os.fsync(output.fileno())
            print(json.dumps({"passed":result["passed"],"result_bytes":len(raw),
                "result_sha256":digest(raw),"elapsed_seconds":result["elapsed_seconds"]}),flush=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

"""Finite forward tangents for the saved F32-primal/F64-adjoint policy lift.

No model forward or reverse pass is called here. Only the first nontext heads,
their codec-aligned feedback, canonical flow, and policy affect the nine actors
when adapter and text-head updates are exactly zero. Raw K is a represented F64
proposal matrix. It is not a certificate of a hard F32 or codec derivative.
"""
import math
import torch
import neural_media_model as media
import joint_ndu_bundle as joint

P, COLUMNS, CONTEXTS = 827123, 48, 8
FIRST = tuple(4+9*n for n in range(8))
PROTECTED = ("adapter_w", "adapter_b", "head0_w", "head0_b")
PARAMETER_NAMES = tuple(name for name, _ in media.SHAPES)


def finite(value, shape, label):
    joint.finite(value, torch.float64, shape, label)


def detach64(value):
    result = value.detach().double().clone()
    joint.need(not result.requires_grad, "constant tangent trace")
    return result


class PolicyTangentCollector:
    def __init__(self, check):
        self.check = check
        self.snapshots = []
        self.weights = None
        self.matrix = torch.zeros((8, 9, 5, 48), dtype=torch.float64, device="cpu")
        self.next_column = 0
        self.source_records = []
        self.offsets = {}
        offset = 0
        for name, shape in media.SHAPES:
            count = math.prod(shape)
            self.offsets[name] = (offset, offset+count, shape)
            offset += count
        joint.need(offset == P and len(self.offsets) == 16, "same complete parameter layout")

    def capture(self, bundle, anchor):
        self.check()
        context = len(self.snapshots)
        joint.need(context < CONTEXTS and bundle.context == anchor["context"] == context
                   and bundle.purpose == "quality" and bundle.vjp_calls == 0,
                   "one capture from each already charged quality graph")
        joint.need(bundle.report["canonical_actor_and_state_tensor_reuse"] is True
                   and bundle.report["extra_reference_model_forwards"] == 0,
                   "same complete canonical public graph")
        trace = bundle.trace
        canonical = dict(trace["canonical_nodes"])
        joint.need(set(canonical) == set(range(9)) and canonical[0] == 0
                   and all(canonical[k] == k for k in canonical.values()),
                   "actual admitted canonical map, not guessed actor classes")
        common = {name:detach64(bundle.adjoint_owner.original[name])
                  for name in ("flow1_w", "flow2_w", "policy_w")}
        if self.weights is None:
            self.weights = common
        else:
            joint.need(all(joint.words(common[name]) == joint.words(self.weights[name])
                           for name in common), "same shared theta in all contexts")
        first = {}
        for branch in range(2, 8):
            mode, index = branch//2, FIRST[branch]
            private = detach64(trace["linear"][("head:"+str(index), "head"+str(mode))][0])
            raw = detach64(trace["raw_heads"][index])
            finite(private, (16,), "saved first-head private input")
            finite(raw, (media.DIMENSIONS[mode],), "saved first-head tanh output")
            first[branch] = dict(mode=mode, private=private, slope=1-raw*raw)
        flows, actors = {}, {}
        for node in sorted(set(canonical.values())):
            self.check()
            if node != 0:
                branch = node-1
                x = detach64(trace["linear"][("advance:"+str(branch), "flow1")][0])
                mid = detach64(trace["linear"][("advance:"+str(branch), "flow2")][0])
                out = detach64(trace["states"][node])
                finite(x, (44,), "saved flow1 input")
                finite(mid, (32,), "saved flow1 tanh output")
                finite(out, (16,), "saved flow2 tanh output")
                flows[node] = dict(x=x, mid=mid, slope1=1-mid*mid, slope2=1-out*out)
            x = detach64(trace["linear"][("actor:"+str(node), "policy")][0])
            raw = detach64(trace["physical_policy"][node])
            saved_z, saved_p, saved_slope = bundle.adjoint_owner.policy_cache[node]
            slope = detach64(saved_slope)
            finite(x, (22,), "saved policy affine input")
            finite(raw, (5,), "saved raw F32 policy carried exactly in F64")
            finite(slope, (5,), "declared saved native F64 policy slope")
            joint.need(joint.words(raw.float()) == saved_p and bool((raw > 0).all()),
                       "raw policy cache and complete forward agree")
            total = raw.sum()
            pairs = tuple((i, j, (raw[i]*raw[j]/total).detach())
                          for i in range(5) for j in range(i+1, 5))
            actors[node] = dict(x=x, raw=raw, slope=slope, pairs=pairs)
        groups = [tuple(group) for group in anchor["classes"]]
        rho = [tuple(float(joint.fraction(value)) for value in group) for group in trace["rho_groups"]]
        joint.need(len(groups) == len(rho) and sorted(n for group in groups for n in group) == list(range(8)),
                   "all actual canonical child members and fixed conditional mixing")
        for group in groups:
            joint.need(all(canonical[n+1] == group[0]+1 for n in group), "shared state representatives")
        snapshot = dict(context=context, canonical=canonical, first=first, flows=flows,
                        actors=actors, groups=groups, rho=rho)
        self.snapshots.append(snapshot)
        self.source_records.append(dict(context=context, seed_sha256=bundle.seed_sha256,
            references_sha256=bundle.references_sha256, canonical_nodes={str(k):v for k,v in canonical.items()},
            forward_blobs=list(bundle.report["forward_blobs"]),
            policy_primal_records=list(bundle.report["adjoint_precision"]["policy_primal_records"]),
            no_extra_neural_forward=True, no_extra_VJP=True))
        self.check()

    def _direction_blocks(self, basis):
        finite(basis, (P,), "same complete represented F64 basis column")
        blocks = {name:basis[left:right].reshape(shape)
                  for name, (left,right,shape) in self.offsets.items()}
        joint.need(all(bool((blocks[name] == 0).all()) for name in PROTECTED),
                   "initial adapter and complete text-head tangent are exactly protected")
        return blocks

    def _one_context(self, snapshot, blocks):
        self.check()
        soft = {0:torch.zeros(16,dtype=torch.float64),
                1:torch.zeros(16,dtype=torch.float64)}
        for branch in range(2, 8):
            item = snapshot["first"][branch]
            mode = item["mode"]
            delta_raw = (torch.mv(blocks[f"head{mode}_w"],item["private"])
                         + blocks[f"head{mode}_b"])*item["slope"]
            if mode == 2:
                delta_raw = delta_raw*(32767/32768)
            count = delta_raw.numel()
            means = [delta_raw[count*k//15:count*(k+1)//15].mean() for k in range(15)]
            soft[branch] = torch.stack(means+[delta_raw.new_zeros(())])
            finite(soft[branch],(16,),"full aligned first-feedback tangent")
        states = {0:torch.zeros(16,dtype=torch.float64)}
        for members, rho in zip(snapshot["groups"],snapshot["rho"]):
            self.check()
            observation = soft[members[0]]*rho[0]
            for member, weight in zip(members[1:],rho[1:]):
                observation = observation+soft[member]*weight
            node = members[0]+1
            flow = snapshot["flows"][node]
            delta1 = (torch.mv(blocks["flow1_w"],flow["x"])+blocks["flow1_b"]
                      +torch.mv(self.weights["flow1_w"][:,21:37],observation))
            mid = delta1*flow["slope1"]
            delta2 = (torch.mv(blocks["flow2_w"],flow["mid"])+blocks["flow2_b"]
                      +torch.mv(self.weights["flow2_w"],mid))
            state = delta2*flow["slope2"]
            finite(state,(16,),"complete canonical state tangent")
            for member in members:
                states[member+1] = state
        raw_tangents = {}
        for node in sorted(snapshot["actors"]):
            actor = snapshot["actors"][node]
            delta_z = (torch.mv(blocks["policy_w"],actor["x"])+blocks["policy_b"]
                       +torch.mv(self.weights["policy_w"][:,:16],states[node]))
            logit = actor["slope"]*delta_z
            values = [logit.new_zeros(()) for _ in range(5)]
            for i,j,coefficient in actor["pairs"]:
                term = coefficient*(logit[i]-logit[j])
                values[i] = values[i]+term
                values[j] = values[j]-term
            raw_tangents[node] = torch.stack(values)
            finite(raw_tangents[node],(5,),"same declared raw J-star policy tangent")
        result = torch.stack([raw_tangents[snapshot["canonical"][node]] for node in range(9)])
        finite(result,(9,5),"all physical actor tangents with canonical reuse")
        return result

    def consume_basis(self, ordinal, basis):
        self.check()
        joint.need(len(self.snapshots) == 8 and ordinal == self.next_column < 48,
                   "all contexts captured; each fresh basis is consumed exactly once")
        blocks = self._direction_blocks(basis)
        for context, snapshot in enumerate(self.snapshots):
            self.matrix[context,:,:,ordinal] = self._one_context(snapshot,blocks)
        self.next_column += 1
        self.check()

    def finish(self):
        self.check()
        joint.need(len(self.snapshots) == 8 and self.next_column == 48, "fixed 48-column menu complete")
        finite(self.matrix,(8,9,5,48),"all 17280 represented raw-policy contractions")
        rows = []
        for context, snapshot in enumerate(self.snapshots):
            for node in range(9):
                canonical = snapshot["canonical"][node]
                raw = snapshot["actors"][canonical]["raw"].float()
                rows.append(dict(context=context,node=node,legal=list(range(5)),
                    public_class=f"context:{context}/canonical:{canonical}",
                    raw_f32_hex=joint.words(raw).hex(),
                    raw_tangent_f64_words=[
                        [joint.words(self.matrix[context,node,action,column]).hex()
                         for column in range(48)] for action in range(5)]))
        return dict(schema="same-fresh-basis-raw-policy-forward-tangent.v1",nodes=rows,
            source_records=self.source_records, represented_f64_words=17280,
            new_neural_forward_calls=0,new_native_VJP_calls=0,
            first_nontext_head_tangents=8*6*48,canonical_feedback_and_state_paths_preserved=True,
            protected_initial_and_text_tangent_zero=True,
            formal_policy_J="diag(w)-w*w.T/sum(w); slope captured by pinned native lift",
            independent_native_JwB_validation_performed=False,
            actual_F32_cell_certificate=False)

"""Learned-only full graph; original Actor feature and output word checks."""
from fractions import Fraction as F
from common import require, wire
from exact import augment

def actor_features(np, public, states, masks, actor, counts):
    hidden, parent, actions = [], [], []
    public_features = actor.predict.__func__.__globals__["public_features"]
    for state, mask in zip(states, masks, strict=True):
        prediction = actor.predict(public, state)
        representation = np.r_[public_features(public,state),
                               np.asarray(prediction["mass"]),
                               np.asarray(prediction["bank"])]
        layer = np.tanh(actor.network["w1"] @ representation + actor.network["b1"])
        out = actor.network["w2"] @ layer + actor.network["b2"]
        original = np.asarray([*prediction["q"][1:4],prediction["logit"]],dtype="<f8")
        require(np.array_equal(original.view("u8"),out.astype("<f8").view("u8")),
                "ACTOR_HEAD_WORD_IDENTITY")
        hidden.append(np.r_[layer,1.])
        parent.append(out)
        actions.append(int(np.argmax(np.where(mask,prediction["q"],-np.inf))))
        counts["full_original_Actor_predict_calls"] += 1
        counts["duplicated_Actor_head_reconstruction_calls"] += 1
        counts["Actor_head_words_checked"] += 4
    return (np.asarray(hidden,dtype="<f8"),np.asarray(parent,dtype="<f8"),
            np.asarray(actions,dtype="u1"))

def learned_world(np, public, interfaces, actor, counts):
    ctx = interfaces.ctx
    mapping = interfaces.planning["enumerate_states"](ctx,public,True,5461)
    states = sorted(mapping.values(),key=lambda s:s["tick"])
    indices = {wire(s).decode().rstrip("\n"):i for i,s in enumerate(states)}
    require(indices[wire(ctx.initial(public)).decode().rstrip("\n")] == 0, "FULL_GRAPH_ROOT")
    masks = [ctx.legal(public,s) for s in states]
    own = interfaces.planning["OwnTableLaw"](actor,ctx)
    oracle = ctx.Oracle(public,own,actor.artifact["confusion"])
    raw = interfaces.law_graph(ctx,public,states,indices,oracle)
    raw = {k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in raw.items()}
    law = interfaces.parse_law(raw,states,masks)
    posterior = [F(v) for v in raw["posterior"]]
    counts["learned_full_graphs"] += 1
    counts["full_physical_states"] += len(states)
    hidden,parent,actions = actor_features(np,public,states,masks,actor,counts)
    aug = augment(law,states,counts)
    return {"public":public,"states":states,"masks":masks,"raw_learned_law":raw},law,posterior,aug,hidden,parent,actions

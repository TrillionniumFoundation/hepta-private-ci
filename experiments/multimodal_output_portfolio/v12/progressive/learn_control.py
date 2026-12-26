"""Full-batch learning through the causal distribution of every delivered draft."""
import json
from copy import deepcopy
import io
import base64
from portable import load, DEFAULT
from online import ROOT, ROOT_NODE, train, torch, np, backup, evaluate, losses, qualities
from plan import CAP, TIERS, IDX, PROB, open_plans
from check_native import oracle
from torch import nn


def anchors():
    payload = json.loads(DEFAULT.read_text())
    with np.load(io.BytesIO(base64.b64decode(payload["arrays"])),allow_pickle=False) as a:
        return [a[f"anchors{m}"] for m in range(4)]


def kernel(g):
    # Each code has its own terminal losses, known from fitted anchors.
    y = anchors()
    rendered = list(g.decoder.tiers())
    price = np.stack([losses([t[l] for t in rendered], y) for l in range(3)])
    errors = price.diagonal(axis1=1,axis2=3).transpose(2,1,0)
    scale = np.log1p(1.e3*errors)
    levels = []
    for k in range(CAP+1):
        levels.append([node for node in g.graph if sum(map(sum,node))==k])
    assert levels[0]==[ROOT_NODE]
    steps = []
    for k,nodes in enumerate(levels):
        dest = torch.tensor([IDX[node[0]] for node in nodes])
        if k==CAP:
            steps.append((dest,))
            continue
        indices = {node:j for j,node in enumerate(levels[k+1])}
        nxt = np.zeros((len(nodes),4,2),dtype=np.int64)
        mass = np.zeros((len(nodes),4,2))
        features = np.zeros((64,len(nodes),21))
        for j,node in enumerate(nodes):
            f = np.zeros((64,4,5))
            f[:,:,:3] = scale
            f[:,:,3] = np.array(node[0])/2
            for m,p,a,b in g.graph[node]:
                f[:,m,4] = p
                nxt[j,m,:] = (indices[a],indices[b])
                mass[j,m,:] = (p,1-p)
            features[:,j,:20] = f.reshape(64,-1)
            features[:,j,20] = (CAP-k)/4
        steps.append((dest,torch.tensor(nxt).flatten(),torch.tensor(mass),
                      torch.tensor(features),len(indices)))
    return steps


def flow(actor, steps, deterministic=False):
    # Parallel forward probability propagation per proposed initial code.
    emitted = torch.zeros(64,len(TIERS),dtype=torch.float64)
    reach = torch.ones(64,1,dtype=torch.float64)
    for step in steps:
        if len(step)==1:
            emitted = emitted.index_add(1,step[0],reach)
            break
        dest,nxt,mass,features,nodes = step
        logits = actor(features)
        blocked = torch.cat([torch.zeros(len(dest),1,dtype=torch.bool),mass.sum(-1)==0],1)
        logits = logits.masked_fill(blocked,-torch.inf)
        pi = (nn.functional.one_hot(logits.argmax(-1),5).double() if deterministic
              else logits.softmax(-1))
        edges = reach[:,:,None]*pi
        emitted = emitted.index_add(1,dest,edges[:,:,0])
        path = (edges[:,:,1:,None]*mass).flatten(1)
        reach = torch.zeros(64,nodes,dtype=path.dtype).index_add(1,nxt,path)
    if not torch.allclose(emitted.sum(1),torch.ones(64,dtype=emitted.dtype),atol=1.e-12,rtol=0):
        raise ArithmeticError("lost probability mass")
    return emitted


def actor_for(seed):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(21,24),nn.Tanh(),nn.Linear(24,5)).double()


def movement(mod, previous):
    return float(sum((v.detach()-previous[n]).square().sum() for n,v in mod.state_dict().items()).sqrt())


def value(p, occupancy, cost, ids):
    # Cost axes are exit, proposed code, target. No target enters either actor.
    pm = (occupancy.T[:,:,None]*cost).sum(0)
    return (pm[:,ids].T*p).sum(1)


def fit(g, steps, batch, seed, tune):
    actor = actor_for(seed)
    net = deepcopy(g.network.net).eval()
    net.requires_grad_(tune)
    net.heads.requires_grad_(False)
    x,y,ids = batch
    # Use only the 60 observed training targets, with labels reindexed.
    unique,inv = ids.unique(sorted=True,return_inverse=True)
    row = torch.stack([torch.where(ids==c)[0][0] for c in unique])
    u,_,_ = qualities(list(g.decoder.tiers()),[v[row].double().numpy() for v in y])
    costs = torch.from_numpy(np.exp(-2*u))
    opt = torch.optim.Adam([dict(params=actor.parameters(),lr=.04),
                            dict(params=[p for p in net.parameters() if p.requires_grad],lr=.0006)])
    history = []
    init = deepcopy(actor.state_dict())
    old = deepcopy(net.state_dict())
    for it in range(101):
        logits = net(x,g.network.tables).double()
        prob = logits.softmax(1)
        occupancy = flow(actor,steps)
        moment = value(prob,occupancy,costs,inv)
        risk = moment.mean().log()/2
        loss = risk+.01*nn.functional.cross_entropy(logits,ids)
        if it%10==0:
            history.append([it,-risk.item(),loss.item()])
        if it==100:
            break
        opt.zero_grad(set_to_none=True)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(list(actor.parameters())+list(net.parameters()),1.,
                                     error_if_nonfinite=True)
        opt.step()
    assert movement(net.heads,g.network.net.heads.state_dict())==0
    return net,actor,dict(history=history,seed=seed,tune=tune,
                         actor_movement=movement(actor,init),encoder_movement=movement(net,old),
                         actor_hash=train.checksum(actor.state_dict().values()),
                         encoder_hash=train.checksum(net.state_dict().values()))


def test_set(group):
    x,y = train.dataset(2048,47492530+group,bool(group),"cpu")
    ids = y[0].reshape(-1,4,8).argmax(-1)[:,:3]@torch.tensor([16,4,1])
    return x,ids


@torch.no_grad()
def compare(g,net,actor,steps,seed,tests,equal,cost):
    output = {}
    for split,(x,ids) in tests.items():
        p = net(x,g.network.tables).double().softmax(1)
        code = p.argmax(1)
        r = dict(accuracy=int((code==ids).sum()),sampled_accuracy=float(p[torch.arange(len(ids)),ids].mean()))
        for name,occ in [("initial",flow(actor_for(seed),steps)),("equal",equal),
                         ("learned",flow(actor,steps)),("greedy_actor",flow(actor,steps,True))]:
            soft = value(p,occ,cost,ids)
            hard = value(nn.functional.one_hot(code,64).double(),occ,cost,ids)
            r[name] = dict(soft=-.5*float(soft.mean().log()),mode=-.5*float(hard.mean().log()))
        # Exact conditional solver holds the same initial code fixed.
        c = code.numpy()
        rows,_,_=backup(g.graph,g.moments(c,p.numpy()))
        terminal = cost.numpy()[:,c,ids.numpy()]
        optimal = evaluate(g.graph,terminal,lambda node:rows[node].argmax(0))
        r["bellman_mode"] = -.5*float(np.log(optimal.mean()))
        output[split] = r
    return output


def run():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    g = load(oracle)
    steps = kernel(g)
    equal = torch.tensor(open_plans()[2])[None,:].repeat(64,1)
    batch = train.make("train")
    rows = []
    fitted = []
    for seed in (11,23,37):
        for tune in (False,True):
            net,actor,trace = fit(g,steps,batch,seed,tune)
            print(seed,tune,trace["history"][-1],flush=True)
            fitted.append((net,actor,trace))
    # Only now instantiate test inputs and the independent evaluation dictionary.
    tests = {k:test_set(i) for i,k in enumerate(("seen","heldout"))}
    truth = [z.double().numpy() for z in train.dictionary("cpu")[1]]
    u,_,_ = qualities(list(g.decoder.tiers()),truth)
    cost = torch.tensor(np.exp(-2*u))
    for net,actor,trace in fitted:
        trace["results"] = compare(g,net,actor,steps,trace["seed"],tests,equal,cost)
        rows.append(trace)
        if trace["seed"]==11 and trace["tune"]:
            save = {key:v.detach().numpy() for key,v in actor.state_dict().items()}
            save.update({"net."+k:v.detach().numpy() for k,v in net.state_dict().items()
                         if not k.startswith("heads.")})
            f = io.BytesIO()
            np.savez_compressed(f,**save)
            (ROOT/"policy.json").write_text(json.dumps(dict(seed=11,
                npz=base64.b64encode(f.getvalue()).decode("ascii")))+"\n")
    return dict(steps=[len(x[0]) for x in steps],rows=rows)


if __name__=="__main__":
    (ROOT/"learning.json").write_text(json.dumps(run(),indent=2,allow_nan=False)+"\n")

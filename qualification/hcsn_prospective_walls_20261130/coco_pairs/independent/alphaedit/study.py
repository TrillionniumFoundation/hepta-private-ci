"""Apply and measure sequential native-readout edits on a sealed paired HCSN."""
import argparse
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
import torch
from scipy.linalg import qr
from model import Pair

POSITIONS = np.arange(8) * 31
KS = (1, 5, 10)
SEEDS = (17, 41, 73)
POLICIES = [('none', 0, False)] + [
    (mode, keep, history)
    for mode in ('paper', 'equality')
    for keep, history in [(0, True), (8, True), (24, True), (32, True), (8, False)]
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalize(raw):
    return torch.nn.functional.normalize(raw, dim=-1)


def label(policy):
    mode, keep, history = policy
    return mode if mode == 'none' else f'{mode}_{keep}' + ('' if history else '_no_history')


def load_inputs(seed, deployment):
    start = perf_counter()
    base = ROOT/'working'/f'price-{seed}'
    seal = json.loads((base/'seal.json').read_text())
    path = ROOT/'working/train_dev.npz'
    assert digest(path) == seal['binding']['prepared_train_dev']
    for f, h in seal['binding']['code'].items():
        assert digest(ROOT/f) == h
    assert digest(base/'selected.pt') == seal['selected_sha256']
    assert digest(ROOT/'source.json') == seal['binding']['source_sha256']
    with np.load(path) as data:
        ids = data['image_ids'][2048:]; owners = data['owners']
        cap_idx = np.flatnonzero(owners >= 2048)
        own = owners[cap_idx] - 2048
        assert len(ids) == 256 and own.max() == 255
        targets = np.array([np.flatnonzero(own == i)[0] for i in POSITIONS])
        cap_ids = data['caption_ids'][cap_idx]
        assert all(np.all(np.diff(cap_ids[own == i]) > 0) for i in range(256))
        images = torch.from_numpy(data['images'])
        tokens = torch.tensor(data['captions'][cap_idx[targets] if deployment else cap_idx], dtype=torch.long)
    model = Pair('price', json.loads((ROOT/'source.json').read_text())['vocab'], json.loads((ROOT/'quotes.json').read_text())).eval()
    state = torch.load(base/'selected.pt', map_location='cpu', weights_only=True)
    model.load_state_dict(state)
    loaded = perf_counter()
    bank = []
    handle = model.img.readout.register_forward_pre_hook(lambda _, args: bank.append(args[0].clone()))
    x = torch.cat([images[:2048], images[2048+POSITIONS]]) if deployment else images
    for block in x.split(64):
        model.img(block)
    handle.remove()
    text_vec = torch.cat([model.txt(block) for block in tokens.split(64)])
    keys = torch.cat(bank)
    train = keys[:2048].double().numpy()
    scale = float(np.median(np.linalg.norm(train,axis=1)))
    raw_dev = model.img.readout(keys[2048:])
    _, _, piv = qr(train.T, mode='economic', pivoting=True)
    return dict(model=model,state=state,seal=seal,ids=ids,own=own,targets=targets,cap_ids=cap_ids,
                images=images,keys=keys,train=train,base_raw=raw_dev.detach().clone(),text=text_vec,
                piv=piv[:32],scale=scale,load_s=loaded-start,bank_s=perf_counter()-loaded)


def basis(protected, width):
    if not len(protected):
        return np.eye(width), []
    _, sing, vh = np.linalg.svd(protected, full_matrices=True)
    return vh[np.count_nonzero(sing > 1.e-10*sing[0]):].T, sing.tolist()


def target_metrics(raw, target):
    rel = (torch.linalg.vector_norm(raw-target, dim=1)/torch.linalg.vector_norm(target, dim=1)).numpy()
    cosine = (normalize(raw)*normalize(target)).sum(1).numpy()
    return dict(relative_raw_l2=rel.tolist(),cosine=cosine.tolist(),
                writes=int(((rel<=1.e-4)&(cosine>=.99999)).sum()))


def solve_and_apply(context, policy, deployment):
    mode, keep, history = policy
    model, keys = context['model'], context['keys']
    readout = model.img.readout
    readout.weight.copy_(context['state']['img.readout.weight'])
    edit_keys = keys[2048:] if deployment else keys[2048+POSITIONS]
    original = context['base_raw'] if deployment else context['base_raw'][POSITIONS]
    target = torch.linalg.vector_norm(original,dim=1,keepdim=True) * (
        context['text'] if deployment else context['text'][context['targets']])
    s = context['scale']
    space, sing = basis(context['train'][context['piv'][:keep]]/s,32)
    cost = np.eye(space.shape[1])
    details = []
    after_each = []
    l2space = []
    start = perf_counter()
    for j, key in enumerate(edit_keys):
        z = space.T @ (key.double().numpy()/s)
        l2space.append(float(np.linalg.norm(z)))
        current = readout(key[None,:])[0]
        status = 'unchanged'
        if mode != 'none' and z.size:
            invz = np.linalg.solve(cost, z)
            leverage = float(z@invz)
            if mode == 'paper' or leverage>1.e-20:
                denom = 1.+leverage if mode=='paper' else leverage
                d = space @ invz / (s*denom)
                residual = (target[j]-current).double().numpy()
                readout.weight.copy_(readout.weight.double()+torch.from_numpy(residual[:,None]*d[None,:]))
                status = 'applied'
            else:
                status = 'infeasible'
        elif mode != 'none':
            status = 'full_span_blocked'
        if history:
            cost += np.outer(z,z)
        after_each.append(readout(key[None,:])[0].clone())
        details.append(status)
    elapsed = perf_counter()-start
    out = dict(step_status=details,projected_key_norm=l2space,
               protected_rank=32-space.shape[1],singular_values=sing,
               immediate=target_metrics(torch.stack(after_each),target),
               retained=target_metrics(readout(edit_keys),target),
               width=32,solve_apply_8_seconds=elapsed)
    return out, target, torch.stack(after_each)


def rank_one(query, positive):
    level = np.max(query[positive])
    hits = int(np.count_nonzero(query[positive] == level))
    greater = int(np.count_nonzero(query > level)); equal = int(np.count_nonzero(query == level))
    success = []
    for k in KS:
        draws = min(equal, max(0,k-greater))
        success.append(1. - math.comb(equal-hits, draws)/math.comb(equal, draws) if draws<=equal-hits else 1.)
    # Expected rank of first good result within tied block.
    return np.array(success), 1.+greater+(equal-hits)/(hits+1.)


def retrieval(image, text, own, targets, original, immediate):
    sims = image @ text.T
    base = original @ text.T
    top_changes = int(np.count_nonzero(np.argmax(sims,1)[OTHER] != np.argmax(base,1)[OTHER]))
    select,other_i,other_t,means,other_caption_cos = [],[],[],[],[]
    first_immediate = []
    rank, immediate_rank = [],[]
    for j, i in enumerate(POSITIONS):
        target = targets[j]
        single = np.arange(len(own)) == target
        hit, expected = rank_one(sims[i], single)
        select.append(hit);rank.append(expected)
        hit, expected = rank_one(immediate[j]@text.T, single)
        first_immediate.append(hit);immediate_rank.append(expected)
        rest = ~single
        other_i.append(rank_one(sims[i,rest], own[rest]==i)[0])
        other_c = np.flatnonzero((own==i)&rest)
        other_t.append(np.mean([rank_one(sims[:,c], np.arange(len(image))==i)[0] for c in other_c],0))
        means.append(float(sims[i,target]))
        other_caption_cos.append(float(np.mean(sims[i,other_c])))
    unchanged_i = np.stack([rank_one(sims[i],own==i)[0] for i in OTHER])
    unchanged_t = []
    for i in OTHER:
        unchanged_t.append(np.mean([rank_one(sims[:,c],np.arange(len(image))==i)[0] for c in np.flatnonzero(own==i)],0))
    return dict(target_recall=np.mean(select,0).tolist(),target_expected_ranks=rank,
                immediate_target_recall=np.mean(first_immediate,0).tolist(),immediate_expected_ranks=immediate_rank,
                other_captions_i2t=np.mean(other_i,0).tolist(),other_captions_t2i=np.mean(other_t,0).tolist(),
                other_captions_cos=np.mean(other_caption_cos),target_cos=np.mean(means),
                unedited_recall_i2t=unchanged_i.mean(0).tolist(),unedited_recall_t2i=np.mean(unchanged_t,0).tolist(),
                unedited_changed_top1=top_changes)


OTHER = np.setdiff1d(np.arange(256),POSITIONS)


def verify(context, k, target, immediate):
    t0 = perf_counter()
    model = context['model']; readout=model.img.readout
    w0=context['state']['img.readout.weight']; w=readout.weight
    base=context['base_raw']; bank=readout(context['keys'][2048:])
    replay=torch.cat([model.img(x) for x in context['images'][2048:].split(64)])
    replay_err=(replay-normalize(bank)).abs().max().item()
    assert replay_err<1.e-5
    same=[name for name,t in model.state_dict().items() if name!='img.readout.weight' and not torch.equal(t,context['state'][name])]
    assert not same, same
    img = replay.numpy()
    original=normalize(base).numpy()
    score=retrieval(img, context['text'].numpy(), context['own'], context['targets'], original, normalize(immediate).numpy())
    dist=np.linalg.norm(img[OTHER]-original[OTHER],axis=1)
    train=context['keys'][:2048]
    protect=context['piv'][:k]
    before=torch.nn.functional.linear(train,w0,readout.bias)
    after=readout(train)
    rel=(torch.linalg.vector_norm(after-before,dim=1)/torch.linalg.vector_norm(before,dim=1)).numpy()
    score.update(unedited_embedding_l2_mean=float(dist.mean()),unedited_embedding_l2_max=float(dist.max()),
                 unedited_embedding_l2_q95=float(np.quantile(dist,.95)),frozen_other_tensors=len(context['state'])-1,
                 pinned_train_relative_raw_change_max=float(np.max(rel[protect])) if len(protect) else None,
                 all_train_relative_raw_change_mean=float(np.mean(rel)), all_train_relative_raw_change_max=float(np.max(rel)),
                 weight_delta_fro=float(torch.linalg.norm(w-w0)),weight_relative_fro=float(torch.linalg.norm(w-w0)/torch.linalg.norm(w0)),
                 full_graph_replay_max_abs=replay_err,verify_gallery_seconds=perf_counter()-t0)
    return score


@torch.inference_mode()
def run(seed, deployed):
    c=load_inputs(seed,deployed)
    selected=c['targets']
    spectrum=np.linalg.svd(c['train'],compute_uv=False)
    print('loaded',seed,'edit-only' if deployed else 'full dev',flush=True)
    result=dict(seed=seed, selected_dev_positions=POSITIONS.tolist(),image_ids=c['ids'][POSITIONS].tolist(),
                target_caption_ids=c['cap_ids'][selected].tolist(),n_dev_captions=len(c['own']),bank_s=c['bank_s'],load_s=c['load_s'],
                base_training_checkpoint_sha=c['seal']['selected_sha256'],original_training_seal_sha=digest(ROOT/'working'/f'price-{seed}'/'seal.json'),
                original_cold_to_seal_s=c['seal']['cold_process_to_seal_seconds'],original_optimizer_s=c['seal']['optimizer_seconds'],
                original_trainable_parameters=c['seal']['trainable_parameters'],original_steps=c['seal']['steps'],selected_step=c['seal']['selected'],
                key_scale=c['scale'],selected_old_train_positions=c['piv'].tolist(),train_spectrum=spectrum.tolist(),
                train_rank_1e7=int((spectrum>spectrum[0]*1e-7).sum()),non_target_same_image_caption_counts=[int((c['own']==i).sum()-1) for i in POSITIONS],
                run_code_sha=digest(Path(__file__)),rows={})
    rows=[('paper',8,True)] if deployed else POLICIES
    weights={}
    for row in rows:
        result_row,target,immediate=solve_and_apply(c,row,deployed)
        if not deployed:
            result_row.update(verify(c,row[1],target,immediate))
        weights[label(row)]=c['model'].img.readout.weight.detach().cpu().numpy().copy()
        result['rows'][label(row)]=result_row
    name=f'{"deploy" if deployed else "study"}-{seed}'
    np.savez_compressed(HERE/(name+'-heads.npz'),**weights)
    result['heads_sha256']=digest(HERE/(name+'-heads.npz'))
    result['heads_bytes']=(HERE/(name+'-heads.npz')).stat().st_size
    if Path('/proc/self/stat').is_file():
        ticks=int(Path('/proc/self/stat').read_text().rsplit(')',1)[1].split()[19])
        result['cold_process_through_heads_saved_s']=time.clock_gettime(time.CLOCK_BOOTTIME)-ticks/os.sysconf('SC_CLK_TCK')
    (HERE/(name+'.json')).write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(name, 'finished',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('seed',type=int,choices=SEEDS)
    parser.add_argument('--deploy',action='store_true')
    args=parser.parse_args()
    torch.set_num_threads(1)
    run(args.seed,args.deploy)

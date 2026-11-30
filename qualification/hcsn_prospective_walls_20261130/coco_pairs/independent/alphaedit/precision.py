"""Backtrack only on native anchor error; separate algebraic and floating-point failures."""
import json
import numpy as np
import torch
from study import HERE, SEEDS, POSITIONS, OTHER, digest, load_inputs, normalize, rank_one, target_metrics


@torch.inference_mode()
def main():
    receipt=json.loads((HERE/'direction.json').read_text())
    archive=HERE/'direction-heads.npz'
    assert digest(archive)==receipt['heads_sha256']
    saved=np.load(archive);result=[];out_weights={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False);model=ctx['model'];layer=model.img.readout
        keys=ctx['keys'];wk=ctx['state']['img.readout.weight'];K=ctx['train'][ctx['piv']].T
        B=np.linalg.inv(K);W=wk.double().numpy();b=layer.bias.double().numpy();Y=W@K+b[:,None]
        text=ctx['text'].numpy();orig=normalize(ctx['base_raw']).numpy();osim=orig@text.T
        anchors=keys[ctx['piv']];orig_anchor=normalize(layer(anchors))
        for j,i in enumerate(POSITIONS):
            idx=2048+i;cap=ctx['targets'][j]
            target=ctx['base_raw'][i].norm()*ctx['text'][cap]
            key=keys[idx].double().numpy()
            A=Y*(B@key);r=target.double().numpy()-(W@key+b)
            raw_c,_,rank,sv=np.linalg.lstsq(A,r,rcond=1e-10)
            double_err=float(np.linalg.norm(A@raw_c-r)/np.linalg.norm(target.double().numpy()))
            signed=receipt['rows'][str(seed)]['rows'][j]
            assert signed['mode']=='one_unconstrained' and signed['indices']==[j]
            final=saved[f's{seed}_one_positive_{j}'].astype(np.float64)
            chosen=0.;anchor_error=0.
            for m in range(25):
                fraction=2.**(-m)
                layer.weight.copy_(torch.from_numpy(W+(final-W)*fraction))
                dist=float((normalize(layer(anchors))-orig_anchor).norm(dim=1).max())
                if dist<=1e-4:
                    chosen=fraction;anchor_error=dist;break
            if not chosen:layer.weight.copy_(wk)
            em=torch.cat([model.img(block) for block in ctx['images'][2048:].split(64)]).numpy()
            assert np.max(np.abs(em-normalize(layer(keys[2048:])).numpy()))<1e-5
            sims=em@text.T;single=np.arange(len(ctx['own']))==cap;remain=~single
            it=rank_one(sims[i],single)[0]
            oi=rank_one(sims[i,remain],ctx['own'][remain]==i)[0]
            ot=np.mean([rank_one(sims[:,n],np.arange(256)==i)[0] for n in np.flatnonzero((ctx['own']==i)&remain)],0)
            result.append(dict(seed=seed,position=int(i),fraction=chosen,native_anchor_max_l2=anchor_error,
                               signed_matrix_rank=int(rank),condition=float(sv[0]/sv[-1]),signed_double_relative_error=double_err,
                               signed_native_relative_error=signed['exact_writes']['relative_raw_l2'][0],
                               signed_reversed=int((1+raw_c<=0).sum()),target_recall=it.tolist(),other_i2t=oi.tolist(),other_t2i=ot.tolist(),
                               native_exact=target_metrics(layer(keys[idx:idx+1]),target[None,:]),
                               unedited_top1_changes=int(np.count_nonzero(np.argmax(sims[OTHER],1)!=np.argmax(osim[OTHER],1)))))
            out_weights[f's{seed}_p{i}']=layer.weight.numpy().copy()
    np.savez_compressed(HERE/'precision-heads.npz',**out_weights)
    (HERE/'precision.json').write_text(json.dumps({'rows':result,'heads_sha256':digest(HERE/'precision-heads.npz')},indent=2,allow_nan=False)+'\n')
    low=lambda f:min(map(f,result));high=lambda f:max(map(f,result));mean=lambda f:np.mean(list(map(f,result)))
    values=[('24 个自由符号单目标矩阵的数值秩',f"{low(lambda x:x['signed_matrix_rank'])}–{high(lambda x:x['signed_matrix_rank'])}"),
            ('矩阵条件数',f"{low(lambda x:x['condition']):.3g}–{high(lambda x:x['condition']):.3g}"),
            ('自由符号 float64 解相对目标残差',f"{low(lambda x:x['signed_double_relative_error']):.3g}–{high(lambda x:x['signed_double_relative_error']):.3g}"),
            ('自由符号解写入原生权重后相对残差',f"{low(lambda x:x['signed_native_relative_error']):.3g}–{high(lambda x:x['signed_native_relative_error']):.3g}"),
            ('自由符号解翻转原锚点数',f"{low(lambda x:x['signed_reversed'])}–{high(lambda x:x['signed_reversed'])} / 32"),
            ('锚点误差回溯后采用的正尺度步长',f"{low(lambda x:x['fraction']):.5g}–{high(lambda x:x['fraction']):.5g}"),
            ('回溯后 32 旧锚点最大方向误差',f"{high(lambda x:x['native_anchor_max_l2']):.5g}"),
            ('回溯后写入说明 R@1',f"{100*mean(lambda x:x['target_recall'][0]):.2f}%"),
            ('回溯后其他同图说明 I→T / T→I R@5',f"{100*mean(lambda x:x['other_i2t'][1]):.2f}% / {100*mean(lambda x:x['other_t2i'][1]):.2f}%"),
            ('回溯后其余 248 张图首选改变比例',f"{100*mean(lambda x:x['unedited_top1_changes']/248):.2f}%"),
            ('回溯后原始目标精确数',f"{sum(x['native_exact']['writes'] for x in result)} / 24")]
    table=['# 尺度符号、浮点精度与方向保持的实际边界','',
           '将允许正尺度的每个单目标候选权重沿原权重到候选的线段回溯，只用 32 张旧图部署向量误差是否 ≤10⁻⁴ 决定停止。每次从原模型开始，并完整运行真实模型做检索。另用 float64 原始方程和原部署 float32 写入对照，分开测量精确解、尺度正性和舍入误差。','',
           '|观测量|三种子 24 次单图实验|','|---|---:|']+[f'|{k}|{v}|' for k,v in values]
    table.extend(['','唯一自由符号解含负尺度，因此每个真实目标精确匹配与全部 32 个旧方向保持在这些案例上代数不相容。浮点舍入额外损害未约束解的精确重放。回溯提供了真正可部署的保方向部分更新，剩余图库的首选与召回需要单列。此结论依赖当前固定偏置和 32 维读出层，不适用于任意模型。'])
    (HERE/'PRECISION.zh.md').write_text('\n'.join(table)+'\n')
if __name__=='__main__':
    torch.set_num_threads(1);main()

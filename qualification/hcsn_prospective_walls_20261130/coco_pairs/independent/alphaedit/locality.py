"""Native write with minimum mean squared old training-key drift."""
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from scipy.linalg import solve_triangular
import torch
from study import HERE, SEEDS, POSITIONS, OTHER, basis, digest, load_inputs, target_metrics, verify


def squared(before,after):
    return torch.square(before.double()-after.double()).sum(1).mean().item()


@torch.inference_mode()
def main():
    results={};weights={}
    for seed in SEEDS:
        ctx=load_inputs(seed,False); layer=ctx['model'].img.readout
        k_all=ctx['keys'];edit=k_all[2048+POSITIONS];base=ctx['base_raw']
        target=torch.linalg.vector_norm(base[POSITIONS],dim=1,keepdim=True)*ctx['text'][ctx['targets']]
        residual=(target-base[POSITIONS]).double().numpy()
        train=ctx['train'];x=edit.double().numpy()
        w0=ctx['state']['img.readout.weight']
        base_old=layer(k_all[:2048])
        base_init=layer(k_all[2048:][OTHER])
        receipt=json.loads((HERE/f'joint-{seed}.json').read_text())
        joint_file=HERE/f'joint-{seed}-heads.npz'
        assert digest(joint_file)==receipt['heads_sha256']
        euclidean=np.load(joint_file)
        seed_rows={}
        for n in (0,8,24,32):
            U,_=basis(train[ctx['piv'][:n]],32)
            began=perf_counter()
            if not U.shape[1]:
                step=np.zeros((32,32))
            else:
                t=train@U
                H=t.T@t/len(t)
                L=np.linalg.cholesky(H)
                # A=(XU)L^-T, coefficient finding min ||B L||_F in the complement.
                A=solve_triangular(L,(x@U).T,lower=True).T
                coefficient=solve_triangular(L.T,np.linalg.pinv(A,rcond=1e-10)@residual,lower=False)
                step=(U@coefficient).T
            layer.weight.copy_(w0.double()+torch.from_numpy(step))
            writes=target_metrics(layer(edit),target)
            elapsed=perf_counter()-began
            row=verify(ctx,n,target,layer(edit))
            row.update(writes=writes,solve_apply_s=elapsed,
                       training_mse_raw=squared(base_old,layer(k_all[:2048])),
                       unedited_mse_raw=squared(base_init,layer(k_all[2048:][OTHER])))
            weight=layer.weight.numpy().copy()
            weights[f's{seed}_k{n}']=weight
            layer.weight.copy_(torch.from_numpy(euclidean[str(n)]))
            euclid=receipt['rows'][str(n)]
            e=dict(training_mse_raw=squared(base_old,layer(k_all[:2048])),unedited_mse_raw=squared(base_init,layer(k_all[2048:][OTHER])),
                   unedited_embedding_l2_mean=euclid['unedited_embedding_l2_mean'],unedited_changed_top1=euclid['unedited_changed_top1'],
                   target_recall=euclid['target_recall'],other_captions_i2t=euclid['other_captions_i2t'],other_captions_t2i=euclid['other_captions_t2i'],
                   weight_relative_fro=euclid['weight_relative_fro'],unedited_recall_i2t=euclid['unedited_recall_i2t'],unedited_recall_t2i=euclid['unedited_recall_t2i'])
            assert row['training_mse_raw']<=e['training_mse_raw']*(1.+1e-5)+1e-10
            seed_rows[str(n)]=dict(distributional=row,euclidean=e,weight_pair_max_abs=float(np.max(np.abs(weight-euclidean[str(n)]))))
        results[str(seed)]=seed_rows
    np.savez_compressed(HERE/'locality-heads.npz',**weights)
    (HERE/'locality.json').write_text(json.dumps({'rows':results,'heads_sha256':digest(HERE/'locality-heads.npz')},indent=2,allow_nan=False)+'\n')
    table=['# 能否在联合精确写入下缓解旧图片漂移','',
           '新目标与原 8 张图和 3 个 HCSN 种子完全相同。对比最小权重改动与最小训练分布原始读出改动。后者用原 2,048 张训练图的非中心二阶矩对白化空间，先满足同样的写入与保护等式，再选择训练输出均方漂移最小的权重。没有选择新惩罚强度。表为三种子均值。','',
           '|保护数|目标函数|训练原始漂移 MSE|其他开发图原始漂移 MSE|其余图归一化向量平均 L2|其余图首选说明更换 %|其余图 I→T/T→I R@5 %|已编辑图其他说明 I→T/T→I R@5 %|权重相对改动|',
           '|---:|---|---:|---:|---:|---:|---:|---:|---:|']
    for n in ('0','8','24','32'):
        for variant in ('euclidean','distributional'):
            rows=[results[str(s)][n][variant] for s in SEEDS]
            mean=lambda fun:np.mean([fun(r) for r in rows])
            fm=lambda fun:f'{mean(fun):.4f}';pct=lambda fun:f'{100*mean(fun):.2f}'
            metrics=[n,'权重范数' if variant=='euclidean' else '训练输出',
                     fm(lambda r:r['training_mse_raw']),fm(lambda r:r['unedited_mse_raw']),fm(lambda r:r['unedited_embedding_l2_mean']),
                     pct(lambda r:r['unedited_changed_top1']/248),pct(lambda r:r['unedited_recall_i2t'][1])+' / '+pct(lambda r:r['unedited_recall_t2i'][1]),
                     pct(lambda r:r['other_captions_i2t'][1])+' / '+pct(lambda r:r['other_captions_t2i'][1]),fm(lambda r:r['weight_relative_fro'])]
            table.append('|'+'|'.join(metrics)+'|')
    table.extend(['','表中 MSE 为先对 32 维向量差求平方和，再按图片平均。0、8、24 保护均精确写入全部 8 条目标，32 保护时为 0 条。24 个保护键与 8 个写入目标在 32 维中耗尽自由度，这时两目标函数得到同一解。用训练分布定义的最优性保证约束的是训练原始输出能量，归一化余弦排名和样本外图像需另外实测。'])
    (HERE/'LOCALITY.zh.md').write_text('\n'.join(table)+'\n')

if __name__=='__main__':
    torch.set_num_threads(1)
    main()

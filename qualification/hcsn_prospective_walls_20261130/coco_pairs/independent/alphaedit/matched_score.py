"""Re-evaluate every saved clock-matched head in the original complete image graph."""
import json
import numpy as np
import torch
from study import HERE, POSITIONS, SEEDS, digest, load_inputs, target_metrics, verify


@torch.inference_mode()
def main():
    rows={}
    for s in SEEDS:
        c=load_inputs(s,False)
        target=c['base_raw'][POSITIONS].norm(dim=1,keepdim=True)*c['text'][c['targets']]
        keys=c['keys'][2048+POSITIONS];layer=c['model'].img.readout
        earlier=np.load(HERE/f'study-{s}-heads.npz')['paper_8']
        direct=np.load(HERE/f'clock-direct-{s}.npz')['weight'];ref=None
        for alg in ('direct','steepest','conjugate'):
            name=f'clock-{alg}-{s}'
            receipt=json.loads((HERE/(name+'.json')).read_text());f=HERE/(name+'.npz')
            assert digest(f)==receipt['saved_sha']
            weight=np.load(f)['weight'];layer.weight.copy_(torch.from_numpy(weight))
            score=verify(c,8,target,layer(keys));results=target_metrics(layer(keys),target)
            if ref is None:ref=score
            err=max(abs(float(x)-float(y)) for k in ('target_recall','other_captions_i2t','other_captions_t2i','unedited_recall_i2t','unedited_recall_t2i')
                    for x,y in zip(score[k],ref[k]))
            rows[name]=dict(max_weight_difference_from_direct=float(np.max(np.abs(weight-direct))),
                            max_weight_difference_from_prior_paper=float(np.max(np.abs(weight-earlier))),
                            degenerate_metric_error=err,metrics=score,target=results,receipt=receipt)
    maxima=max(abs(row['max_weight_difference_from_direct']) for row in rows.values())
    table=['# 用同一 HCSN 末层、同一目标比较直接解和 BP 的时间','',
           '在三个先前训练好的原生图像塔上，固定同样的 8 张开发图、8 条单说明目标、8 个训练保护锚点和 24 维可写子空间。三种方法求完全相同的二次目标，包括当前写入、权重范数和所有之前编辑键的惩罚。两个迭代方案逐次调用 PyTorch backward，并分别用精确直线搜索最速下降或 Fletcher–Reeves 共轭梯度，固定相对梯度阈值 10⁻⁹。每个算法/种子启动独立的新进程。从零启动 Python/Torch、验证同一数据和训练权重，处理相同的 2,048 张保护候选图、8 张新图和 8 句说明，直到保存实际部署头，之后单独复核全图库。','',
           '|种子|方案|8 次求解与写入 ms|冷启动到保存权重 s|backward 调用次数|与直接法权重最大绝对差|',
           '|---:|---|---:|---:|---:|---:|']
    for s in SEEDS:
        for alg,zh in [('direct','直接解'),('steepest','BP 最速下降'),('conjugate','BP 共轭梯度')]:
            r=rows[f'clock-{alg}-{s}'];m=r['receipt']
            table.append(f"|{s}|{zh}|{m['solve_and_apply_s']*1e3:.3f}|{m['cold_to_saved_s']:.3f}|{sum(m['gradient_evaluations'])}|{r['max_weight_difference_from_direct']:.3g}|")
    gap=max(max(r['receipt']['objective_gap']) for r in rows.values())
    rmax=max(r['degenerate_metric_error'] for r in rows.values())
    old=max(r['max_weight_difference_from_prior_paper'] for r in rows.values())
    table.extend(['',f'每步对本次实际线性系统重新计算的目标值差最大 {gap:.3g}。所有方案同各自直接解的实际权重最大差 {maxima:.3g}，同此前 NumPy 路径相差至多 {old:.3g}。每个方法都在 256 张完整图片与 1,280 条说明的原前向重放。写入说明、其余同图说明和其余 248 张图库的 R@1/5/10 三种方案最大绝对差为 {rmax:.3g}。归一化和读出保护结果均见 matched-score.json。','',
                  '本次比较针对已知线性读出及可取得的目标向量。优化器内部节省的时间与含特征提取、启动和保存的全程时间分别报告。三种子、每种子的每种方法各一次，共用 CPU 主机；毫秒差和单次总墙钟不能外推为预训练或大规模加速。原两塔 256 步 BP 冷启动至封存耗时 49.60–51.68 秒。'])
    (HERE/'MATCHED.zh.md').write_text('\n'.join(table)+'\n')
    (HERE/'matched-score.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':
    torch.set_num_threads(1);main()

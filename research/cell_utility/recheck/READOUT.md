# 核岭读出间隙应按哪个目标归一化

[原说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2e8bfd83d71197a169f9203d7b815606f2bbec1/tools/hcsn/paired_renewal_20261225/active/AV_DUAL_ZH.md)写出的原始目标与对偶目标之差应为残差平方除以 $2n$。[代码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d2e8bfd83d71197a169f9203d7b815606f2bbec1/tools/hcsn/paired_renewal_20261225/active/av_dual.py)采用 $2n\lambda$，可作为两个目标都再除以正则系数时的间隙。在当前四个系数上原停止条件至少一样严格。保留原始运行时间与选择，无需据此撤销 60 个精度通过项。

## 配方和反例

记 S 是训练求值，$K=SS^*$，$H=K+\lambda I$，$f=S^*A$，$R=HA-Y$，范数及内积取 Frobenius。按原说明的尺度

$$
2nJ=\|KA-Y\|^2+\lambda\langle A,KA\rangle,
\quad 2nD=\lambda(2\langle A,Y\rangle-\langle A,HA\rangle).
$$

直接展开得 $2n(J-D)=\|KA-Y+\lambda A\|^2$。故系数小于 1 时旧数偏大，大于 1 时把它当作原始对偶间隙可能低估误差。取两行特征与标签均为 $(1,-1)^T$，$A=0$，$\lambda=.01$。原目标 .5，对偶 0，原间隙 .5，程序报告 50。如果要保持现有求解语义，明确把两个目标统一除以 $\lambda$ 即可。该量还可以上界未缩放的辅助二次问题误差 $\langle R,H^{-1}R\rangle/(2n)$，因为 $H\succeq\lambda I$。

[独立有理数测试](test_readout.py)覆盖 3,645 组一维特征、任意标签、任意对偶参数和正则系数组合，直接求最优标量并核对夹逼。该恒等式不要求 K 可逆。

## 原始记录复核

[复算](readout.py)使用固定树中保存的记录，校验源引用和编码后的标签与预测字节。60 个记录的旧间隙最大约 $9.901\times10^{-10}$。对各项分别乘以对应系数，最大约 $7.520\times10^{-10}$。重新检查每个验证选项、13,650 个测试预测、120 个计时汇总值。每种表示内五种方法对 910 项预测均与既有读出相同。[完整数字](readout.json)保留原测量、还原间隙及相对倍率。这次没有重新提取视频、求残差或测训练时间。

| 表示 | 命中 / 910 | Cholesky 头部 CPU 倍率 | 计入特征和核 | 共享移位计入特征和核 |
| --- | ---: | ---: | ---: | ---: |
| raw | 498 | 14.250 | 7.454 | 5.083 |
| speed | 523 | 11.568 | 2.492 | 2.415 |
| warm | 507 | 11.736 | 1.348 | 1.311 |

倍率是同轮反向自动微分共轭梯度时间除以候选时间，再取五轮中位数。冻结编码器和已测迭代终止点是解释数字的必要条件。改用原始未缩放尺度提前退出后，必须重新测时才能知道新倍率。这个任务不能推出隐藏层也有相同加速。

~~~bash
python -B -m recheck.readout "$HEADS0531" | cmp - recheck/readout.json
python -B -m unittest recheck.test_readout
~~~

# 真实神经 positive-RR NDU：固定政策完整梯度资格

## 这一步具体解决什么

本研究把已封的 positive complement-geometric RR 估计器接到原始 Hepta 多模态神经执行路径。固定三次 shared core 转移后 STOP，公开输入由原 encoder 初始化；每次终端仍真实生成并交付文字、图片、音频和视频。完整条件目标 Q 只在所有实际输出交付之后用于评价。

这不是训练结果：资格阶段全部 optimizer 更新为 0。需要完成的是真实 live-state 分枝、唯一随机因子的完整梯度、原生四模态 payoff、跨 root 的正确统计单位和完整操作计数。祖先是同一 hepta-17-32，保留全部 55 个 generator 参数块、589968 个标量。先前固定 8×4×4 梯度源的运行曾在 Torch import 之前失败；本源仅复用其已审代码，不把那次失败改称成功。

## 数学目标与接线

当前限定三期收入 c=1/16、beta=1、终端逆 payoff g∈[1/2,1]。每层上界 M=(16/19,8/9,16/17,1)，继续概率 r=(1/19,1/18,1/17)。每实际节点抽 N=min(正几何数,L+1)，L=4，返回

\[
T_t=M_t\left[1-\prod_{j=1}^{N_t}\left(1-\frac{T_{t+1,j}}{M_{t+1}}\right)\right].
\]

当前有限树目标是 J_L(theta)=E[T_root]；人口递归 inverse value 为 W。已证明

\[
0\le W-J_L\le B=
\frac{14889869210549701}{345873152871063405088200}
\approx4.30501\times10^{-8}.
\]

数值接近不自动证明梯度接近。无截断版的人口无偏性也不转移成当前截断版的人口梯度声明。原封存理论、全部精确组件及证明原字节保存在 rr/。

每个 primary case 包含 4 棵独立 RR roots。每棵先构造自身完整目标和 surrogate，再平均四棵；终端 text 的直接偏导使用所属 root 的系数除以 4。不能把 case 平均值误当这个已登记估计器的每叶系数。每个独有 core-H 因子只记一次，原 surviving-V implicit transport 沿完整父状态保留；不对独立 base Gaussian 或辅助几何硬币重复计分。

三种配对估计器是 raw、整子树替代 baseline、整 RR 乘积的 Gaussian control variate。baseline 以该子树样本包络中点替换完整子树，再重新计算所属 root。CV 在媒体上用 (T−C)×score，加上 D_transport C−D_fixed C；core/text 保留合法 baseline。C 使用原实际 sampled text 与平滑 pre-codec 媒体，经相同 RR 乘积，不先把文字头积分后再递归。

## 辅助随机、控制和完整人口

所有辅助形状在任何 encoder 或神经转移前一次性预抽并写入 ALL_PREDRAWN_SHAPES.json。每个 shape/address/trial 使用独立命名的 owned Random；整数 randrange(q)<p 实现精确有理 Bernoulli。保留整数 draw、p/q 与 RNG 状态 hash。PRNG 数学独立性仍是明示假设，hash 不会证明它。登记检查 77946 个可能的新创新坐标，另明确保留 12 个原路径 parity 坐标及 3 个固定输入坐标。

| 角色 | case 数 | 实际结构 | 梯度用途 |
|---|---:|---|---|
| 原路径一致性 | 3 | 每棵强制 N=1，另走原 unchanged whole-path reference | 0 个向量；比较完整状态、core/RNG、decoder、emission、实际媒体和服务账本 |
| 最大几何控制 | 1 | 三层全部 N=5，共125输出、155core | 3 个完整向量；检查全部边，但不进入 primary 样本统计 |
| Primary | 48 | 3 固定 inputs ×16 重复；每个重复4独立随机 roots | 144 个完整向量；每 input 的16个配对 case 与64个根值 |

总计 52 cases、196 棵 candidate roots、3 条原参考路径、55 次实际 encoder、147 个完整 generator 梯度向量。所有控制都排除于 primary 方差与 NDU 值证书。一个 case 的4 roots复用同一次确定 encoder 的完整 live 图，而后使用相互独立的全部创新。

每 root 解析期望为约1.18750输出、3.36070core，最大125输出、155core。连同控制和参考，本研究期望约358.9996输出、818.2542core、53025.15 credits；这些是执行前数学成本，不是已跑计数。完整硬上界24131输出、29933core、2525075 credits。实际数目由预抽形状决定，必须与原生 OperationLog 的 attempt/returned 计数逐项一致，媒体文件数为输出数×4。

## 目标与统计证书

实际 terminal inverse value 是完整原生目标积分 sum_Q w/(1+k_joint(Y,T))。pair_record 使用四个实际交付模态和有理 kernel 区间；每层 RR 正乘积按单调性向外传播，Q64 rounding 后仍取包络交集。binary64 case primal 与向外区间的观察误差上界须≤1e−12。这个检查只约束已观察 primal，不是全域浮点导数证明。

每个固定 input 恰64棵全新独立完整 roots，使用预先固定的两侧 Hoeffding bound，alpha=1/60；3 inputs合计family alpha=1/20。样本包络为 [8/19,16/19]。先界 J_L，再只在上端加 B，最后与真实 W 包络 [16/35,16/19] 相交并倒数得到 utility 区间。没有额外 outer harmonic 层，没有旧 fixed-tree Jensen bias，也不会看到样本方差后切换公式。保留有限样本资格所需的 total law、IID、诚实执行和固定输入合同。

梯度方差仅作描述性比较：每 input 全16个配对 case、所有55块、全部3组比较都保留。没有有利方差的通过阈值，没有训练收益或总体最优性结论。三个固定 input 不是全15mask总体，也不是自然多模态泛化集。

## 运行接口及环境

执行前须完成 source seal 与独立复审。正式入口为：

```bash
python -B qualify.py   --source /absolute/numerical-v5-parent   --cv-source /absolute/cv-v5   --ancestors /absolute/original-ancestors   --data /absolute/original-data   --qualification /absolute/same-runtime-complete-v5-qualification   --output /absolute/new-rr-output
```

前置 CV-v5 必须是同一实际 Python/Torch/NumPy/CPU/float64/threads 环境的完整195路径、96梯度资格，四个原回执均绑定。当前 Pillow 也记录在新 admission 中。三条原始 whole-path reference 在当前同一后端运行并实际比较；本资格不要求跨 Torch 版本媒体逐位相同。参考路径复制的旧文字收据字段已显式修正为保留祖先导数，原文件及差分都保留。

全部源、祖先、数据、前置资格和新 output 路径互不覆盖；每文件 exclusive write。任何数值、读写、finite-gradient、计数或 source 门失败都中止，保留已发形状、native state/media、全部完成前缀和 FAILED_MODEL；不换 seed、不重试、不把成功子集充作完整资格。发生未定义的 v5 核错误时，本源不会伪造一个最差媒体输出来补全原生成 law。

## 下一步与边界

资格通过后，才可把这些实际 complete gradients用于另外预登记的 NDU generator 训练。当前 shape 对参数独立、政策固定，尚不包含动态 actor/随机STOP 的 RR 接线；随机STOP必须使用其自身已审的拓扑概率与吸收偏好合同。联合 NDU 改善与绝对 proper-risk cap 的顺序 gate 另有独立理论与接口，本源不冒称已执行该 gate。

# Encoder 特征 → 可训练初态 → HCSN output portfolio

日期：2026-12-28。本目录实现 E2 的受限研究增量：给定冻结 encoder 的四模态特征，每次只观察一种模态，预测另三种模态特征；初态适配器、HCSN 速率网络、读出和动作策略共同训练。输出是 encoder 特征，不是自然文字、声音、图片或视频。原自然 E64 bank 尚未定位，因此没有自然任务有效性结论。

代码：[model.py](model.py)、[data.py](data.py)、[train.py](train.py)、[qualify.py](qualify.py)。复用当前 [HCSN affine_coefficients](../../../tools/hcsn/direct_stem_20261227/upstream/model.py)，训练新的小模型参数；不能称为既有 0.1B/0.5B/1B 主体已完成全模态训练。

## 初态与 forward process

内部顺序为 `text, audio, image, video`。被观察向量经过对应线性 adapter、mode embedding、tanh 得到保留 context；initializer 经 sigmoid 给出 `[batch,4,2,width]` 初态，包含每模态的 boundary 和 ready。encode 只读被观察向量，另外三个向量只用于训练目标和执行后的评价。

动作是 Emit 或 Refine(m)，最多两次 refinement。速率网络读取 context、完整联合前态、已用步数，生成被选模态的 drive/time；在一个 sample-and-hold 区间内冻结速率，实际执行

\[
b^+=d_b b+g a+r_b,\qquad a^+=d_a a+r_a.
\]

只有选中模态更新，其他模态逐位保持。时间间隔由 sigmoid 映射在 0.05 和 0.8 之间，单位是模型时间。速率依赖动作前联合状态，因此没有宣称整个受控过程可按预固定系数并行扫描。四个线性 readout 输出四组特征。

硬预算是最多两次 refinement；效用 step price 默认 0.02。动作次数与效用价格不是实测 MAC 或 latency，也不复用 MP1 无关的固定 MAC 数字。

## 21 条停止路径与根目标总导数

立即 Emit 有一条路径，一次 refinement 后 Emit 有四条，两次 refinement 后强制 Emit 有十六条，总计 `1+4+16=21`。枚举共享实际前缀；终端不再调用 actor。五动作 softmax 及各前缀条件概率给出完整路径 law，停止路径质量之和为 1。

请求 i、路径 p 的成本为

\[
C_{ip}=\frac13\sum_{m\ne m_i}\operatorname{MSE}(\hat x_{ipm},x_{im})+\lambda |p|.
\]

优化的是负根 entropic CE：

\[
J_\eta=\frac1\eta\log\left[\frac1N\sum_i\sum_p P_\theta(p\mid i)e^{\eta C_{ip}}\right],\quad
J_0=\frac1N\sum_i\sum_p P_\theta(p\mid i)C_{ip}.
\]

N 是请求数，每原 context 展开四个 observed-modality masks；报告效用用 `root_ce=-J`。代码对请求和路径联合聚合，不是条件 CE 的普通平均。eta>0 的梯度保留轨迹成本和动作 law 两项：

\[
\nabla J_\eta=\sum_{i,p}\widetilde w_{ip}
\left(\nabla C_{ip}+\eta^{-1}\nabla\log P_\theta(p\mid i)\right).
\]

初态、状态轨迹、读出、动作概率都参与总导数，没有 detach 路径 law 后声称完整梯度。这是有限停止路径研究目标，不自动证明一般原始 NDU/FBSDE 或 Merton 连续控制已求解。

## 随机 law 与贪心 law 分开报告

`enumerate` 计算全部路径；`run` 只依据观察输入和当前状态执行，最后调用一次实际读出，不访问隐藏目标或所有反事实 decoder。

- `stochastic_root_ce`：对随机动作 law 全部 21 路径的精确有限和。
- `sampled_causal`：按 softmax 采样，每请求一条实现轨迹，属于有限样本估计。
- `causal`：逐步 argmax 贪心 law，与训练随机 law 不同；随机目标改善不能直接转写为贪心改善。
- `same_weights_fixed_schedule`：在 validation 从 21 条固定路径选一条，在 evaluation 实际执行，复用同一权重。
- `hindsight_path_oracle_root_ce`：用 evaluation 目标逐请求挑最低成本路径，仅是不可部署的事后参考。

## 私有输入、划分与归一化

`data.py` 接受 schema `hepta.private-feature-bank.v1`。manifest 必须包含 `dimension`、四个名字组成的 `modality_order`、`records`。每条 record 包含唯一非空 `context_id`、相对 `file`、整个容器文件的 `sha256`、来源 `split`（train/eval）；可选 `offset_bytes` 默认 0。按 offset 读取 `4 × dimension` 个 little-endian float32，再按名字映射至内部顺序。

维度允许 1..4096，context 数 12..1024；非有限数据、错误范围、绝对路径、含 `..` 的路径会拒绝。SHA 只校验字节身份，offset/name mapping 只核对声明布局，不证明真实 encoder、天然配对媒体、预处理和 context 对齐。loader 明确输出 `source_provenance_verified_by_loader=False`；来源资格须另外提供。

当前 loader 还拒绝同一内容身份容器中的重叠 context 范围，以及重复的完整 context 特征字节（包括跨 split 重复）；这些完整性检查仍不等于自然来源证明。

来源 train/eval 划分保持不变，来源 train 最后两条作 validation，其余 fit。**只有输入确为原 E64 的 8 train + 8 eval 时，才得到 6 fit / 2 validation / 8 eval。** 通用 loader 不把其他 bank 强行当成这个样本量；要求至少 6 个来源 train 和 4 个来源 eval。

归一化只用 fit context：每模态每特征均值，以及每模态跨 context/特征的 RMS。validation/evaluation 不参与拟合，退化尺度拒绝。统计独立单位是 context；四个 masks 和三个 seeds 都不是新增独立 context。

原始 bank、私有来源 manifest、训练权重、逐 context 输出保持私有。公开结果限于经过检查的 `AGGREGATE.json` 和非敏感方法/资格证据。

## 固定比较设计与测量边界

默认 seeds 为 `2801,2802,2803`，width=12，120 epochs，step price=0.02；共四臂 × 三 seeds = 12 次拟合：`direct_mean`、`direct_entropic`、`renewal_mean`、`renewal_entropic`。mean 训练 eta=0，entropic 训练 eta=1。全部使用 Adam，lr=0.01、weight_decay=0.001、梯度范数裁剪 5。每十 epoch（含 epoch 0 和最后一次）以 validation eta=1 根目标选 checkpoint；evaluation 不参与选择。

另报告 fit-mean 基线和六个 alpha 候选的 ridge（0.001、0.01、0.1、1、10、100），由 validation 选择。direct 与 renewal 参数量不同，报告各自 parameter_count；不能由相同 width 声称同参数量。固定 schedule 使用同一 renewal 权重，不是重新训练固定策略基线。

因果请求计时先做三次 warmup，再逐请求测量，从已归一化特征入口到全部 readout；原 encoder 的计算明确排除。报告 median/p95 和 refinement 次数。ridge 计时为 batch，标记不可直接与单请求 latency 比较。训练 timer、suite elapsed 和请求 timer 各有边界，不能用 step price 代替真实总费用；完整系统比较还须计原 encoder、数据取得、启动、失败和所有候选搜索成本。

## 数值资格与实际回执

[QUALIFICATION.json](QUALIFICATION.json) 和 [PROVENANCE.json](PROVENANCE.json) 保存本轮实际执行的 v3 合成资格：exit 0；80 个区间与独立 SciPy matrix-exponential oracle 比较，最大误差 `2.220446049250313e-16`；21 路径质量误差 `1.1102230246251565e-16`；枚举与实际固定路径读出最大差 `2.220446049250313e-16`。

还实际执行 256 条采样轨迹，检查隐藏目标改变不影响枚举预测/概率和相同随机种子的 sampled 结果、未选模态保持、root 与条件平均的区别；固定路径实际执行逐条与枚举读出比较。初态、encoder、rate、readout、actor 各选一个参数坐标作中心差分，五个误差均小于 `2.4e-11`；这是选定坐标的数值核对，不是所有参数或所有输入的定理。actor law 梯度范数约 `0.0268449`，detach law 后 actor 梯度消失。

资格内部耗时约 1.918 秒，独立进程边界约 5.929 秒，Torch 为 `2.14.1+cpu`。这些是合成功能/数值检查，不是自然任务训练收益。回执中的 model.py / qualify.py SHA 分别为 `524ca1199a8e190e3b02030d2f411d7ac315d85baa948c441400adb0de0a32fb` / `c14427588a5d47e05146cccd934b055cb8aa30491e3e6abdb31fa0f04bad9a2f`；source identity 使资格可追溯，不认证来源语义。

另有 [protocol_qualification.py](protocol_qualification.py) 检查合成 ingress、offset/name mapping、fit-only normalization、重复/重叠拒绝，并启动一 epoch、四臂的小型执行。第二个 Colab CPU 作业已实际通过，结果见 [PROTOCOL_QUALIFICATION.json](PROTOCOL_QUALIFICATION.json) 与 [DRIVER_RECEIPT.json](DRIVER_RECEIPT.json)。12 个合成 context 分为 6/2/4；独立覆盖 heldout 修改、不同 offset 的跨 split 重复、四臂执行及 greedy/sample 两条真实推理入口。此项耗时约 10.992 秒，属于协议功能核验；没有发布该合成 fixture 的效果表。

## 运行

从仓库根目录、在具有 NumPy/PyTorch/SciPy 的环境中运行；输出路径应为私有工作目录中的新路径：

```bash
PYTHONPATH="$PWD" python3 experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/qualify.py --output /private/work/e2_qualification.json
PYTHONPATH="$PWD" python3 experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/protocol_qualification.py --output /private/work/e2_protocol.json
PYTHONPATH="$PWD" python3 experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/train.py --manifest /private/data/manifest.json --output /private/work/e2_run
```

路径为用户按实际环境替换的示例；自然 bank 及其来源资格缺失时，不以合成 bank 代替并发布自然有效性结论。训练输出含私有权重，只选公开 aggregate 和已检查的非敏感证据进入 GitHub。

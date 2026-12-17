# 一轮 held-clock 外部 target 训练闭环：前瞻设计

## 1. 目的与状态

这是 source/protocol 候选，未 AST/import/生成数据/rollout/训练。执行仍需 root 审查并在可用环境中只启动一次冻结方案。它使用真实的原 Hepta held-clock sampler 和 policy 更新，但任务是**四维 feature 的固定 teacher 控制任务**；不称自然多模态训练、caption→image 收益或未准入 MUNI 资产的替代证据。

自然任务应优先沿真实固定 scorer/targets 接入同一接口。当前尚没有回收完毕的自然 training bank、caption split 与 first-hit/MUNI 接线，不能把缺失数据填成成功结果。此小轮只关闭“真实随机轨迹→外部标签→实际参数更新→fresh 比较”这一训练闭环接口，不再另跑大量孤立导数门。

## 2. 预先固定的 task、参数与资源

复用原 actor 源 `39a098712a83959c9484a92588299a60b7d1aa37` 及原 count/gap kernel。新任务仍是四个 named channel 的 feature 控制，名字不意味着真实媒体。

外部 teacher 只读 prompt \(x=(x_0,x_1)\)：类别
\(j=2\,1_{\{x_0>0\}}+1_{\{x_1>0\}}\)，target 为四维 one-hot \(e_j\)。
训练 prompts 是 \(\{-3/4,-1/4,1/4,3/4\}^2\) 的 16 个固定点；
heldout prompts 是 \(\{-7/8,-3/8,3/8,7/8\}^2\) 的 16 个不同固定点。
teacher 不读 actor 输出、policy、noise 或 costs；所有 targets 在训练前固定。
这只是两个有限 prompt 集合；没有关于连续 prompt population 泛化的 IID 声称。

固定外部 scorer 为
\[
Q(o,t)=1-\tfrac14\sum_{j=0}^3(o_j-t_j)^2\in[0,1].
\]
四维 \(o\) 是 frozen decoder 的 sigmoid feature，不是其内部自评分。

参数全部由以下规则一次确定，不从任何 rollout 选择：
初始化 147 个零；encoder 的 \(2\times2\) 矩阵取 identity，bias 为 0；
barrier、initial-gap、drift、sigma、duration 的其余参数保持 0；
每个 decoder row 取 \((0,0,0,4)\)，即读相应最近 count 的 tanh，decoder bias 全取 \(-2\)。
初始 \(\phi=\theta[42:127]=0\)，对合法 actions 给 uniform policy。
\(\psi\) 从此冻结。这个选择不同于旧小随机式 fixture 参数，但 actor 源、kernel 与执行语义不变。

profile 固定为 B=14、H=4、init=2、policy=1、channel costs=(2,3,3,4)、decoder=2；
所有 unit prices=0.01，\(\gamma=1\)。
B14 可使预算先于 H 终止，不能把该任务称为隔离 horizon 验收。
风险目标为 uniform 训练 prompt 混合的 **joint-root** CE 子类，\(\eta=0.7,c=0\)；
更新使用 affine partition utility。共同保守 return bounds 沿原 profile，\([-0.24,1]\)。

候选执行资源：CPU/F64、1 core、1 GiB、300 秒 wall、nice15，NumPy/BLAS 线程均为 1；
优先使用可用 Colab/Kaggle CPU runtime，不为这一小轮开 GPU。
这些是待 root 最终准入的上限，不是已经测得所需时间。
科学计数、inputs、seed、learning rate、风险与比较规则均不得在观察结果后调整。

## 3. 唯一一次更新

训练每个 prompt M=32，合计 512 条完整 fresh trajectories。
唯一训练 RNG seed 为 2026121701；明确生成三类互独立 bases：
action U(0,1)、Brownian bridge normal N(0,1)、Exp(1)。
实际 F64 RNG 及 kernel 近似范围写入结果，不将数字采样程序宣称为精确连续 law；
若出现非法端点或数值失败，保留并失败，不 clip、不删样本、不重采“直到成功”。

调用 `collect_held_clock_features`，targets 不传入 collector。
调用固定 `squared_feature_alignment` 重组真实费用后的 return。
通过 `propose_policy_only_step`，固定 learning_rate=1.0，执行一次无 momentum、无 clipping 的 SGD-ascent candidate；
只更新 85 个 policy 参数。没有 epoch、best checkpoint、学习率搜索或同批 replay 第二步。
计算出的梯度为零时如实记录零更新，不为制造变化另选 seed。
完成后冻结 candidate、incumbent、全部 62 个 frozen 坐标的身份，才生成 evaluation bases。

## 4. Fresh 比较与真正 static STOP

heldout 每个 prompt M=64，共 1024 个 world。
独立 evaluation RNG seed 为 2026121702，不与训练复用。
candidate 与 incumbent 使用同一组 evaluation bases 构成 CRN pairs；每边仍须按自己的当前 state/action 实际推进。
未用的 future bases 不给 policy 可见。CRN 的 covariance 可正可负，不保证差值方差下降。

static STOP 直接调用旧 `actor.static_stop`：无 policy/reset 调用、无虚构 policy fee，只有真实 init/decoder。
每个 prompt 的 deterministic static 输出只需实际算一次；用于同 prompt 的 noise 比较时可解析复用常数，不伪造额外模型调用。
它与 learned-policy 选择 STOP 的路径是不同计算算法。
全三者均使用相同 frozen 外部 scorer、target 与费用单位。

对每条实际 trajectory 保存 Q、各项费用、return、动作/终止、physical time 和 ledger。
先报告原始均值、root partition 和 CE 的描述值；有限 sample 的 log 不冒称无偏 CE。
主要接受变量为 \(D=u_\eta(R_{\rm candidate})-u_\eta(R_{\rm baseline})\)，baseline 分别为 incumbent 与 static STOP。

令 \(V=u_\eta(1)-u_\eta(-0.24)\)；每个 paired D 的区间宽度至多 \(2V\)。
这里两个 prompt 集合都固定，1024 个完整 world 独立且均匀分层，单边 Hoeffding 半径可用
\[
r=2V\sqrt{\log(1/\delta_j)/(2\cdot1024)},\qquad \delta_j=0.025 .
\]
该式是理想统计模型界；实现数值误差若要用于自动接受，另需已证明的 paired error bound \(e_{\rm num}\)。
没有此界时保留“统计下界（未扣统一数值误差）”，不把未知值默认为 0。
只有两项下界 \(\bar D-r-e_{\rm num}>0\) 均成立且外部数据/执行完整，才具备本合同内接受理由；
否则保留 incumbent，结论可为阴性或未能判定，不以此重调参数再试。
joint-root J 的相同正 affine 变换保留 CE 排序；此规则不是平均 conditional CE 的接受规则。

本次样本量是小型机制运行的资源设计，不保证检出一次更新的微小收益，也不证明全局最优。
若 root 只要求描述性闭环而暂不自动部署，`accepted=False` 不妨碍完成、保存和审计整轮结果。

## 5. 必须留存的原件与失败

留存：8 个运行源码及 exact CPU lock 的身份；prompt/target、初始化规则与实际 tensor；
profile/fee/risk/seed/RNG 版本与三类实际 bases；
train 全 trace、Q/cost/R、85 维 gradient；
candidate/incumbent 与 frozen62 相等检查；
heldout 三算法的真实输出/trace/费用/统计量；
实际调用数、各阶段 CPU/wall/RSS、完整 stdout/stderr、失败原因。
source-before/source-after 与 source snapshot 一致性另核。

training/evaluation callback 身份、external scorer 和 split 是此接口的信任边界；metadata SHA 自身不证明抽样法或没有泄漏。
所有数值/数据/资源失败停止该轮并保留 partial，不能只发布成功 world。
不得把这轮结果覆盖旧 actor 工程门、原 18-cell 实验或自然 pilot。

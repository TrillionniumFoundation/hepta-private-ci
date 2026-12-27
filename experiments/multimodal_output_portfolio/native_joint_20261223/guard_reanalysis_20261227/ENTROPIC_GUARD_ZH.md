# 冻结候选的 root-entropic 比较：证明与历史复核

日期：2026-12-27。

本文件说明有限候选集的配对指数矩比较规则，并解释对既有 joint-digits 实验
的历史复核。[RESULTS.json](RESULTS.json) 保留全部 27 个候选结果，
[normalized_validation_moments.npz](normalized_validation_moments.npz) 保留逐输入
条件指数矩。程序为 [paired_entropic_guard.py](../paired_entropic_guard.py) 和
[reanalyse_frozen_entropic_guard.py](../reanalyse_frozen_entropic_guard.py)。

**本次 27 个候选均未通过所计算的筛选规则，三个 checkpoint 都保留各自
incumbent。这是历史数据上的规则诊断，没有产生新的独立 holdout、真实总体
改善保证或生产准入。** 保留 incumbent 本身不代表生成器性能提高。

## 1. 比较对象与固定目标

设策略 `pi` 的净 payoff 为 `X_pi`。同一个外部任务合同规定质量、完整交付、
失败结果及成本的意义；策略不能通过更改评分标准提高自己的得分。先固定
正风险系数 `eta` 和对所有候选与 incumbent 有效的总体边界 `L<=X_pi<=U`，
令 `R=U-L`。

对输入 `x` 定义条件指数矩

\[
Z_\pi(x)=\mathbb E_{\mathrm{gen}}
\left[e^{-\eta(X_\pi-L)}\mid x\right],\qquad
e^{-\eta R}\le Z_\pi(x)\le1.
\]

总体 root certainty equivalent 为

\[
\operatorname{CE}_{\mathrm{root}}(\pi)
=L-\frac1\eta\log\mathbb E_x Z_\pi(x).
\]

比较总体 root CE 等价于反向比较总体指数矩。它不能替换成条件 CE 的算术
平均，也不能把 `E[exp(-eta X)]` 改成 `exp(-eta E[X])`。

将每个候选及其固定 incumbent 视作一个比较，编号 `k=1,...,K`。incumbent
可以因预先固定的 checkpoint 而不同；每个比较的双方都必须预先固定。定义

\[
D_{ki}=Z_{\pi_k}(x_i)-Z_{\pi_{0,k}}(x_i),\qquad
d=1-e^{-\eta R},\qquad -d\le D_{ki}\le d.
\]

`d` 是单个 `Z` 的区间宽度，对应输出字段 `moment_interval_width`；`D` 的
完整区间宽度是 `2d`。下一节的 Hoeffding 常数使用的正是这个完整宽度。

## 2. 具有同时概率解释的严格条件

下面的定理要求：

1. **先冻结候选。** 在接触本次验证数据之前，冻结全部候选、incumbent、风险
   参数、成本合同、payoff 范围和比较家族。可以条件于独立训练数据与冻结的
   训练结果进行分析；随后选择通过检验的候选允许使用本次验证结果。
2. **验证单元独立。** `x_1,...,x_n` 来自声明的目标输入分布，彼此独立，并与
   冻结候选的构造数据独立。同一输入上的生成分支不能充当多个独立输入；
   同一 episode 的相关行也不能直接按原始行数增加 `n`。
3. **范围是总体范围。** `[L,U]` 覆盖未观察到的合法运行结果，包括失败、
   终止与成本。验证集的最小值和最大值不能直接当作总体边界。
4. **所有比较都计入。** `K` 覆盖同一家族内影响选择的全部候选、checkpoint
   和固定检查时点。不同候选共享输入、incumbent 或随机数不妨碍并集界，
   不要求各候选比较之间独立。
5. **指数矩对应真实 estimand。** 可使用解析值、有限真实生成律的精确枚举，
   或独立单元内有界无偏的 Monte Carlo 指数样本均值。先估计平均 payoff
   再取指数不满足这一条件。拟合模型提供的矩只对应该模型，转移到真实
   outcome 另需模型误差分析。
6. **数值与权限分开。** 定理使用实数算术。F64 结果若要承担严格数值上界，
   需要额外浮点误差包络；统计比较不授予执行、模型切换或修改硬约束的权限。

若使用 Monte Carlo，令每个输入上的 `Zhat` 是有界无偏平均值，并保持验证
单元之间独立，则 `Dhat` 仍在 `[-d,d]` 且具有所需期望。同一输入内配对随机数
可以降低差值方差，不能修复跨输入依赖或有偏估计。

## 3. 同时覆盖定理与完整证明

设 `K,n>=1`、`0<alpha<1`，定义

\[
\overline D_k=\frac1n\sum_{i=1}^nD_{ki},\qquad
r_n=d\sqrt{\frac{2\log(K/\alpha)}n},\qquad
B_k=\overline D_k+r_n.
\]

**定理。** 在第 2 节条件下，以至少 `1-alpha` 的概率，对所有 `k=1,...,K`
同时成立 `E D_k<=B_k`。任何满足严格条件 `B_k<0` 的候选，都具有相对其冻结
incumbent 的严格总体 root CE 改善。可以在通过的候选中选择经验指数矩最低
的一个；同时覆盖已经包含全部候选，后续选择不会破坏这个事件上的结论。

**证明。** 当 `d>0`，记 `mu_k=E D_k`。有界变量的指数矩不等式给出

\[
\mathbb E\exp\{\lambda(\mu_k-D_{ki})\}
\le\exp(\lambda^2d^2/2),\qquad\lambda\ge0.
\]

这里的指数矩不等式可直接推出：把有界变量仿射变换为 `Y in [0,1]`，记
`q=E Y`。指数函数的凸性给出 `E exp(tY)<=1-q+q exp(t)`。中心化后右侧的
对数在 `t=0` 的值和一阶导数都为零，二阶导数是某个 Bernoulli 方差，至多
`1/4`，所以不超过 `t^2/8`。取 `t=-2d lambda` 即得到上式，正负 `t` 均成立。

验证单元独立，故对和的指数矩求积，再用 Markov 不等式，得到

\[
\Pr(\mu_k-\overline D_k\ge r)
\le\exp\{-\lambda nr+n\lambda^2d^2/2\}.
\]

取 `lambda=r/d^2` 得

\[
\Pr(\mu_k-\overline D_k\ge r)
\le\exp\{-nr^2/(2d^2)\}.
\]

代入 `r=r_n`，每个比较的失败概率至多 `alpha/K`。对全部 `K` 个比较求并集
界，任一上界失败的概率至多 `alpha`；这一步没有使用候选之间独立。

在同时覆盖事件上，`B_k<0` 蕴含 `E Z_pi_k < E Z_pi_0,k`。指数矩严格为正，
而 `-log(z)/eta` 严格递减，所以 root CE 严格改善。证毕。

若 `R=0`，所有合法 payoff 相同，`d=0`、`D=0`，严格筛选条件不可能成立。
当前 API 不接受 `eta=0`。

### Checkpoint 与重复检查

若训练产生三个预先冻结的 checkpoint，并在验证结果中选择，应将所有
checkpoint 的候选纳入家族，本次为 `3*9=27` 个比较。若对同一批固定模型
在三个预先指定的样本量上检查并允许提前通过，还需覆盖三个检查时点，可用
`log(3K/alpha)`，或预先分配总和不超过 `alpha` 的时点预算。

看到验证结果后继续训练、改超参数或制造新的候选，再只给最终留下的三个
checkpoint 计数，不满足“先冻结候选”。任意自适应增加检查也不属于固定时点
推导。需要新的未使用数据，或专门适用于该自适应过程的方法。

## 4. 本次历史实验的范围与成本

来源是固定提交 `6e802aa9b714ecb400f4489b619693816728859d` 的
`research/ndu_portfolio_20261226/frozen_digits_entropic/run_01`。脚本核对
`RESTORED_INPUTS.zip`、`SOURCE.zip`、`all_candidate_coefficients.npz` 和
`validation_menu.json` 的 SHA-256；确切摘要保留在结果 JSON。没有重新拟合
generator 或 policy。

| 参数 | 数值或含义 |
|---|---|
| checkpoint seeds | `1103`, `2207`, `3301` |
| 每组候选 | 9 个固定 ridge/margin 组合 |
| 同时比较数 | `K=27`，每个候选比较同一 checkpoint 的冻结 incumbent |
| 每个比较的输入数 | `n=359`；三个 checkpoint 共用这批输入，不能把 `n` 改成 1077 |
| 风险与名义失败水平 | `eta=2`, `alpha=0.05` |
| 净 payoff 范围 | `[L,U]=[-0.09,1]`，`R=1.09` |
| `d` | `0.8869584693595501` |
| 名义单侧半径 `r_n` | `0.16605446026836396` |

范围来自固定合同：质量在 `[0,1]`，计费 dense MAC 最多 `18000`，单 MAC
费用为 `5e-6`，所以净 payoff 不低于 `-0.09`。已选路径的 controller 线性
运算也计费，包括最终选择 STOP 时实际发生的 controller 运算；费用只扣一次。
该合同没有计量全部激活函数、采样、I/O、实际延迟、能耗或离线完整树枚举
成本，因此不能称为完整物理成本评价。

冻结 canonical generator 的决策只读取 visible features；标签与目标像素
只用于决策后的 quality 计算。有限生成律枚举产生的原始矩 `E exp(-eta X)`
乘以 `exp(eta L)`，得到需要的归一化矩 `E exp(-eta(X-L))`。

## 5. 历史复核结果及其解释

每行的“最佳候选”按该组经验 root CE 排序，索引从 0 开始。全部候选结果
保留在 [RESULTS.json](RESULTS.json)。

| checkpoint | incumbent 经验 root CE | 经验最佳候选 | 最佳候选 CE 差 | 最佳候选的 `B_k` | 筛选结果 |
|---|---:|---:|---:|---:|---|
| 1103 | 0.3567384367200306 | 2 | +0.0014206855486028 | 0.1648933351161925 | 0/9，通过者为空 |
| 2207 | 0.3877228101367721 | 2 | −0.0016605221532672 | 0.1673339925997496 | 0/9，通过者为空 |
| 3301 | 0.3929151533758877 | 5 | −0.0009090070965175 | 0.1667471477407821 | 0/9，通过者为空 |

原冻结 menu 中 27 个 validation global CE 全部逐值重现，最大误差为 `0.0`。
当前结果记录 wall time 为 `10.518951445` 秒，CPU time 为 `10.884621` 秒。
离线枚举处理 1077 个 checkpoint/input 组合，generator MAC 为 128240544，
controller MAC 为 140010000；这些是离线评价工作量，不是单次推理成本。

独立复核从保存的 NPZ 重算全部经验矩差、root CE 和上界，与 JSON 最大差为
`0.0`；NPZ 摘要匹配，359 个保存的输入 ID 互不重复。ID 唯一是数据完整性
检查，不能代替独立同分布证明。

最坏情形 Hoeffding 界很保守：半径约 `0.1661`，远大于 1103 组最佳候选约
`0.001161` 的经验归一化矩优势。未通过不等于已证明所有候选总体更差，也
不等于它们永远不可能改善；它说明当前规则与样本规模没有支持所要求的余量。

更关键的是，**这批 validation 已用于历史研究与选择，本轮没有新的独立
holdout。** 表中的半径和筛选结果用于回溯诊断，不能解释为本次新增的 95%
总体改善保证。保留 incumbent 也不能当作模型性能提升、四模态模型完成或
一般 NDU 全局最优的证据。

### 样本规模如何受真实改善影响

若某候选的真实期望归一化矩优势为 `Delta=-E D_k>0`，仅让理论半径小于
这个优势，需要

\[
n>\frac{2d^2\log(K/\alpha)}{\Delta^2}.
\]

这只是半径与真实期望差的量级关系：所需规模按 `Delta` 的倒数平方增长。
它不是保证随机样本必然通过的样本数，也不能把本次样本优势当作已知真实
`Delta`；指定检验把握度时，还要计入经验均值的采样波动。

## 6. 复现方法

从包含本目录脚本的仓库根目录运行：

```bash
python3 -m unittest discover \
  -s experiments/multimodal_output_portfolio/native_joint_20261223 \
  -p 'test_paired_entropic_guard.py' -v
```

独立复核的 6 项测试通过，覆盖相同/更差候选回退、明显改善与并列选择、多
checkpoint 校正、root CE 定义、二项分布假通过概率的精确求和和非法输入。
有限例的精确求和是实现交叉检查，不替代第 3 节的一般证明。

重放使用独立目录，避免改写已保存结果。需要 Git 中已有上述冻结提交；若
没有，先从同一授权仓库获取该提交。以下命令在仓库根目录执行：

```bash
NDU_GUARD_REPLAY_ROOT="$(mktemp -d)"
git worktree add --detach "$NDU_GUARD_REPLAY_ROOT/frozen" \
  6e802aa9b714ecb400f4489b619693816728859d
python3 "$NDU_GUARD_REPLAY_ROOT/frozen/research/ndu_portfolio_20261226/restore_evidence.py"
python3 experiments/multimodal_output_portfolio/native_joint_20261223/reanalyse_frozen_entropic_guard.py \
  --frozen-run "$NDU_GUARD_REPLAY_ROOT/frozen/research/ndu_portfolio_20261226/frozen_digits_entropic/run_01" \
  --output "$NDU_GUARD_REPLAY_ROOT/results"
```

恢复脚本核对原始科学字节与归档分片，guard runner 再核对四个冻结输入摘要。
输出目录必须不存在或为空，已有证据不会被覆盖。新重放耗时会变化，应与原
记录分开保留。当前 runner 使用 Unix 的 `resource` 计量，原记录为 Linux；
跨平台复现需要适配计量，不能把 RSS 单位无条件复用。

## 7. 代码与统计结论的边界

`passes_f64_screen` 是点计算筛选结果，`grants_execution_authority` 始终为
`false`。接近零的比较还需数值包络；未验证的模型误差不能默认为零。本次
全部候选上界明显为正，F64 舍入不是保留 incumbent 的实质原因。

未来的新候选如要获得该规则的同时概率解释，应先冻结全部比较，再使用未
参与训练、调参或历史选择的独立输入，保持预先定义的外部 outcome 与成本
合同。硬预算、完整输出、真实执行成本和目标分布变化仍需各自验证；新增
一个统计筛选函数并不会自动满足这些条件。

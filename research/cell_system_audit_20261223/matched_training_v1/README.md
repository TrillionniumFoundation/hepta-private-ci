# 同 T 的 Uniform / Gaussian 观察器适配器

本包修复先前比较的信息不对称：两核心使用同一原始 T、同一估计器、相同外部声明、四个时间假设与 16 个 nuisance bins。旧 `bounded_uniform_v1` 和历史结果未修改。原 T 的真实拟合与新 D 已在 HeptaRuntime Colab 连续完成，云产物与独立重放见第 5 节。这里不是独立 E、生产接入或 RSI 证明。

## 1. T 能识别什么

原 T 为 seed 920001、1536 条独立单步观测，三类各强制 512 条。其字节身份是 `a58c068e66cf84090d76a5d93feeb98ce97db4aa3bb7fd690bf37f7ea4430efe`，23126 bytes。T 的类频率是采样设计，不是部署事件频率；T 没有 episode 时间结构，也不含 shift profile。

共同结构假设为 `X=μ_e+nZ+ε`，`n=(1,1,-1,-1)` 是既有且两方共同声明的信息；Z 与 ε 独立、零均值，sensor 四坐标同方差且独立。令 `S` 为逐类去均值后的 scatter 除以 `N-3`，`u=n/2`，则

\[
\widehat\sigma^2=\frac{\operatorname{tr}S-u^TSu}{3},\qquad
\widehat\tau^2=\frac{u^TSu-\widehat\sigma^2}{4}.
\]

这是结构模型下的样本矩估计。Uniform nuisance 取 `a=sqrt(3 tau²)`；Uniform sensor 取 `b=sqrt(3 sigma²)`，Gaussian sensor 的尺度为 `b/sqrt(3)`。两边均值及名义二阶量相同，浮点尺度舍入写成 hex 保留。代码用 Python 整数与 Fraction 计算类均值和协方差，避免 int64 乘积溢出或减去均值时的浮点取消。

`sigma²≤0` 或 `tau²≤0` 时明确 FIT_REJECTED：当前正宽度模型不可用；不取绝对值、不夹到 epsilon、不冒充约束极大似然。若未来要支持零 nuisance 的退化模型，须另定义点质量状态，不能隐式塞入当前区间积分。

量化误差敏感度另以每坐标 `1/(2Q)` 推导并记录。它只界定同一有限样本在舍入前后的样本矩变化，不是总体参数置信区间，也不能保证拟合的紧支持覆盖全部未来观测。参数后验不在此包中；过滤器计算的是声明 plug-in 模型的近似后验。

T 不能识别部署事件先验、IID/shared 比例、hold_suffix 比例、shift 幅度或污染频率。故两方共用 `mixed=(1/3,1/3,1/3)`、IID/shared × mixed/hold_suffix 四假设、各 1/4 初始权重；不注入真实 shift 幅度。不导入旧 Gaussian 的 C 概率校准或 likelihood 参数。HOLD-margin=0.100 沿用既有设计，是本轮两方共有且预先固定的策略，不宣称完全没有既往设计信息。

## 2. 正规化支持与背景分支

观察 API 接受完整 signed-int32 字域 K；每个普通量化区间为 `[(k-1/2)/Q,(k+1/2)/Q]`，Q=2^24。现有生成器明确 no clipping，并对越界抛错；本模型不虚构 clipping。端点字也仅取普通区间，Gaussian 尾部不能塞进端点或丢弃。

完整样本空间为 `K^4 ∪ {OVERFLOW}`。核心分布在任一坐标量化越界的联合质量归入 OVERFLOW。合法子域总质量可以小于 1，不作条件重归一化。旧训练生成器的 `abs(code)>=2^31` 拒绝还排除了最小负字；新背景覆盖的是观察器完整 int32 API 域，两者端点差异是明确的模型声明，不会改写原生成器。

背景 `r(y)=2^-128` 对每个合法四维字向量相等，`r(OVERFLOW)=0`。令 `eta=1/(N+1)=1/1537`，是预先声明的模型外观测概率，不是从 T 学到的污染率，也不是频率／覆盖保证。对每个事件与 nuisance，

\[
p(y\mid e,z)=(1-\eta)L_e(z;y)+\eta r(y).
\]

它是全样本空间上的正规化混合。Uniform 和 Gaussian 都使用 Q24 **区间概率质量**；代码为数值尺度乘以共同 `Q^4`，背景相应为 `2^-32`，最后 log evidence 减去 `4 log Q`。没有 density/probability 混用，也不是遇零后才追加 epsilon。

生成语义是：潜事件照常发生并更新理想 first/latest；独立 Bernoulli 分支只替换本次观测。故每个事件的完整混合 likelihood 都进入原七通道矩更新。背景不是 HOLD，不重置 nuisance，也不取消潜在 WRITE/RESET。核心全不支持但背景有质量时，不再从该观测获得事件信息，使用各假设下原有的事件预测分布，目标记忆仍作预测更新。记录的 outlier responsibility 为 `eta*r(y)/p(y|history)`。

精确概率模型对任何合法字都有正 evidence。float64、固定 bin 投影和 Gaussian 积分仍会引入误差；不据此声称 512 步真后验。实际 OVERFLOW 输入原子拒绝并保留旧状态；实现不支持对拒绝符号作 Bayes 更新，科学运行遇此错误保留失败，不继续冒称正确后验。

## 3. 数值与资格

Uniform 沿既有完整 kink 分段三点 Gauss。Gaussian 每坐标使用反射尾部与 log-CDF/expm1 计算普通量化 bin 的概率，再在每个 nuisance bin 上做预定 16 节点 Gauss–Legendre；两个核心的 State contract 含 core、eta、字域和积分规则，禁止同形跨模型状态混用。

`qualify.py` 不读取任何 T/C/S/D/E 数据，检查：

- 96 个确定性笛卡尔样本的解析样本矩 `sigma²=1/62, tau²=2/31`，以及零 sensor／负 nuisance 的明确拒绝。
- 小合法字域逐字求和，加独立解析 OVERFLOW 质量恢复 1；分别核对两端点，防止丢尾部或错误 clipping。
- 每核心独立枚举 72 条“时间假设 × bin 路径 × 事件路径”，用独立标量卷积 CDF 与字面 MEM 状态机核对两步代理后验、累计 evidence 和目标矩。
- 背景仍驱动记忆预测；eta=0 核心支持外拒绝；实际 overflow／不同 core contract 拒绝且旧状态不变。
- 五个 Q24 Gaussian 标量区间及 18 个四维 bin 积分对照。参考采用独立两点 bin 内密度积分与自适应积分；标量实数积分误差界为 `1/(1080 Q^4 sigma^5)`，不包括浮点误差。观察到的差不是全域数值证明。

资格 PASS：端点／总质量最大差 4.44e-16；两核心的路径后验最大差 6.67e-16；Gaussian 标量最大差 5.31e-10；四维积分最大差 1.88e-9。原 RESULT_v1 保留。拟合／运行元数据字段完善后，最终源码身份资格已另存 RESULT_v2，结果相同，未覆盖 v1。两次均未加载真实 T，也未运行 D/E。

## 4. 冻结执行

新 D 固定 seeds **2026122303、2026122304**，每 seed 六 family 各一条 ×512；两核心各三策略，共六臂。无新候选、无调参、不换失败 seed。Colab 总预算 300 秒，运行器科学时间上限 270 秒，预留保存失败产物的时间。只在所有核心动作完成后评分该条流的理想记忆；任何失败保留 raw trace 的完成掩码和错误，不作填补。

在保持研究相对目录结构的云包中依次执行，所有输出目录必须新建：

```bash
python prepare.py fit --train /path/T_data.npz --output /path/new-fit
python run_pair.py --fitted /path/new-fit --output /path/new-development
```

先前原 T 已仅从其固定 transport 恢复到 `/tmp/hepta-matched-training-fcf2ff80ef6d/T_data.npz`。普通 checkout 可用 `prepare.py restore-t --output /path/T_data.npz`；稀疏 checkout 若缺文件，用 `--transport` 指定同一被哈希绑定的 `025_000.json` 副本。首次恢复因工作树未物化该 blob 失败；随后只物化该 T blob 并通过原始字节身份，无其他分片被打开。

拟合保存原始有理统计量、浮点尺度、训练与源身份和成本。运行保存参数、协议、完整 observation/payload/event、全部动作/values/flags/calls/完成掩码/outlier trace 与成本。source manifest 在拟合及运行首尾核对。Gaussian 积分的额外 CPU 如实记录；同信息与同状态维度不等于同总预算或算法优越。两个新 D seed 也不提供确认性泛化、显著性、RSI 或生产采用证据。

## 5. 实际 Colab 结果与独立复核

本次实际请求 `cell-fcf2-matched-training-20261223-v1` 已成功收集，任务专属 runtime 已确认释放。云端执行一次共同 T 拟合，随后一次固定的新 D，未增加 E、native 调用或重新选 seed。12 条流共 6,144 个事件、12,288 次观察器更新、36,864 个策略动作和 72 个评分行。T 的共同拟合 sensor half-width 为 0.5004023518759859，nuisance half-width 为 0.48484663045294935。

| 核心 | 固定策略 | 平均记忆误差 | 平均目标 J（低为好） | 每步 MEM 投影调用 |
|---|---|---:|---:|---:|
| Uniform | MAP | 0.0436583041 | 0.0482582346 | 2.29996745 |
| Uniform | HOLD-margin-0.100 | 0.0436583041 | 0.0482582346 | 2.29996745 |
| Uniform | myopic own-state risk | 0.0517560566 | 0.0565011693 | 2.37255859 |
| Gaussian | MAP | 0.0145248779 | 0.0194532587 | 2.46419271 |
| Gaussian | HOLD-margin-0.100 | 0.0141560094 | 0.0190811349 | 2.46256510 |
| Gaussian | myopic own-state risk | 0.0145307275 | 0.0193637307 | 2.41650391 |

两核心各使用 3,616 字节持续状态数组，另有 step 计数、共享常数、Python 对象和临时工作区；不把数组计数冒充总 RAM。每核心共 6,144 次更新，Uniform 的 observer CPU 为 7.735353377 秒，Gaussian 为 9.917457113 秒；一个观察器同时服务三个策略，不能重复计算三份观察器成本。D 内部 wall 24.078823955 秒、CPU 23.448260650 秒，T 内部拟合 wall 0.052679455 秒。云包总执行 wall 24.958113662 秒，子进程 CPU 24.234186 秒，Linux child max RSS 65,008 KiB。状态维度相同而 CPU 不同，当前结果不是同总算力比较。

**信息匹配后，先前 Uniform 的表面优势没有保留。** 原 D 使用真实生成器宽度，旧 Gaussian 使用旧拟合，因此原记录只能保留为那一协议的结果。新 D 中 Gaussian 的三个固定策略均优于对应 Uniform 策略。两协议 seed、候选和信息条件不同，不能把两个独立表的差当作单一受控消融效应。

Uniform outlier responsibility 超过 1/2 的观测占 20.73567708%，Gaussian 为 0；两方的平均责任分别为 0.2073568029 与 0.0000101535。按 family 分解后，Uniform risk 在两个 noise-shift family 的 J 分别为 0.1532905008 和 0.1591558710，Gaussian 为 0.0426348176 和 0.0550453569。紧支持的 plug-in 模型在未知噪声尺度下失配，是与这些观测一致的下一步解释；这些诊断本身没有证明全部性能差距的唯一原因。

下一研究应让两个核心共同面对未知尺度、同一先验和同样的持续状态预算，冻结新协议后使用新的 D seed。不可仅把 Uniform 的宽度替换成真实 shift 幅度，也不可把背景责任解释成不需要维护记忆。当前没有依据将 Uniform 观察器升级为默认生产路径。

`independent/check.py` 不导入被比较的观察器、策略或数据生成器。它从原 T 的整数观测独立重算类均值与协方差，用 Fraction 核对共同拟合；从完整 trace 按字面 MEM 状态机重放全部 36,864 个动作，并核对 73,728 个值、73,728 个标志、36,864 个调用成本和 72 个精确分数。共 112,091 项检查通过，评分最大绝对差为 0；另核对 12 个源文件身份、协议、参数和原 T。它验证产物一致性和记忆／成本计算，不声称独立重算 512 步后验或真实任务泛化。

初版复核器使用旧拟合元数据键 `shared_fits`，产生 KeyError；失败报告和初版脚本保留在 `independent/initial_harness/`。最终复核器只校正为实际 `shared_fit_attempts` 与 `completed_shared_fits`，未改变实验、参数、动作或评分。

`cloud/CLOUD_OUTPUTS.tar.gz` 的 SHA256 为 `4031b738512e4a04ff29d154dad94ae0a0ecad7a69bed70103e5a4c28c44bbeb`，172,594 bytes，保留完整 trace、拟合、协议与原始运行日志；13 个归档文件逐个校验通过。`TRACE.npz` 的 SHA256 为 `dc608f502275a23d670fc5f40f3c1c5ce03271d8da1f70eb8a5a4181fa82d226`。训练源、运行源、payload 与云端 release 回执完整保留。仅两个开发 seed，不能据此宣布显著性、RSI 或七类细胞整体闭合。

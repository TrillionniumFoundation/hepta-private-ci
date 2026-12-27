# Hepta Neuron 全模态 NDU 输出组合

日期：2026-12-26。审计基线为 [`26eb2d635916be55600fdd1c47cc4d07d24e2805`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805)。本目录接续已有 NDU、HCSN、联合生成和 HIA 研究，保存本轮实现、推导、完整实验与原生证据。

## 1. 判断与实现方向

**这个思想可以形成明确的训练与推理路线：encoder 产生条件表示和生成初态，Hepta Neuron 承载受控生成状态，全局 NDU 评价联合输出轨迹，控制器动态决定 refinement、资源分配和合法停止。** 训练学习生成动力学及控制策略；推理在一版冻结模型上执行反馈控制。

Merton 的启发在于动态随机控制。真实动力学、联合质量、相关噪声与物理预算决定组合优化。组合 latent 更新、分配计算时间、随机选择动作具有不同的协方差和效用语义；原始文字、波形、像素与视频帧没有统一的线性加法意义。

完整模型、条件性 HJB、停止/reset、三阶段训练与参数梯度见 [MODEL_AND_TRAINING_ZH.md](MODEL_AND_TRAINING_ZH.md)。本轮尚未完成自然四模态大模型训练、连续状态全局最优求解或产品级完整生成回路。

## 2. 交付索引

| 文件 | 内容 |
| --- | --- |
| [AUDIT_ZH.md](AUDIT_ZH.md) | 固定主干、关键源码、历史实验、剩余接口 |
| [audit_inventory.json](audit_inventory.json) | 全仓 Git 路径统计与深读源码身份 |
| [CRATE_PROGRESS_ZH.md](CRATE_PROGRESS_ZH.md) | 全部49个Hepta crate的公开能力、消费方与215个固定源码链接 |
| [MAIN_DELTA_ZH.md](MAIN_DELTA_ZH.md) | 审计期间主干新增40个WSP研究文件的增量核对 |
| [MODEL_AND_TRAINING_ZH.md](MODEL_AND_TRAINING_ZH.md) | encoder 初值、联合生成、NDU 控制与训练 |
| [RESOURCE_AND_MODEL_READINESS_ZH.md](RESOURCE_AND_MODEL_READINESS_ZH.md) | 实际恢复的三份checkpoint、自然bank与当前云入口 |
| [TRAINING_GRADIENT_ZH.md](TRAINING_GRADIENT_ZH.md) | 完整概率梯度、方向反例、144坐标核验及两臂完整结果 |
| [EMIT_CONTRACT_ZH.md](EMIT_CONTRACT_ZH.md) | 随机解码 Emit 与 refinement 的统一风险估值 |
| [ANYTIME_ENTROPIC_ZH.md](ANYTIME_ENTROPIC_ZH.md) | 自适应采样/停止的同时覆盖、误差与信息下界 |
| [theory_anytime_results.json](theory_anytime_results.json) | 最初 384 轮与有限前缀枚举的全部结果 |
| [theory_holdout_protocol.json](theory_holdout_protocol.json) | 留出执行前冻结的单候选协议 |
| [theory_holdout_results.json.gz](theory_holdout_results.json.gz) | 1,152 个新 seed 决策轮和全部比较 |
| [hia/README.md](hia/README.md) | HIA 原生相关二次核、闭式优化与逐例证据 |
| [hia/COEFFICIENT_BRIDGE_ZH.md](hia/COEFFICIENT_BRIDGE_ZH.md) | 从状态／critic／共享扩散导出系数并实际运行HIA |

![有限联合模型中的效率、采样分配和信息限制](ndu_portfolio_results.png)

向量图为 [ndu_portfolio_results.svg](ndu_portfolio_results.svg)，[plot_results.py](plot_results.py) 从冻结结果绘制，摘要见 [figure_manifest.json](figure_manifest.json)。

## 3. 原生生成反馈接线

基线 MP1 接收外部 Q 表，Bellman crate 已有联合 `(outcome, successor)` 经验律。本轮新增 [`joint_portfolio.rs`](../../codex-rs/hepta-ndu/src/joint_portfolio.rs)，对全部合法 refinement 统一估值，再执行一次 owner 状态变更。exact-state 编码绑定 latent、预算、次数、目标、完整 policy/committed plan 和外部 generation context，session/version 则核对执行快照。

合法动作缺支持或 continuation 时拒绝整轮；外部 Emit 必须绑定同一 contract 和 frozen target。新增 [`joint_emission.rs`](../../codex-rs/hepta-ndu/src/joint_emission.rs) 将随机解码 Emit 也纳入同一个联合动作表，以专用零 continuation 终端表达解码后的净效用。其范围是四路 decoder 必完成、质量可随机的研究 profile。

选择动作仅产生 pending 状态，实际 refinement 回填后才可继续，四个 decoder 输出确认后才完成。模态按名字映射，避免 E64/MP1 的 audio/image 顺序差异。结构 work unit、登记 MAC 与 wall time 分开；MP1 总预算 351232、初始化3584、decoder reserve330240、每步refinement8704、最多两步。

独立测试为 [`joint_portfolio_tests.rs`](../../codex-rs/hepta-ndu/src/joint_portfolio_tests.rs) 与 [`joint_emission_tests.rs`](../../codex-rs/hepta-ndu/src/joint_emission_tests.rs)。[`joint_portfolio_trajectory.rs`](../../codex-rs/hepta-ndu/tests/joint_portfolio_trajectory.rs) 从 tanh encoder 初值出发，独立枚举两步分支，执行选择后确认四路 scalar decoder，覆盖早停和两步完成。这些 scalar 通道不代表自然媒体生成器。

原生两个crate测试共248项全部通过：Bellman library 65、NDU library 176、MP1 binary 6、trajectory integration 1。随后修复integration helper的Clippy测试作用域，并保留“两次refinement机会＋第三步Emit”；该target重测、普通Clippy和格式检查均通过。修复后只重测该target，没有重复运行全部248项。

## 4. 统计方法与留出结果

新估值器保留 reward/successor 联合配对，在冻结 target 下为决策轮、动作和样本时刻分配可求和失败预算，支持自适应采样及停止。预算耗尽而排序未分开时，明确保留未解决状态。

最初64个 seeds 发现“最宽区间优先”造成采样饥饿。随后冻结规则：每动作先采一次，再循环“两次选总样本最少动作，一次选仍可能最优的最宽区间动作”，用128个新 seeds 检验。

| 留出场景 | 方法 | 已解决 / 128 | 平均样本数 | 平均真 regret |
| --- | --- | ---: | ---: | ---: |
| 易分离 | 均匀 | 128 | 612.679688 | 0 |
| 易分离 | 最宽区间 | 128 | 486.046875 | 0 |
| 易分离 | 防饥饿 | 128 | 596.375000 | 0 |
| 稀有尾部 | 均匀 | 0 | 2048 | 0 |
| 稀有尾部 | 最宽区间 | 0 | 2048 | 0.1987505205 |
| 稀有尾部 | 防饥饿 | 0 | 2048 | 0 |
| 近间隙联合律 | 三种方法各自 | 0 | 2048 | 0.05 |

新规则相对均匀采样节省 **2.66%**，配对样本差−16.3046875，描述性bootstrap95%区间[−17.6875,−14.8984375]；比最宽区间平均多用110.328125个样本。原最宽区间约21%的节省不能归给新规则。

稀有尾部的 text/audio/image/video 平均采样数：均匀512/512/512/512；最宽区间2045/1/1/1；新规则683/455/455/455。新规则消除了这里观察到的饥饿regret，但仍未解决排序。1152轮中未观察到覆盖失败、regret上界失败或错误的已解决选择；有限实验不代表自然模型质量或无条件总体保证。

两世界信息下界进一步表明：若未知动作恒定返回1，或以0.001概率返回−8，其他完整观察过程不能区分世界，沿每条路径最多观察该动作2048次时，最大错误率下界为 **0.1141509687**。要在两世界均达95%正确选择，必要观察上限至少 **2943**，该数值不是充分条件。延长同一批数据上的计算不会增加新观察。

## 5. HIA 实际结果

| 指标 | 17点枚举核 | 闭式整数核 |
| --- | ---: | ---: |
| 实际原生输出对独立 Fraction oracle | 282/282 | 282/282 |
| HIA操作数 | 300 | 39 |
| ELF大小 | 21928 bytes | 13736 bytes |
| Machine text | 9566 bytes | 2008 bytes |
| 栈帧 | 2608 bytes | 576 bytes |

闭式ELF缩小 **37.36%**。同次中位调用时间为3169.5ns与2600.5ns，但仅一次顺序运行、无warmup、含FFI，不据此主张稳定延迟或全模型加速。另四个精确半格平局通过同SHA原生ELF验证。

在局部Hamiltonian系数正确时，连续最优与网格最优之差不超过 gamma(v0−2cov+v1)/2048。已发现的direct profile是Linux x86-64整数/Boolean标量后端，没有直接暴露floating tensor/GPU；仓内软件浮点是另一实现路线。

新增HJB桥接从明确state、凹二次critic、drift和共享Brownian矩阵导出系数。105组模型的1785个直接HJB网格点与系数展开精确一致；102组合法输入实际调用同SHA原生ELF，全部匹配。2组非PSD和1组整数化超ABI范围在调用前拒绝。该证据补足有限实例的系数来源，不代表已训练critic或跨时间全局最优。

## 6. 复现

完整大JSON无损压缩以满足现有单blob限制；[EVIDENCE_STORAGE.json](EVIDENCE_STORAGE.json)保存压缩与原始字节的SHA。先恢复原文件，科学源码和归档数据的原SHA保持不变。重跑实验请使用独立复现目录，保留原结果与新计时的区别。

```bash
cd research/ndu_portfolio_20261226
python3 restore_evidence.py
python3 -m unittest theory_anytime_tests.py -v
python3 theory_anytime_experiment.py --seeds 64 --budget 2048 --enumeration-horizon 512 --output theory_anytime_results.json
python3 theory_holdout.py
python3 plot_results.py
python3 hia/verify_results.py
python3 hia/verify_comparison.py
```

holdout runner先核对冻结源码摘要，拒绝修改后的算法冒用协议。HIA verify重查保存的原生观测与独立oracle，不代表重新执行HIA；新原生运行方法见其README。Rust验证范围是 `just test -p codex-hepta-ndu -p codex-hepta-bellman-operator`。

## 7. 面向原目标的剩余验收

| 工作 | 必须取得的实际证据 |
| --- | --- |
| 真实动力学与状态 | 冻结生成器的真实联合轨迹；缓存、进度、belief/context充分性；未见状态处理 |
| 自然四模态生成 | 同任务四类实际输出、缺模态条件、联合一致性和完整交付 |
| 随机解码与失败 | 同风险目标的解码估值；真实completion、失败/timeout与成本状态协议 |
| 全模型NDU训练 | encoder/动力学/decoder候选更新，概率律变化与路径导数正确，独立未见数据对照 |
| 完整成本效益 | encoder、critic/搜索、传输、decoder、重试全部计费，与validation选定强基线比较 |
| HIA全模型后端 | tensor/浮点/设备合同与真实全路径计时，控制核和生成模型分别验收 |
| 产品装配 | Agentd provider、持久恢复、实际执行确认和可回滚部署回路 |

已有原语、合成算术例和累计运行时长不能替代这些出口。本轮先关闭可独立检验的执行与数学问题，再按同一证据标准推进自然生成和全模型训练。

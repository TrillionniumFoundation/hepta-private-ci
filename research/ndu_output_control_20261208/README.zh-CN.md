# NDU 多模态输出控制：审计与时钟参考验证

本目录记录 2026-12-08 仓库审计中的新增推导和独立执行证据。
审计主分支基线为 `494689d10dde0883f9140b9ed6c42f1c97833fac`。
这是研究候选，未修改生产执行路径，也未宣布全模态模型或全局优化完成。

最新入口：[全模态生成的研究判断、已验证结果及剩余阻塞](RESEARCH_DECISION_AND_CURRENT_EVIDENCE.zh-CN.md)。各研究有不同的协议和读数准入条件，后续进度以带原身份的证据为准。

## 本阶段解决的问题

把某模态的内部计算进度分配为 `ds_m = a_m dt`，若内部过程具有
Brownian 噪声，则实际噪声幅度为 `sqrt(a_m) sigma_m`。
金融资产持仓模型中的 `a_m sigma_m` 属于另一种动力学。
直接混用二者可能凭空制造组合收益，并选出更差的实际控制。

同时，模态间相互独立本身还不足以推出极点最优；必须检查包含偏好、
环境和共享神经状态在内的完整联合协方差，以及整个 NDU driver。
共享噪声和偏好风险的对冲可以产生真正的内点配置。

## 已执行的参考

运行环境：Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。
结果 JSON 绑定执行脚本的完整 SHA256，并保留随机种子和数值残差。
这组验证没有调用神经网络、媒体编码器或训练过程。

| 核验 | 结果 |
| --- | --- |
| 错误线性噪声缩放导致的实际效用损失 | 0.105 |
| 已声明负相关共享噪声下的内点相对极点优势 | 0.2772001873 |
| 偏好与输出共享噪声反例 | 最优分配 0.25；两端均更差 |
| 正定二次模型与独立 SLSQP 对照 | 28 个实例通过 |
| 主实例 active-set 与 SLSQP 目标差 | 约 8.88e-16 |
| 忽略联合协方差的策略损失 | 0.0596511222 |
| 完整预算、时限、交付与停止 | 9 条路径，0 超限，STOP 只收费一次 |
| 只约束期望成本的反例 | 真实超限概率精确为 1/10 |

这些是指定数学模型中的结果，不是实际文字、语音、图像或视频质量提升。
例如负相关系数 -0.8 是显式模型条件，不能据此声称真实模态具有负相关。

复现：

```sh
python research/ndu_output_control_20261208/portfolio_clock_reference.py \
  --output /tmp/portfolio_clock_results.json
```

`portfolio_clock_results.json` 是本次独立执行结果。结果包含精确有理数预算
反例、解析目标、10,001 点和三维可行网格、Monte Carlo 和独立优化器对照。
浮点数界和抽样误差界均不能扩展为未知真实生成模型的最优性证明。

## 与已有研究的关系

- `research/ndu-generation-v4-20261108-986c` 已实现四模态生成器和有限
  entropic planner，本目录不把它们重新算作新增成果。
- `research/non-entropic-recursive-ndu-20261208-456586` 已给出正值域
  harmonic 递归效用和有限精确策略枚举；本目录不把另一个有限样例当作
  一般 NDU 理论已经完成。
- `research/ndu-temporal-fitting-20261208-456586` 的冻结拟合协议考察
  固定调度下的联合分布学习和时序信用，不直接检验动态 NDU 策略收益。

全量路径/字节清单、模块与分支证据审计、真实 Torch/Colab 执行记录，以及
完整状态生成时钟的后续验证将以各自来源和执行身份记录，不能互相替代。

## 条件 continuation 的稳定性增量

`HARMONIC_STABILITY.zh-CN.md` 给出更紧的区间 Lipschitz 常数、精确可达的
TV 误差界、正值对数坐标下的非扩张，以及有限时域策略误差传播。
它明确区分 `E[1/V]` 与错误的 `exp(E[log(1/V)])` 学习目标。
`harmonic_stability_reference.py` 已执行 2,048 个精确有理样本检查和
105 个精确 TV 极值等式。相应结果是数学接口资格，不是 neural critic
已经校准或真实策略已达到这些条件界的证据。

## 全仓进度和跳跃递归扩展

[完整审计](AUDIT.zh-CN.md) 区分源码、资格、真实训练、评价结果与开放问题，
包括已追回的 media-CV 负结果、原 temporal 的 23/24 终点和新数值修复。
`verification/BASELINE_FILES.csv.gz` 是全部 11,575 个 tracked blobs 的
完整路径/字节清单，解压后 SHA-256 由 `BASELINE_INVENTORY.json` 绑定；
`MODULE_COVERAGE.json` 记录全部 40 个模块的 source map 覆盖范围。

[有限跳跃项](HARMONIC_JUMPS.zh-CN.md) 与
[正值存在唯一性附录](POSITIVE_HARMONIC_JUMP_BSDE_WELLPOSEDNESS.md)
给出既有 harmonic profile 的有限强度 Poisson 扩展及适用条件。
参考脚本以 180 个精确有理数案例和五个小步尺度核对恒等式。
first-passage 边界 reset、完整 neural control 和模型质量仍分别验证。

## 总体 harmonic 梯度与有限预算

[独立归一化推导](HARMONIC_POPULATION_NORMALIZER.md) 给出平方倒数的
随机 Neumann 估计、精确二阶矩、独立梯度乘积及固定 K 的尾界。
reference 实际完成六组有理分布、360 组尾项/primitive 和共享样本
反例检查，主审独立复跑的数学字段全部一致。随机工作量和硬预算、
有界偏差和无偏、有限 primitive 和归一化递归效用都作明确区分。

[训练与推理设计](TRAINING_AND_INFERENCE.zh-CN.md) 具体说明 encoder/初态、
联合 forward law、NDU critic、完整梯度、预算内信息获取和实际推理循环，
并把已实现接口、待资格模块和开放语义能力分别列出。

[真实 sampled 核的时钟接口审查](clock_bridge/SAMPLED_NDU_CLOCK_INTERFACE.md)
及其原始脚本/receipt 保留 40 个 dt=0 恒等、40 个 dt=.5 原生一致性检查，
并保留完整状态不连续和 reset 不满足时间组合的反例。该证据支持有限
动作核接口；没有把小步插值或一项局部梯度对照当作连续时间模型资格。

## 真实生成器 harmonic 资格与下一层数学边界

[封存候选与复现命令](../../experiments/multimodal_output_portfolio/harmonic_root_qualification_20261208/README.md)
将完整 encoder、sampled core、四输出头的 reciprocal 梯度 D 接到独立 K=12
归一化。完整 63×17 文本 law、真实媒体编码及 mixed-law score/transport
分别审查；源码、四祖先、新 Colab 与备用 ai395 环境均已锁定。
[ai395 完整结果](../../experiments/multimodal_output_portfolio/harmonic_root_qualification_20261208/RESULTS.zh-CN.md)
现已完成五部分独立资格和完整留存核验：136 个实际粒子、272 次 core
转移、544 个真实媒体文件；全部 1,702 个原件共 511,173,876 字节已逐一
核对。382 份科学 JSON 原件均已回传并发布。原 Colab 任务仍独立保留
UNKNOWN，没有混入此结果。该资格不含 optimizer、learned critic 或 actor，
也不宣称两步一般递归控制或模型质量已经改善。

[严格正值 helper v2](clock_bridge/HARMONIC_BOUNDARY_V2.md) 保留 v1 全部证据，
仅修复 harmonic 返回域并完成九项独立边界检查；它没有重跑或替换 v1 的时钟实验。
[core score 常数 baseline](HARMONIC_CORE_SCORE_BASELINE.md) 给出分量 covariance
界和完整梯度方差反而上升的精确反例，当前封存 D 仍为 baseline=0。
[critic value 与梯度](HARMONIC_CRITIC_VALUE_AND_GRADIENT.md) 给出 C1 充分条件、
value 校准不能推出 encoder 梯度准确的反例，以及纯 survivor LR 二阶矩可能
发散的解析边界。三类结论均有自己的适用范围，不能互相代替。

## 原始输入到可控制状态

[encoder 控制充分性](ENCODER_CONTROL_SUFFICIENCY.zh-CN.md) 给出状态压缩
保持合法动作、STOP、偏好和 controlled pushforward law 时的精确 Bellman
等价，并推导正值 harmonic profile 的近似策略损失界。独立 reference
完成 128 个精确有限模型、2,816 个值/策略等式、12 个近似模型和六项
负向准入；输入碰撞的反例明确说明，多模态张量能够送入 encoder 并不
等于已保留最优控制所需的信息。

## 正即时效用的真实递归梯度接口

[两步递归推导](RECURSIVE_HARMONIC_TWO_STEP_GRADIENT.md) 明确区分精确
递归目标、有限内层近似和有限根 primitive，推导完整共享前缀伴随与
条件独立叶子的 surrogate。独立 Fraction/Dual 参考对 J=1..7 的两种
有限 law、五个参数方向精确核对；根代理复跑结果逐字节相同。
原 v1/v2 数学 reference 和原始结果一起保存在
[数学原件包](verification/recursive_harmonic_two_step_math_originals.tar.gz)。
这些是代数及接口资格；新的真实神经两步执行仍须独立封存与验收。

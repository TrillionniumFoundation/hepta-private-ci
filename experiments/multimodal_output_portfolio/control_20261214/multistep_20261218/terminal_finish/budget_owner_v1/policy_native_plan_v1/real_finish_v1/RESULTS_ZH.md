# 冻结学习策略 → 原生门控 → 实际 FINISH：一次真实执行结果

## 已闭合的接口

科学源 [173b34111960085fd056eba01d46629040ffe16d](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/173b34111960085fd056eba01d46629040ffe16d)、唯一执行请求 [ce777f783fcf76b34111cf59b9bc74697c075481](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ce777f783fcf76b34111cf59b9bc74697c075481) 已实际执行成功。未经重新拟合的 FrozenPlanner 决定，经已验证的原始 HIA native 字节检查后，在同一个 live owner 下完成真实 FINISH0；随后一次独立只读审计的10组检查全部通过。

这是旧 development 首个 cohort 的接线验收。原全 FINISH 策略没有因本次集成变成自适应策略，也没有新训练、新内容质量评价或全模态最优性结论。终点是原 MUNI image-flow 的标准化 8×768 特征张量，本轮没有新增像素解码或文本、音频、视频生成。

实际证据见 [RESULT](results/RESULT.json)、[十组独立审计](results/AUDIT.json)、[逐组记录](results/AUDIT_CASES.jsonl)、[实际策略决定](results/POLICY_DECISIONS.json)、[native 回执](results/HIA_CHOICES.json) 和 [真实线性层账本](results/EXECUTED_LEDGER.json)。

## 1. 决策、风险与原生动作

初始 k=0、cap=16、inherited=0、terminal reserve=2、eta0=1。context/noise 与旧 cohort `seed1011101_mean_matched_steps25` 逐字节一致。两个 wrapper 恢复同一 owner，给出完全相同的实际 head 输出，未重新分配预算。

| 候选 | 原冻结 projected value |
| --- | ---: |
| FINISH0 | 0.34290320161274973 |
| 短预算 continue 列1 | 0.32484083804910163 |
| 当前预算选择的 full continue 列2 | 0.3248408380491018 |

预算16仅把 full 列作为可行 continue 价值，与 FINISH 比较；没有让短列与 full 列作为两个物理动作竞争。原策略实际选择 FINISH0。full 列仍表示先到 k1 再按冻结 pi1 选择，不硬映射为 ID2 的直接 to7；证明和有序编码合同见父目录 [DESIGN](../DESIGN_ZH.md)。

实际 native 参数为 `[0,16,3,1,0,-2147483648,-2147483648]`，一次 FFI 返回 ID0。整数只编码候选实际排序，不表示 NDU 数值大小。本例没有执行 full 分支；此前固定16NFE HIA轨迹保留为独立证据。

决定在 FFI 前写入并 fsync，native 意图另外保存。返回后重新核对同一 owner/checkpoint，终端入口仍独立检查预算。算 head 和 scalar gate 均未增加模型计数。

风险采用登记的 NFE 计算时钟，不能与 flow 坐标 u 从0到1混同。支付2调用后的 eta'=exp[-2 log(2)/32]=0.9576032806985737。

## 2. 真实消耗与终端关闭

| 项目 | 实际记录 |
| --- | ---: |
| decoder 进入 / 完成 batch NFE | 2 / 2 |
| sample NFE，batch=8 | 16 |
| Linear 实际 invocation | 72 |
| Linear MAC | 1,097,859,072 |
| native FFI 进入 / 完成 | 1 / 1 |
| 成功策略 prepare，主 wrapper 与别名 | 2 |
| 真实模型路径 | 1 |
| 零新增模型/native工作的拒绝情景 | 6 |

原条件分支执行37层，无条件分支执行35层：两个 context-projection 层只在条件分支运行。因此 invocation 为72，MAC由独立读者按实际维度重建，没有用“一个宏动作”代替真实入口计数。

owner revision0→2，唯一 terminal operation allowance=2、entered=completed=2、status=closed。14剩余额度尚未进入，不是已发生工作；已关闭的同一路径不能再消费它，别名也没有分配第二份预算。完整回执见 [STAGE_finish](results/STAGE_finish.json)。

终点 SHA256 为 `93aa2a3f7d60b266af006d12215d7c605a52762a61fb15daabd9259be32ca87f`，与旧 FINISH0 数组逐字节一致；原 noise/prefix 保留。75项权重与旧绑定一致，generation RNG 未变，原 forward 恢复。

## 3. 独立检查及边界

10组覆盖冻结源/native准入、原观测/checkpoint、70位 Decimal head/risk、一次有序 native 选择、终端账本、原终点/前缀、真实入口/完成/MAC、原两条 decoder field trace、风险/别名/stale/关闭后复用拒绝及权重/RNG/无新拟合。

实际 head 与独立算术和旧 trace 的最大误差为2.83395053999251165e-17；风险时钟误差为5.30997302809798147e-17。容差仍为2e-12，未改变。这是一个当前状态的数值接线核对，不是全状态域 critic epsilon 界。

6个拒绝情景为风险重绑定、旧 revision prepare、模拟错误 native ID2 解释、关闭后 prepare、关闭后复用 selected plan、terminal别名复用。模拟错误ID没有额外调用native；每个拒绝均验证 owner及真实计数前后相同。它们不是6次真实FFI拒绝。

独立读者未导入Torch、生产policy/planner或gate，没有模型/FFI/拟合调用，只读取保存观测、参数与回执并独立重建算术。

## 4. 时间、资源及不利观察

科学阶段为2026-12-18 14:30:17.756505–14:30:54.869919 UTC，即纽约09:30:17–09:30:54。source内部wall36.146625774秒、CPU19.682755465秒、peak RSS721,354,752字节；子进程wall37.113427310秒。独立audit0.471084578秒，outer37.717200609秒，均exit0且未超时。

使用已准入的desktop原CPU venv：Python3.12.3、NumPy2.4.6、Torch2.14.1+cpu、torchvision0.29.2+cpu、Pillow13.0.0、einops0.8.2，单线程，4GiB/CPU100%/nice5。没有重编译native、安装包、改权限或改变张量后端。

| 独立试次 | 新batch NFE | source wall秒 | source CPU秒 |
| --- | ---: | ---: | ---: |
| 前次固定HIA continue1→continue6→FINISH | 16 | 24.035542707 | 18.712073440 |
| 本次真实冻结策略FINISH0 | 2 | 36.146625774 | 19.682755465 |

本次实际调用更少，但所观察的完整source墙钟和CPU均未下降。两轮包含各自导入、原数据/模型准入及不同检查，不是同时同负载的性能基准；不能把2对16的调用差报告为端到端提速。前次数据见 [固定HIA结果](../../hia_gate_bridge_v1/RESULTS_ZH.md)。

## 5. 原件与累计成本

唯一job为 `1a2898f8c36-774e-598a`，key为 `ndu81f0-learned-native-173b3411-v1`，原生request digest为 `003be222b64f7d521f7b063da5186896d19f6a0c0adfb22a28278eb0f0454374`。start为launched，随后同身份终态succeeded。一次日志读取返回INVALID_ARGUMENT；原回执保留，之后只读同job终态日志，没有科学重放或换key。

[END](execution_v1/END.json) 绑定18个运行源前后hash、6个最终equal-NFE源、旧prefix参考及两个旧FINISH文件，均未变。24件远程非源码原件完整取回，含114,992字节OUTPUTS.npz；NPZ两个chunk使用同一version，逐chunk及整文件SHA/Git identity均匹配。文本批读取仅保证每文件版本，不宣称跨文件原子snapshot。原工具响应、失败日志读取及完整stdout/stderr均保存，见 [RETRIEVAL_AUDIT](execution_v1/RETRIEVAL_AUDIT.json)。

已知continuation/bridge家族费用为旧schema失败2 + 修正continuation16 + 固定HIA16 + 本次学习策略2 = **36 batch NFE、288 sample NFE、19,761,463,296 Linear MAC**。旧失败2没有退款；首个历史未知且future-fenced的job仍另列unknown，不记成0。该家族总计不包括独立encoder、内容采集、拟合或其他历史任务。

本结果支持原冻结head的实际决定经过原HIA bounded gate，使用原权重和同一owner完成标准化特征终端交付。学习效果、内容特征充分性、其他预算/风险/节点上的真实动态路径、跨进程耐久状态及真正多模态输出仍各需独立证据。

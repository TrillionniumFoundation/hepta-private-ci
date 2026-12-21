# 持久 MEM 与 PRED 的公平预算前沿：执行前冻结协议

状态：v2 在主数据生成前仅补充 native ABI 组合语义与成本。v1 冻结原件保留在 `freeze_history/v1_frozen_sources.zip`，修订原因见 `FREEZE_AMENDMENT_V2.json`。正式执行位置、开始时间及 provider 回执由结果另行记录；本文件不预告通过，不把本地冻结等同于外部预注册。

## 1. 这轮检验什么

上一轮已发现：多网格校准能改善 PRED 振荡读出，但首 cue 仍严重失败；history8 的振荡与延迟也更强。上一轮单网格与多网格虽使用同样 256 个样本和一次拟合，却分别对应 2048 和 4928 个训练积分微步。本轮不能再以相同样本数、状态维数或拟合数充当算力相等。

这轮固定一个长度 0.5 的 canonical BE 事件步，不重做调度校准。只检验两个新的机制问题：可观测写入协议下的精确持久寄存能否修复首/最新 cue；占用或增加存储槽之后，动态目标是否退化，以及强历史基线是否已经用更少计算解决问题。

旧证据已由原 `storage_v1/materialize.py` 在仓库外恢复，68 个原文件 SHA 全部匹配。本轮不修改或重新运行旧训练、旧 native probe。前驱为 [上一轮协议](../../temporal_resolution_study/calibration_followup_v1/PROTOCOL.json)、[上一轮结果](../../temporal_resolution_study/calibration_followup_v1/RESULT_ZH.md)和[组合与 RSI 协议](../../CELL_COMPOSITION_AND_RSI_PROTOCOL_ZH.md)。

## 2. 输入、门控和目标

每个事件包含整数输入 `c∈[-2048,2048]`、可观测布尔字段 write/reset。模型可访问同样的全部字段。动态部分消费 `u=c/2048`；非 write 输入仍是动态目标的有效驱动，只对 cue 存储构成干扰。字段来源是冻结数据生成协议，**不是模型预测的注意力或记忆门控**。

初始状态清零。每个事件先 reset，再处理 write，最后读出。first 寄存只接收本次 reset 后的第一次 write；latest 寄存每次 write 时执行自己的 reset+write。没有有效写入时两值为零，并保留 present 标志。当前 HIA native 已占用的 WRITE 会拒绝；本参考模型的 latest 是明确的复合操作，不声称 native 已有单次覆盖、事务原子性或 owner 接线。

若将该机制接到当前 HIA，必须是**两个独立 width=1 实例**，first/latest 分别拥有自己的 generation、epoch、revision 和 sequence。一个 width=2 实例的 RESET 会同时清除两个坐标，不能只替换 latest 并保留 first。本轮 Python 数组没有模拟这些完整 header，也没有证明双实例提交或 reset+write 的故障原子性。

训练为 8 事件，即时长 4。256 行中，偶数行只在事件 0 写入；奇数行为独立概率 write=.35、reset=.15 的序列。所有初始事件均 write=true、reset=false。测试使用 256 条全新值序列、8/16/32/64/128 事件前缀，施加四类门控：单首 cue、训练分布重复写入、未见 burst/reset 周期、未见稀疏写入/reset 周期。各类共享同一值序列，便于配对，也因此不能把各类和各时长当独立重复。完整生成公式见 [PROTOCOL.json](PROTOCOL.json)。

五个目标是精确连续低通、精确连续振荡实部、两时间单位延迟、reset 后首 cue、reset 后最新 cue。两个滤波器固定 lambda=.5、omega=0/1、drive=.5。MEM reset 不清除动态滤波器；记忆遗忘与外部动力学事件不能混同。五个目标均接受短窗监督；本轮不是未见任务学习，也不是 RSI。

## 3. 固定十个候选

| 候选 | 数值槽 | 动态部分 | 持久部分 | 用途 |
| --- | ---: | --- | --- | --- |
| pred8 | 8 | 原四个二维 BE block | 无 | 原 PRED 参照 |
| pred8_gated | 8 | 两 block 接全输入；两 block 接 write*u 并响应 reset | 无不衰减槽 | 排除只有 MEM 获得门控的误解 |
| diag8 | 8 | 原八个衰减率 | 无 | 低通强基线 |
| history8 | 8 | 最近八个输入的 ring buffer | 无 | 振荡/延迟强基线 |
| history7_initial | 8 | 最近七个输入 | 原始事件 0 值，忽略后续 reset | 原首 cue 基线，更新任务可能失败 |
| **pred6_mem2** | **8** | 前三个二维 BE block | first + latest | **主候选，真实减少一个 PRED block** |
| diag6_mem2 | 8 | 前六个衰减率 | first + latest | 低通对照 |
| history6_mem2 | 8 | 最近六个输入 | first + latest | 同槽、相同显式 MEM 的强基线 |
| pred8_mem2 | 10 | 完整原 PRED | first + latest | 增加两槽的容量/成本前沿 |
| history8_mem2 | 10 | 完整 history8 | first + latest | 同样增加容量的历史对照 |

所有算法具有相同输入权限。pred8 忽略门控是固定实现的消融；pred8_gated 和带 MEM 的历史对照显式使用门控。这里不声称穷尽门控 RNN 或最佳历史压缩器。

前八种候选有 8 个数值槽、45 个 affine head 参数；后两种为 10 槽、55 参数。MEM present flags、history cursor、公共事件时钟单列。PRED/diag 的实际 host 状态为 float64，history 为 int16，MEM 为 int32；相同“槽数”不代表相同字节。具体状态、head、训练 scaler 和回放字节必须保留。

## 4. 拟合与干预

全新 seed 固定为 2026122141–2026122148。每个 base 候选每 seed 使用相同 256 行、一次五输出 ridge，alpha=1e-4，仅使用训练均值/标准差，共 80 次拟合。没有搜索 alpha、时间尺度、候选子集或最优 W。执行顺序按 seed 循环平移，减轻固定先后顺序的计时偏差。

五个 MEM 候选各保留 `erase_mem` 干预：冻结 W/偏置，只把读出时两个 MEM 坐标置零。它检验已拟合头是否使用寄存；没有重训，但额外读出和拷贝计算记录在独立账本。

另预声明 `pred8_mem2__routed`：三个动态输出使用原 pred8 对应头列，两个 cue 直接读寄存。它没有学到门控或路由，是接口语义已知的工程组合。该路径复用既有训练，不新增拟合；实数动态输出应与 pred8 相同，float64 允许舍入级差异。它不可替代主候选的全目标学习读出，也不可据此声称学会长期记忆。

## 5. 窄机制证明与边界

first 从零开始，reset 清空，未 present 时 write 复制 c，其余事件保持。对任意固定有限事件序列归纳，寄存恰为最后 reset 后首个 write 的整数载荷。latest 每次 write 清空再复制，故恰为该区间最后一次 write 的载荷。Q24 对应码是 `8192*c`，在 ±2^24 内精确可表示。结论依赖门控正确、复合操作完成和容量充足，不推出自主写入策略或 native 事务语义。

组合采用无反馈的直积状态 `(x,m)`，fast 仍为 `x'=M x+G u`；MEM 只进入读出。因此 pred8_mem2 的前八坐标与 pred8 相同，本轮逐条件检查。**这不保证联合拟合头的动态风险不变**：有限样本、相关特征和 ridge 可改变 W。固定动态头的路由只给出较窄的输出保持控制。

固定 8 槽的 pred6_mem2 改变了 PRED 基底，不满足同 fast state 条件。振荡/延迟退化若出现，就是实际容量代价，不能用十槽结果遮盖。统一收缩的早期 cue 衰减推论不能套给 hold 增益为 1 的 MEM；root 的独立 coupling theory 检查也不能替代任务实验。

## 6. 指标与统计单位

NMSE 分母采用已知输入分布、固定门控下的条件总体二阶矩。输入零均值，方差 `2048*2049/(3*2048²)`；滤波器用精确脉冲响应平方和，延迟用输入方差，cue 用输入方差乘 present 比例。测试集均值/方差不用于校准或选择。

`all_long` 为四类门控乘四个长时程；另保留 `heldout_gate_long` 和 `single_long`。先在每 seed 内取条件均值/最坏值，再跨八 seed 报均值、样本标准差、配对差和改善 seed 数。前缀、门控家族与 native 调用均不是新的独立单位。不宣称统计显著或独立真实任务收益。

严格成功线：主候选在**每个 seed、每个长条件**的首/最新 cue NMSE 都小于 1e-4；未达到就保留失败，不换候选。动态目标逐项报告对 pred8 的 paired 平均增加；0.01 是描述性容差，不能当成总体非劣效证明。history6_mem2/history8_mem2 无论胜负都报告。

## 7. 成本前沿

不通过无用 padding 或丢输入凑“同算力”。逐候选记录实际数组表达式的逻辑乘加、状态写入/读取、转换、门控、flag、ring cursor、读出 dot 形状与数目。这些计数来自执行算法，**不是硬件指令、FMA 或能耗测量**。

rot 每二维 block 每事件六乘四加减；diag 每坐标两乘一加；history 是真实 ring 写入，不能填零计算。MEM 保持不重写 payload，reset/write 的赋值与 flag 按真实事件计数；latest 的清空与复制均收费。batch 共用 cursor 的实际次数单列，独立序列部署的 cursor 成本也保留。

读出记录乘加与 wall/CPU。拟合记录 Gram/rhs/bias dot、normalization 运算、LAPACK solve 维度/RHS/调用数；未实测的 solve FLOPs 标为未知，不填零。回放输入、feature/label/Gram 字节分列。峰值 RSS 包括 NumPy、批次、快照和 IO，不能当裸 cell state；逻辑持久字节另记。

完整账本保留所有指标。描述性 Pareto 表使用风险、状态字节、最长时程乘加、写入/门控/cursor 四维，在全部预定 base 候选上计算。它不视不同运算为同硬件时间，不从测试前沿选择新主候选。输入转换、训练和搬运虽不在这张四维投影中，仍在完整账本。

### 7.1 当前 native ABI 的单独成本投影

以下字段均前缀 `projected_hia_`，与本次真实 `native_calls=0` 分开。它们是明确调度策略下的未来接口账本，不是已执行 HIA 的性能结果。

| 项目 | 每个 width=1 实例 | 两个独立实例 |
| --- | ---: | ---: |
| checkpoint | 64+4=68 B | 136 B，含 128 B 元数据 |
| workspace/command | 64+4=68 B | 同时保留为 136 B |
| output | 80+8=88 B | 同时保留为 176 B |
| 顺序调用的 ABI 活跃缓冲 | 本次调用 source68+workspace68+output88=224 B | 两 checkpoint136+单 workspace68+单 output88=292 B |

292 B 不含语言对象、owner 数据、额外提交拷贝、回执 IO 或事务恢复，不能称完整组件峰值。完整 PRED 的 native 状态/训练也尚未纳入，不能把这列当全系统原生成本。

投影固定为稀疏事件调度，不在无事件期间派发 HOLD。每次输入 reset 对 first/latest 各 RESET；每次 first 新写入派发一次 WRITE；每次输入 write 对 latest 先 RESET 再 WRITE；每个读出 checkpoint 对两个实例各 READ。命令数为 `2*reset + first_new_write + 2*write + 2*读取序列次数`。输入 reset 与 write 同时出现时，代码中的 latest 两次清零均保留并计费，不事后合并。每条预计成功命令分别累计 source68/workspace68/output88 字节。双实例独立 epoch、请求及故障恢复仍须由后续原生组合资格关闭。

## 8. 执行与验证

只用已安装 NumPy 和标准库，不联网安装。优先云端的 readiness 已由 root 核查：Colab 原 coupling job 状态未知，Kaggle 凭据不可用；本轮独立主实验在冻结发布后允许 ROG CPU fallback，不复派原 coupling job。`--execution-location` 是操作者标签，云端主张另需 provider 回执。CPU/NumPy 不会升级成 HIA/native 证据。

运行前校验 SOURCE_FREEZE 全部哈希并显式传入其 SHA。输出目录必须新建。每 seed 保存原输入/门控、训练特征/标签、读出头、全部条件特征/标签、误差、计数及单例完整 MEM trace。按 seed/科学条件分包，单文件小于 480000 字节。

独立 [verify_fair_budget.py](verify_fair_budget.py) 不导入主实现、不重拟合：用 complex 标量递推、直接历史索引和另一种 cue 扫描复算特征/标签；验证保存 W 的 ridge normal equations，再复算误差、摘要、状态计数和原文件哈希。它是实现交叉验证，不是泛化证明。

# main 推进后的固定快照补查

日期：2026-12-28，America/New_York。比较范围固定为
`a09f6a410113eea200c5d4651d1c61d8dc7e0fea` →
`c581a583440d243e9f045c5f5898856ff8d946ac`，终点 tree 为
`912c27cef411c7e7e0efd9b7b794af5d0df2d732`。

**期间新增了实质 HCSN 研究，不只是 merge 或清理；新增内容没有改变本轮三档父模型、Cell/Neuron/PFT 原生合同或角色源的既有身份。** 原三档结果继续对应其冻结源码和执行 profile。新增扫描器、振荡算子与编码任务应分别评价，不能并入本轮通过数。

main 在检查期间仍有其他工作合入，主线程随后观察到
`bb54ec530385cf6ae8414516454d8888d134b51d`。本补查没有扩展到
`c581a583` 之后；终点是检查快照，不是停止其他工作的最终 HEAD。

## 1. 实际覆盖

[固定比较范围](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/a09f6a410113eea200c5d4651d1c61d8dc7e0fea...c581a583440d243e9f045c5f5898856ff8d946ac)
有 **6 个提交、41 个变化路径，全部为新增，没有修改或删除已有文件**。起点是终点的祖先。

本次完整核对变化路径和关键 Git tree/blob 身份，按 `git show` 原始字节保存了
36 份新增 Markdown、JSON、Python 文件，共 256,555 字节；定向审读主要说明、
已有资格摘要和关键扫描、训练、选择入口。另 5 项为归档、图形及 NPZ，未重算
其轨迹。文件抓取不等于所有内容均完成语义审查。

未切换当前研究分支，未修改冻结报告、FINAL_REVIEW 或模型代码，未运行测试、
训练、ODE 积分或 GPU 评价。这是固定区间的增量补查，不是新的全仓重审。

## 2. 既有模型与合同完全不变

| 路径 | 两端相同的 Git tree/blob |
| --- | --- |
| `codex-rs/` 全部原生源码 | `783ff0acc9bbb8b7323cf9403fda3ee2b4754878` |
| `docs/` | `4addc77c1d211d578e337d5519413cb85a6ca4d2` |
| `tools/hcsn/direct_stem_20261227/` | `044ad4ea055b185a07070e3c8763fd4992e9da34` |
| `tools/hcsn/foundation_20261227/` | `de7ac9c91984ce2eb778b4b46952e9e9cd04978a` |
| `codex-rs/hepta-types/src/cell_role.rs` | `b199071fc551314263d1904c537c83bae3e5084b` |
| `codex-rs/hepta-learning-artifacts/src/pft_parameter_shards.rs` | `0d85e9f710ca1d6f7f1244eb573aebee4f4b9c1c` |

本区间没有改写 Neuron/Cell 的 Rust 合同、普通 provider 接入、PFT shard V1
容量合同，或本轮使用的 direct stem/checkpoint reader。角色源两端均为
**22,522 字节**，SHA-256 均为
`2f9378c1211a14c4f52aee8944374d27f7231ef77e4f7de35500dcc5ba594ae6`。
source_v4 的角色 pin 仍匹配这份后续 main 快照；多一个 LF 的旧捕获仍不是 Git 原件。

本轮 episodic-memory 代码和三档回执属于独立研究分支。没有将下面的新模块
自动接入已冻结的三档前向，也没有将原 15/10/9 项结果重标为新执行器的成绩。

## 3. 实质新增一：线性工作量扫描与完整序列 BP

`7c552b3f` 新增
[`linear_work_scan_20261228`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c581a583440d243e9f045c5f5898856ff8d946ac/tools/hcsn/linear_work_scan_20261228)。
对同层速率不依赖旧状态的 triangular renewal 递推，成对前缀算法使每批次、
每坐标的组合数满足 `C(n)=n-1+C(floor(n/2))<2n`，并行阶段为 `O(log n)`。
新增 `LinearWorkStem`/`LinearWorkBlock` 是显式执行变体，没有修改原 HCSNStem。

[保存的资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c581a583440d243e9f045c5f5898856ff8d946ac/research/hcsn_continuation_20261228/scan/results/local_v1/QUALIFICATION.json)
为 `status=passed`、80 项检查通过；记录环境为 Python 3.12.16、Torch
2.16.0+cpu。涵盖 F32/F64、奇偶长度、非连续布局、系数与初态梯度、方向差分、
多层梯度和续算。这里引用已有结果，没有重跑。

手写完整序列伴随仍是 BP/BPTT，使用 `torch.autograd.Function.backward`，
只支持一阶导数；不能计为本轮无反传权重编辑。浮点重结合也不是原 sequential
profile 的逐位等价替换。现存 benchmark 仅为一个 `[2,128,64]` 形状、每臂
一个正式样本的 CPU 开发 smoke，没有该快照内的正式 GPU 扫描成绩。

**对冻结报告的补充：** 原便携扫描 `O(T log T)` 的描述仍适用于所用旧路径；
不能将它扩大为该新快照内所有 HCSN 扫描实现的工作量。`O(T)` 候选现已存在，
接入仍需独立的数值、设备、成本与状态身份资格，不能沿用旧三档测试证明。

## 4. 实质新增二：自主周期、边界事件与相位导数

`ec7e415c`、`8fb0efe4` 新增
[`oscillatory_continuation_20261228`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c581a583440d243e9f045c5f5898856ff8d946ac/tools/hcsn/oscillatory_continuation_20261228)
和运行原件。它复用既有 Call/Risk 二状态自主场，补上事件时间修正、闭周期
隐式导数、相位协向量和有限次返回响应。

[资格 JSON](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c581a583440d243e9f045c5f5898856ff8d946ac/research/hcsn_continuation_20261228/oscillation/results/QUALIFICATION.json)
保存 `passed=true`、21 个通过检查，另有 16 项已保存的执行复核。记录周期约
21.0630535202、横向乘子约 0.5188286885，保留 129 次 IVP 与 225,066 次
RHS 回调，包含预定无完整返回负例。这些不是此次补查新执行的工作。

其范围明确：固定边界、真实数据行和训练更新均为 0、没有硬重置，也没有精确
周期存在的区间证明、一般多层网络稳定性或语义任务结果。这扩展了动力学算子，
不替代本轮事件 stem，不自动关闭角色技能、完整大模型 HIA 或整体 RSI 条件。

## 5. 实质新增三：HAR 编码任务与冻结选择门

`b7ecdd17`、`2b4dc1a6`、`c581a583` 新增
[`event_encoder_task_20261228`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c581a583440d243e9f045c5f5898856ff8d946ac/tools/hcsn/event_encoder_task_20261228)
及 [协议/数据清单](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c581a583440d243e9f045c5f5898856ff8d946ac/research/hcsn_continuation_20261228/encoder)。
任务为 UCI HAR 九通道、128 时点、六分类，清单记录 5,646/1,706/2,947 个
训练/验证/测试窗口，明确训练归一化和主体隔离。

协议安排七组、三个 seed：HCSN 全模型、固定主体训练头、固定主体解析头，
以及 GRU、Transformer、LIF、原输入统计解析头。HCSN 是宽 64、两层、
35,078 参数的新小模型，不是三档已编辑 checkpoint。梯度组使用 AdamW/BP；
两个解析头组使用 CPU F64 岭回归，不能把整套比较称为无梯度构造。

已核对 `selection.py`、`evaluate.py`：测试前要求全部 21 个配置已有
complete/failed 记录，核对预算、全部候选文件、验证 logits、选择次序、温度、
主体变化及来源/执行 profile，随后才打开测试分割。这是实质评价机制进展。

**此快照的证据边界：** encoder 研究目录仅有 DATA、PROTOCOL 和 README，
没有正式 SUITE、TRAIN、SELECTIONS 或 TEST 成绩；README 提及的 CPU probe
目录也不在该 tree。README 的 `python -m ...event_encoder_task_20261228.run_suite`
所需 `run_suite.py` 在该快照未找到，单独 train/evaluate 实现存在。这是固定
快照的可复现交付缺口，不推断后续提交或其他工作区没有这些文件。

因此不能仅据新代码宣告 HCSN 已在 HAR 上胜出，或已经证明 dense 对真实任务
的质量优势。冻结报告提出的独立对照已有具体实现可衔接，应接续其真实结果；
截至本检查终点，三档泛化和质量优势仍未由这些新增原件建立。

## 6. 对覆盖和结论的最终影响

新增 inventory 记录针对同一 `a09f6a4` 起点的 22,068 条 tracked 路径、
6,034 个分支引用，并记录选定五类文本共 11,958 个文件的逐字节核验。它区分
内容清点和语义审读；不能转写成此次补查重新审读了这些文件或全部分支。

这六个提交让线性扫描、完整序列 BP、条件振荡导数、真实数据比较基础设施
成为已经存在的工作，后续应从这些进度出发。它们没有使冻结的三档零梯度编辑
记录失效，也没有自动关闭原生采用、全模型 HIA、语义 grounding 或持续 RSI。

冻结文件未改：

- `REPORT_ZH.md` SHA-256：
  `8a7b9d7a5a6096dee4f2f44b918c1a7292786b85b188f5b8dd74dc1d3354661f`。
- `FINAL_REVIEW.json` SHA-256：
  `a5253a4eda08fb072cb2db0af6049346ae4d9d4ee47218e0e83d75032c1e2da9`。

变化路径、六个提交、36 份原字节快照和身份对照保存在会话 scratch 的
`research/latest_main_recheck/`。本文件独立补充固定 main 区间，不覆盖或重标
之前的实验结果。

# Hepta HIA 终点风险选择器：实际机器码资格

日期：2026-12-21。四个原始执行事件已完整结束。1258 个冻结输入经过 2516 次原生调用和 2516 次参考 VM 调用，全部值与状态匹配；模型前向、梯度步骤、生产采纳均为零。这是一个新增的解析风险控制通道，模型质量和完整轨迹收益须由独立实验评价。[资格汇总](QUALIFICATION_SUMMARY.json)

## 1. 要修复的结构问题

当前 E6 的终点输出是 STOP=0、负向=-d、正向=d，d=2p−1。只要 d 非零，至少一个提交动作严格超过 STOP。保持 belief 为条件概率时，这个输出族缺少“方向有优势但尾部风险过高”的正停止裕量。修改 p 以制造停止平局，会同时改变概率含义。

本次把固定风险支持目标解析为两个概率阈值，HIA 只负责实际 binary64 字的比较、边界与非法输入拒绝。结构推导见[196 参数风险分析](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3c9487f3a01306035fb74b06761129be06dabc38/research/wsp_head196_risk_structure_20261221_0b80)，独立源码审阅见[终点选择器审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3027529fc52250a971f55f551ca597737cb58cc1/research/wsp_terminal_selector_independent_review_20261221_0b80)。

## 2. 实际支付到精确阈值

已付共同费用为 f，STOP 支付为 −f，方向正确/错误时提交支付为 1−f、−1−f；p 是正向正确概率。固定有限 λ≥0、η：

\[
U_{\lambda,\eta}(R)=R-\lambda(-R-\eta)_+.
\]

令

\[
a=(f-1-\eta)_+,\quad b=(f+1-\eta)_+,\quad c=(f-\eta)_+,
\]
\[
A=1+\lambda(b-a)/2,\qquad \rho=\lambda[(a+b)/2-c].
\]

相对 STOP，正负提交的期望效用优势分别为 A(2p−1)−ρ 和 −A(2p−1)−ρ。ReLU 的单调性、凸性给出 A≥1、ρ≥0，且 A−ρ=1+λ(c−a)≥1。因此 γ=ρ/A∈[0,1)，τ−=(1−γ)/2、τ+=(1+γ)/2。

p<τ− 选负向，p>τ+ 选正向，其余 STOP，平局优先 STOP。λ=0 退化为普通终点选择。概率 p 的含义保持不变。结论仅覆盖给定 λ、η 和这三个终点动作；Continuation Q、η 的选择和全局风险预算另需优化。[完整数学说明](MATHEMATICS_ZH.md)

## 3. binary64 与 HIA

阈值在 Fraction 精确算术中生成，再取 ℓ=ceil_F64(τ−)、u=floor_F64(τ+)。对每个 binary64 p，p<τ− 等价于 p<ℓ，p>τ+ 等价于 p>u。生成器验证相邻浮点数夹持；期望动作独立用三种实际支付的精确期望效用算出。

HIA 接收 p、ℓ、u 的六个 u32 高低字，规范化负零，按无符号字比较非负数，检查 p∈[0,1]、ℓ∈[0,1/2]、u∈[1/2,1]。返回 0/4/5 表示 STOP/负向/正向；非法字段返回 0x80000000 与字段位掩码。NaN、无穷、负值、越界及组合非法情况均覆盖。

入口只有一个无环标量函数、57 个 Core 操作，符合当前至多 64 操作的独立检查 profile。HIA 内部不做浮点效用运算。契约是 binary64 p 所表示的精确数上的有理效用比较，不是逐步舍入的 F64 效用计算。格式域中 ℓ=0、u=1 等未必来自有限 λ 的公式，测试明确将其列为格式用例。[selector.hia](selector.hia)、[生成器](build_inputs.py)

## 4. 冻结案例与原始运行

原协议 SHA：381e925015601a751c9bb8d364b27fa2d4ded245321f620266736f4473e0fb9a。完整 1258 输入及期望执行前固定，覆盖 108 组风险配置、阈值相邻字、正负零、最小次正规数、区间边界和非法字。

其中 1158 个为实际支付效用用例，30 个格式用例，63 个域边界用例，7 个组合非法掩码。初次 512/512/234 分批虽满足案例数量上限，却超过 inline UTF-8 65536 字符限制；首批在创建 context 前被拒绝。执行前改为 400/400/400/58，案例顺序、输入、期望、总数保持不变。原拒绝与两次传输修订都保留；最终修订 SHA 为 5bfddbe539fdbcf0b0be94d4ae43e38c8477cfa58838d1e37d751863ed2974cb。[原协议](PROTOCOL_FROZEN.json)、[最终修订](TRANSPORT_AMENDMENT_V2.json)

| 批次 | 输入 | 原生调用 | VM 调用 | 不匹配 | 原始评价 job |
| --- | ---: | ---: | ---: | ---: | --- |
| 0 | 400 | 800 | 800 | 0 | 1a29aabcf54-d253-62ff |
| 1 | 400 | 800 | 800 | 0 | 1a29aacbdc5-d253-6314 |
| 2 | 400 | 800 | 800 | 0 | 1a29aad486f-d253-632a |
| 3 | 58 | 116 | 116 | 0 | 1a29aadcf56-d253-633b |
| 合计 | 1258 | 2516 | 2516 | 0 | 四个原始事件 |

每批 baseline/candidate 有意使用同一机器码，每输入各调用一次，warmup=0。指标为 artifact_bytes，双方 13728 字节，改进率为 0；本事件只检验功能与限定形式性质，不证明模型质量或训练速度优势。

全部 context、candidate、Core 验证、emit、native 验证和 evaluate 的原始 durable 成功终态、exit0、完整输出及终止信息已核对。下载期间未重新执行科学事件。取回时发生过只读下载等待超时、取消下载单元、本地 ENOSPC 导出失败，均只影响取回过程。[原始测量核验程序](collect_retained.py)

## 5. 独立机器码验证

| 工件 | 字节 | SHA256 |
| --- | ---: | --- |
| canonical Core | 5686 | 8dbb01279e18fea3ad24c518783967da45f092fb129265286297f4941cf13fec |
| 原生 ELF | 13728 | a521885ceac64d01315e873cfc9fce2b9a32060c1494a54b0dac1ebbac54eedb |
| object | 2984 | 51e23d69a52b610b762add0b8393a0e56fc37d4b3fad2dd40a41a13569888cdc |

四批工件相同。HIA direct 后端生成代码，无 LLVM codegen、无外部 assembler，链接器参与最终 ELF。除同实现重生成检查，还对保留的 Core/object/ELF 执行独立模型验证，producer_reemission_used=false。

每批为 361 条解码指令、108 条机器终点路径、6652 个符号步骤、最大观察栈 696 字节。五个保存的 SMT 查询中，调用约束非空为 sat；内存边界、SysV 栈与保存寄存器、所有输入的模型终止、Core 到最终 ELF 的返回/终止/调用者字节一致性为 unsat。四批查询字节一致，公共原件去重保存并逐批核对绑定。[独立验证原件](artifacts/part0/independent_validation_report.json)、[工件清单](ARTIFACT_MANIFEST.json)

结论限于当前 x86_64 无环标量 profile。Python 检查器、Core/x86/ELF 模型、Z3 4.15.4、有效 SysV 调用者及 loader 仍为显式假设。没有提供整个 HIA 语言或完整硬件 ISA 的机器检查健全性证明，也未证明并发、信号、故障、时间或侧信道性质。阈值的效用含义还依赖其可追溯来源及三动作支付契约。

## 6. 成本与完整复现

| 成本项 | 四批合计 | 口径 |
| --- | ---: | --- |
| 评价前 context-bound 工具墙钟 | 13.809240345 秒 | 不含所有外部发现成本 |
| 评价至报告墙钟 | 27.014025019 秒 | 包含参考 VM、原生子进程、报告 |
| 原生子进程墙钟 | 0.962454938 秒 | 已包含于评价墙钟，不能重复相加 |
| 独立验证墙钟 | 8.966502138 秒 | 已包含于相关工具调用，不能重复相加 |

以上是墙钟观测。外部模型 token、模型墙钟、发现墙钟仍未知，full_search_cost_complete=false，未来调用次数固定为 0。不能把未知记为零，也不能以假设部署次数摊销成本。完整历史 cost ledger 只保存在私有包；公开摘要只包含各自 context 的记录。[成本摘要](artifacts/part0/context_cost_summary.json)

完整复现包保存冻结源码、全部输入与期望、原始事件链、40 个取回工件、逐页传输、原生 ELF/object、SMT 查询、全部测量和成本。collect_retained.py 只核查保存数据，不执行模型、VM、native 或求解器。其静态身份和观测结论可重复核验；后处理 CPU 时间是一次观测，复核时需单列新观测，不能覆盖首次成本记录。

接入时先绑定费用语义和风险参数，生成可追溯阈值，再调用此入口；候选仍须通过完整轨迹 PMF 与独立 law 检验，之后才能由权重事务层接受或回滚。charges 字与图中精确累加费用的差异另见[费用语义与误差界](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/3027529fc52250a971f55f551ca597737cb58cc1/research/wsp_fee_state_error_bounds_20261221_0b80)。本次未扫描全部实际费用路径，也未证明全局 NDU 最优或采用任何生产模型。

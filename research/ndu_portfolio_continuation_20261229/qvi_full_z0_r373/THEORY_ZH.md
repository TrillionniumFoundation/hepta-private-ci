# L1：QVI 完整初值、封闭 step 与分段恢复

状态：SOURCE_ONLY。没有编译、执行新模型、运行资格菜单或修改 ordinary ref。

## 1. 父件与目标

本增量固定使用 parent/hcsn_qvi.rs（18,313 B，SHA256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28）和原 parent/capture.rs（4,294 B，7ca3708252675605cde915aaafbf8e3f40b42ab6db64da697c651d5ff72555c4）。两个父件均全文读取，原字保留。

原 forward 在每次循环从调用者 inputs 取得下一帧。新 FullZ0V1::begin 一次复制完整输入、克隆完整 Model，然后所有 advance 操作只使用该对象内部 context。不是只把外部 inputs 改一个参数名：advance_one 和 advance_exact 的类型签名没有输入、模型、回调或外部读取端口。

本版本实现的是完整自有初值与同进程 opaque checkpoint/resume。CheckpointV1 内部私有，不能由任意状态数组伪造，也不能在恢复时换入另一组模型或输入。它不是跨进程持久化 wire format；本包没有声称磁盘恢复、远程迁移、checkpoint 来源认证或跨版本兼容已经实现。

完整可变长 cache 可以作为 Z0 的一部分。这里没有要求、证明或训练固定维充分 embedding。原输入仍是父模型接收的有限 5-vector 序列；原数值模型没有新增媒体 encoder，也没有凭此完成多模态外部 quality、global credit 或 production adoption。

## 2. 完整状态

不可变 context 由 Arc 持有，其内容均为对象自有：

- 原 Model 的完整 Clone：166 参数、softplus gains 和 PhaseFields 缓存均直接复制；resume 不重算 exp、sqrt 或其他派生量。
- 完整 Vec<[f64;5]> 输入 cache。
- final_sequence_length=N。此长度在 begin 冻结，所有分段不可改变。

可变状态包括：

- cursor、ticks 和 step_attempts。
- State：8 boundary + 8×40 active + 8×8 age + 8 escape，共 400 个 f64。
- 4 个 accumulated upper boundary readout 和 8 个 event_count。
- maximum_mass_error、minimum_probability。
- TraceMode 和在 Retain 时保留的完整 Vec<Step>。
- 第一个原生 step Error。step 失败后错误为 sticky，后续 advance/checkpoint/finish 都返回同一原错误；inspect 仍能读取保存的前缀。

Step 包含 400 state + 16 observations + 8 drive + 8 target + 8 velocity + 8 events，共 448 个 f64。完整 Output 的非 trace 部分为 428 个 f64。只保存最后的 400 个状态值不够恢复原 Output。

TraceMode::Omit 不保存历史 trace，但 event、readout 累积和诊断仍完整保留。Retain 的每步状态和观察也保留；checkpoint 会复制已经产生的 trace，不能把这部分成本记成零。

## 3. 原 recurrence 与不变量

令 X=(x_0,...,x_{N-1})，M 为 begin 接收的固定 Model。原程序在成功路径执行：

S_0=M.initial_state()；
P_t=M.step(S_t,x_t)，S_{t+1}=P_t.state。

在每一步，原事件和诊断按 cell=0..7 的顺序更新；然后 j=0..3 按原式更新 accumulated；再克隆 state；最后仅在 Retain 时 push 完整 P_t。本增量逐句保留此顺序，包括 sum/max/min 的调用范围。minimum_probability 与父件一致，只扫描 active 和 age，不扩大成 escape 的新诊断。

成功执行 t 步之后，不变量为：

cursor=t，ticks=t，step_attempts=t；
state、accumulated、event_count、两个诊断分别等于原程序前 t 步的对应对象；
Retain trace 为 P_0,...,P_{t-1} 的完整逐字复制，Omit trace 为空；
context 始终是同一个 M、同一个 X 和最终 N。

证明用程序级归纳。t=0 时唯一 initial_state 调用与原程序相同，所有累计初值相同。归纳步使用相同的原 Model::step、相同旧 state 和 cache[t]，然后执行相同顺序的 f64 操作。整数 cursor/tick 更新在数值工作成功之后，不改变数值输入。没有用实数结合律替换浮点算序。

该证明以同一编译/执行数值环境和相同原生原语为前件。源级相同不替代实际 compiler/native qualification。因此后述菜单要求全部 binary64 words 精确相同，不用容差掩盖编译差异。

## 4. 分段恢复

checkpoint 仅可在 healthy 状态产生。它复制上述全部可变字段，并保留同一个不可变 Arc context。resume 消费该 opaque checkpoint，核计数/trace 不变量后直接返回对象，不重新调用 initial_state、Model::step、归一化或 readout。

对任意预先固定的非负分段长度 k_1,...,k_m，若其和为 N，且所有数值步骤成功，则任意段边界插入 checkpoint/resume，仍保持第 3 节不变量。zero advance 是 no-op；overrun 在任何 step 之前拒绝；完成后的 advance_one 返回 false 且不改状态。

本版本拒绝对失败的 session 做 checkpoint；first error 保留在原 session，可 inspect。因为没有 public snapshot 字段，安全调用者无法注入错误 cursor 或把相同 shape 的陌生模型换入。这里没有恶意内存损坏、unsafe、跨进程字节导入或外部调试器的安全声明。

## 5. 最终长度与最后一次读出

只在 cursor=N 时 finish。前四个 features 用 accumulated[j]/N，N 是最终序列长度，不是最后一个 segment 长度，也不是临时 cursor 的独立分母。后四个 features 使用最终 upper boundaries。

每个 logit 先赋原 bias[156+o]，随后按 feature=0..7 的原顺序执行 feature*weight 后加到 value。没有手写 FMA，也没有调整 head 布局。原 90 head、76 body、常数和 Euler/FIFO 时间核全部不变。

ticks 是离散推进次数；本增量没有另行浮点累加时间。需要物理时间时只能按原 DT×ticks 的合同解释，不能把 resume 或 cache 读取当成新物理步。

all_steps_complete 只表示 N 个步骤完成；finish 仍会拒绝非有限 logit。因此字段不命名为无条件完成，也不把成功推进当最终 Output 已交付。

## 6. 输入与失败边界

begin 先检查 1≤N≤16384 和所有输入有限，然后调用 initial_state。父 forward 对非有限输入是在到达相应帧时由 step 拒绝。本增量明确改变这类无效输入的失败时机：更早拒绝，不能声称无效路径的已支付工作完全相同。

本包的成功等价性针对相同的合法完整输入。finite 5-vector 不是 [0,1] 或其他范围保证；不能从 profile 名字替输入添加数值范围假设。

原 active Euler、remaining-age FIFO、old-age0 在新 boundary frame 释放、event 质量累积、state 容差和 escape ledger 均复用父件。没有替换为连续 first-passage、exact exp(dtQ) 或 HCSNPD01 的时间模型。

## 7. 有辨别力的未执行资格

固定六原输入、固定 AFTER 模型，Omit/Retain 两模式。每组同时跑 original whole、typed whole、typed segmented；compare 覆盖整个 Output 和 Retain trace 的 f64 words。

分段点为 sorted_unique(0,1,7,8,9,N/2,N-1,N)。7/8/9 跨过父 AGE=8 队列的自然边界，中点/末点检查 accumulated、final N、event 与诊断是否丢失。每次 checkpoint 前后保存并逐 word 比较整个公开 inspection，包含完整 model 参数与 cache。

begin 之后把调用者输入副本全部写成 NaN 并丢弃；自有 cache 必须仍逐 word 等于原输入。原输入文件从不修改。此测试检查真实外部读取依赖，不把仅修改函数名字当闭合。

资格候选总计 36 个完整逻辑 forward 路径、2112 个成功原 Model::step、36 次原初态及 readout、104 次 checkpoint/resume。额外 5 个无效输入只检 begin 的前置拒绝，不执行有效 step。完整菜单尚未执行；任何 expected 计数不是 actual。

## 8. 仍未闭合的范围

1. 新接口没有训练参数、减少输入信息、学习压缩、提高质量或改善 NDU 的结论。
2. 不提供跨进程 authenticated checkpoint codec。
3. 不改变生产请求 owner、publication、adoption、预算结算或媒体 decoder。
4. 不证明全局优化、continuous first-passage 或物理预算准确性。
5. 源码已独立 seal/readback；Rust 编译、bitwise 回归和正常 provider 路由均待 Root 独立批准/执行。原 body Colab 未知请求不在本任务中重放。

## 9. 与 latest main 和其它 forward 线路的关系

固定 main 31c70c29434b8b7a9a356b827a359b0cbcb4e429 的 codex-rs/hepta-neuron/src/hcsn_qvi.rs 已整件取得，blob2494aed61430e9b3b712dd669d8b1e8de253cc67，与本父件完全相同。其 lib.rs 为 f3993aa40954e17bd34159393531b00cbcf274ce，本包只在这个最新 before 上增加模块导出；旧缓存lib另存，不覆盖其余差异。

capture.rs 是已封 R372 native-head v2.1 的独立 endpoint harness（前继包a96a81b8dbc8d072940fb431f822449d47b2c53b及be7d6520bd9a4f21facfee8d0f0655e8daa12afc；original COMMIT_PLAN 单列 native capture），不是声称来自 main 某个同名生产文件。本资格复用其固定输入排列，原Model父件以当前 main整字绑定。

当前 main 已有 forward_process_interface_v1、durable_real_forward_v1、initial_state_content_qualification_v1、persistent_context_qualification_v1、four_modal_ndu_joint_v1 等其它线路。本任务不重命名或覆盖它们，也不声称项目首次forward/resume。这里只新增特定8cell/400state原生QVI的完整自有cache/cursor/readout恢复。

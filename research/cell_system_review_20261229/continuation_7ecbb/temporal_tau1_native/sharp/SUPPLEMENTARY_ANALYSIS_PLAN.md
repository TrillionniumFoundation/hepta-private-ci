# S_Q61=2F+1 的独立预执行补充分析计划

状态：**计划冻结；本任务未读取 33 个真实 trace 文件，未执行补充 checker，
未编译或运行新 Rust driver。** 这是原协议之后、针对既有数据定义的理论驱动
补充分析，不是原主终点，也不声称在数据生成之前注册。

## 1. 保留的主验收与材料身份

以下材料保持原样；原主门槛仍是 `S_Q61=4F+4`。

| 材料 | 冻结 SHA256 |
|---|---|
| 原 Rust `temporal_feedback_tau1.rs` | `c05b94183a0f6ed4e75a17d3a985babd906eb0f4d2be69474c790623e686db25` |
| 原 `PROTOCOL.md` | `b8a95b5ad2eca6f76f6b54e0696dc574ec528ec747ef7ea2444415bcf0df59f5` |
| 原 `check_tau1.py` | `3c471a43c10ed1da0f3053aa7557d7f850b5903954abb7e7507e43637599734f` |

补充执行前，由 root 绑定确切原始 trace manifest、原主核验报告、源码 revision、
实际 executable SHA 和这些原始文件的 byte SHA。主核验必须完整通过全部
32 个 main scenarios 及原 7-event negative control，且符合原始构建/执行回执。
已有 manifest 的 emission 状态不修改；原主报告的结论也不修改。

新增补充脚本使用独立常量 `S_sharp=2F+1`。它读取同一批不可变输入，并独占
创建新的补充报告；保留原主 checker 的源文件、常量与运行结果。

## 2. 同一批 33 traces 的全覆盖补充门槛

不筛选 seed、D、schedule 或误差较小的轨迹；不增加或替换原 32 个 scenario。
原 negative control 单独保留身份。缺失、重复、重排、额外文件、非规范整数或
与主核验报告不一致的 byte SHA 都使补充执行失败。

重建的事件时序、配对 dt、neighbor/history index、clamp、hold 和初史扩展与
原协议完全相同。沿用原始 SHA codec 的字节核验前提；所有计算使用整数。
Q61 与可能超过 JSON 安全整数范围的派生量均以规范十进制字符串存储。

每个 active 坐标使用真实误差 `E=|X_A-X_B|`、延迟邻居误差 J 和实际 d=dt，
冻结以下三个局部门槛，其中 `ceildiv(n,m)=(n+m−1)//m` 只用于 n≥0、m>0：

1. 尖锐局部 ceil 界：
   `Enew <= ceildiv(Eold + d*F*ceildiv(J,2F), 1+d)`。
2. 局部整数中心界：令 `z=max(Eold−S_sharp, J−S_sharp, 0)`，检查
   `max(Enew−S_sharp,0) <= (z+d*F*(z//(2F)))//(1+d)`。
3. 超额收缩：检查 `4*max(Enew−S_sharp,0) <= 3*z`。

这些是对每次真实更新的检查；inactive 坐标继续按完整 hold 核对，不算 active
收缩。三个局部门槛各覆盖 **53,767** 个 paired coordinate updates。

每个 scenario 重新计算自己的
`M0_sharp=max(max_i E_i(0)−S_sharp,0)`。负索引历史按原协议重复实际初态，
不产生额外 kernel 调用。对每个实际状态 k，包括 k=0、每个坐标 i，检查

```
m = k // (B+D)
E_i(k) * 4**m <= S_sharp * 4**m + 3**m * M0_sharp
```

全部 **94,360** 个逐坐标包络检查必须通过。event t 仍对应输出状态 k=t+1。
每个完整滑动 B 窗口的 fairness、全部有效延迟及完整 checkpoint hold 都保持
原验收前提。补充核验不要求第 420 个事件已经进入 S_sharp；该要求并非此
有限时域包络的必然结论。

原 7-event negative control 对错误固定 `(1/2,1/4)` 行的反例必须原样保留：
event 6 的 Enew=7F/2、错误界=3F+1、gap=F/2−1。
新的 S_sharp 比较应同时通过正确的局部和全局界，不能删除原错误行反例。

## 3. 输出与失败规则

补充报告独立命名，包含本计划及理论文件 SHA、原 manifest/主报告/各 scenario
raw SHA、主 checker SHA、实际源 revision/executable 身份，以及独立补充脚本 SHA。
逐 scenario 给出完整初始/终态误差向量、M0_sharp、各门槛计数、最小整数 slack
和首个失败位置（若有）。总体列出 33 个输入、原始 13,480 行、主材料所代表的
107,996 次 kernel 调用，以及 **补充分析新增 native 调用=0**。

任一尖锐界失败时，结果标记补充失败，并保留原失败数据和原主验收结论。
不得通过改 S、改初值、换 seed、丢弃轨迹或截短事件数把本版本改成通过。
若发现理论、codec 或实现问题，另建版本并记录变更；原冻结身份与失败报告保留。

全部补充检查通过，证明的是同一批原生轨迹符合新推导。理论的全域性和最优性
来自独立数学证明；这 33 条轨迹不负责穷举状态域，也不保证它们恰好达到 sharp 固定点。
此计划没有新的学习、成本收益、性能或 RSI 评价指标。

## 4. 可选的新 40-event 原生 sharpness 候选：仅设计

拟新增独立文件 `temporal_feedback_tau1_sharp_b2.rs`，采用公开
`TemporalTraceConfigV2::step`。本次未创建、编译或运行该文件。
新候选须经 root 审阅、单独冻结源码/协议/二进制后，才进入原生执行。

- 独立 scenario ID：`sharp-b2-sync-40`；输出 `sharp-b2-sync-40.jsonl`。
- 七个 width-1 kernels，τ=1，generation=1；两条轨迹配对时间、scope/objective/body 相同。
- Config、tick、checkpoint digest 的 literals 与原 driver 保持相同；input digest 的
  case 段使用上述新 ID，其余绑定仍为 `{case}/{track}/{node}/{seq}/{time}/{drive}`。
- 初始 timestamp=1、sequence=1。每节点 A 用真实初始驱动 4，B 用真实初始驱动 0。
- 40 个同步 events，event t 的 clock=t+2，mode 始终 0，neighbor=(i+1)%7，D=0。
- 每节点每事件共同 b=2（原始 Q24 LSB），prediction=0；不使用 RNG、不选择 seed。
- 所有 active 更新只读事件前快照；输出全部双轨 Q61、读数/驱动、own dt、
  sequence/time 和真实 checkpoint digest。后续活动不能被 hold 或早停替代。
- 独占新输出目录；独立 manifest/schema，原 33 条轨迹及其 manifest 不扩容。

预期工作量是 **41 JSONL 行、574 次真实 kernel 调用**：14 次初始化，
40×7×2=560 次普通更新。独立 Python 校验新增 native 调用为零。

新候选的预执行数值门槛为：所有坐标、所有状态 n=0,...,40，

```
A_n = 4F
B_n = 2F - 2**(38-n)    if 0 <= n <= 38
B_n = 2F - 1           if 38 <= n <= 40
E_n = A_n - B_n
sequence_n = time_n = n+1
```

必须观察到 n=37 时 E=2F+2，n=38、39、40 时 E=2F+1。这些 state 对应
timestamp/sequence 38、39、40、41；event 37 才是第 38 次非初始化更新。
数值固定后，n=39、40 的普通更新仍须真实调用 kernel，并按推进后的元数据
独立重算 checkpoint digest。不能要求完整 checkpoint 或 digest 保持不变。

另以实际 state 38 为数学比较原点检验更小整数中心 C=2F：实际下一状态误差
仍为 C+1，但 `C+(3/4)*1<C+1`，形成有限、可达的中心反例。
该重新编号只用于分析既有观测，不重置任何运行对象的时间或序列。

这项候选若获授权并通过，将提供真实公开 kernel 对 sharp 构造的原生观测。
本文件当前只提供可复核设计；数学证明已经给出其精确预测，没有虚构运行结果。

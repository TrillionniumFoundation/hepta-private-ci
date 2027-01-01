# TemporalTraceV2：真实反馈、整数误差界与量化下界

## 已完成的结论

真实公开 `TemporalTraceConfigV2::step` 已完成 32 个主场景及 1 个独立负对照。
随后由根代理运行预先冻结的 Python 大整数与 checkpoint 字节编码 checker，
完整核对 13,480 行、107,996 次实际内核调用，全部通过。原主中心 `4F+4`
保持原样；独立补充分析在同一批不可变输入上验证中心 `2F+1`，也全部通过。
这里 `F=2^37` 是一个 Q24 整数 LSB 所含的 Q61 整数单位。

这将图增益推导接到了现存 Rust V2 的真实双轨反馈。研究对象是七个 width-1
数值状态、共同外部驱动和明确的半增益反馈；七个坐标没有分别实现 PERC、MEM、
PRED、CTRL、VERIFY、ACT、LEARN 的训练算法。本实验没有学习更新、模型训练、
动作执行、种群切换或 RSI 收益测量。

`sharp-b2-sync-40` 原生构造已经完成源码、独立 checker 与根审查的冻结。
**本提交仅保留该候选的理论和源码，不声明其 574 次原生调用已经成功执行。**
其后续运行须单独给出实际 ELF、计算资源和完整轨迹回执。

## 实际身份

| 对象 | 已核对的身份或结果 |
|---|---|
| 构建底稿 | `f8d3c710c68914cb44f01f45e4232b5bcf2cc19b` |
| 原始 driver SHA256 | `c05b94183a0f6ed4e75a17d3a985babd906eb0f4d2be69474c790623e686db25` |
| 最终格式化 driver SHA256 | `fdd649151494bb8474f7b57f3b9b51d730dd115d75588840c7853232bf6a9380` |
| 实际 ELF | 1,446,320 bytes；`062b437563e5d2dba2de0b45a979c3691b36a6f4d27c8385c4854298ca7ee23a` |
| 构建与科学执行 job | `1a2c29dd6e0-49c7-17f98`；ROG，完成、exit 0 |
| 实际科学进程 | PID 1707179；一次执行 |
| 轨迹 manifest SHA256 | `72e922f62f054725212ab685741073362f923e9d99c7b07f66bcfbdf88786937` |
| 主 checker SHA256 | `3c471a43c10ed1da0f3053aa7557d7f850b5903954abb7e7507e43637599734f` |
| 主成功报告 SHA256 | `07c8bcecfc130e26b89baf9ac830c17050e98a490ad27892e864488cc9afab65` |
| 独立补充报告 SHA256 | `8449d0c2d2f7334a707217838e87ffa8fb7d6d2f68e82de66fda35520830b371` |
| 完整执行包 | 6,625,395 bytes；`72e02500a19055397e37f9bc4d833b3965b7854eba24ae12c4d9c6510685a74c` |

构建前后核对了 Cargo 实际涉及的 26 个包的完整源码闭包、控制文件与编译器。
证据对应明确的 f8d 底稿与新增 example，不冒充最新 main 的全仓验证。
从 f8d 到当时 main `299e988a…`，`temporal_trace_v2.rs` 的差异只有构造器说明和
私有 split-genesis codec 模块接入；该公开积分函数没有修改。

## 冻结的主协议

每场景两条轨迹，各含七个真实 V2 kernel。τ=1 微秒、generation=1，
timestamp=1、sequence=1 的初始状态同样通过真实 `step` 产生。
读取 Q61 按向零截断得到 Q24，再执行整数半增益：

\[
d_i(t)=\operatorname{clip}_{[-H,H]}
\left(\operatorname{trunc}_0(X_j(t-\delta)/(2F))+b_i(t)\right),\quad H=2^{27}.
\]

b 是 **[-8,8] 内的原始 Q24 整数 LSB**，不是物理振幅 ±8。
两条轨迹的调度、时钟、拓扑切换、延迟和外部 b 相同，差异来自初态。
本批输入没有触发裁剪，因此不声明已覆盖裁剪边界。

主场景是 seeds `{0,1,17,97}`、最大延迟 `{0,1,3,9}`、同步/轮询的完整笛卡尔积，
共 32 个，各 420 events。同步每事件更新七坐标，轮询每事件更新一坐标，
完整滑动公平窗口分别 B=1、B=7。同步读取均来自事件前历史。
每主事件固定消耗 15 个 SplitMix64 数值：一个 mode，再逐坐标 delay、b，
包括 inactive 坐标。负索引历史重复完整实际初态。
每 active cell 使用自己的实际 dt；inactive 保持整个 checkpoint。
大整数 Q61 保存为规范十进制字符串。

真实递推为

\[
X_i^+=\operatorname{trunc}_0\frac{X_i+dt_i Fd_i}{1+dt_i}.
\]

Python 直接使用任意精度整数，没有复制 Rust 防溢出分解算法。
它还独立重算 config、输入、前序 checkpoint、scope、objective、body、generation、
time、sequence 和 signed 128-bit 状态的字节编码。SHA 在此核对字节身份，
不授予来源认证、执行许可或 Cell owner 权限。

## 完整验收

| 核对内容 | 实际数量 | 结果 |
|---|---:|---|
| 初始化 | 462 | 全部一致 |
| 普通递推 | 107,534 | 全部一致 |
| 完整 checkpoint digest | 107,996 | 全部一致 |
| inactive 完整状态保持 | 80,724 | 全部一致 |
| 本地误差、增益行、有效延迟 | 各 53,767 | 全部通过 |
| 逐坐标全局包络 | 94,360 | 全部通过 |
| 完整滑动公平窗口 | 13,345 | 覆盖 93,415 个坐标检查 |
| RNG 消耗 | 201,600 | 全部重建一致 |

主协议 q=3/4、S=4F+4；从完整初史计算 M0，所有实际状态 k 均按整数交叉乘检查

\[
E_i(k)4^m\le S4^m+3^mM_0,\quad m=\lfloor k/(B+D)\rfloor.
\]

验收没有浮点容差。原生 manifest 仍为 `trace_emitted_not_independently_checked`；
独立主报告另行记录 `accepted_functional_integer_and_codec_checks`，不改写历史状态。

### 真正击穿错误公式的负对照

独立 7-event 轮询场景 A 的第零坐标初始化驱动 16、其他为 0，B 全为 0，
b=0、D=0。event 6 中第六坐标首次更新，实际 dt=7，自身旧误差 0、邻居误差 8F，
新的真实误差为 7F/2。错误固定 `(1/2,1/4)` 行加 F+1 只给出 3F+1，
被真实结果超过 `F/2−1=68,719,476,735` 个 Q61 单位。
正确 dt 依赖公式和主全局包络同时通过。输入、状态、摘要全部保留。

## 新证明与独立补充

整数截断允许加强为

\[
E_i^+\le\left\lceil\frac{E_i+dt_iF\lceil E_j/(2F)\rceil}{1+dt_i}\right\rceil.
\]

令 `S_sharp=2F+1=274,877,906,945`、`z=max(E_i−S_sharp,E_j−S_sharp,0)`，则

\[
(E_i^+-S_{\rm sharp})_+
\le\left\lfloor\frac{z+dt_iF\lfloor z/(2F)\rfloor}{1+dt_i}\right\rfloor\le\tfrac34z.
\]

完整证明见 [SHARP_BOUND_ZH.md](sharp/SHARP_BOUND_ZH.md)。证明先处理实际整数窗口
超额，再放入实数包络。最优性针对所有可达历史的统一吸引／超额收缩中心，
不是最小不变集，也不表示每条随机轨迹都达到非零平台。

补充计划在原协议之后、数据已生成但未读取时冻结，属于理论驱动的补充分析，
没有冒充数据生成前注册的主终点。它先绑定确切成功主报告，再核对全部33个
原始文件及顺序，三个局部门槛各53,767次、包络94,360次，全通过；新增原生调用0。

另行冻结的 sharp-b2 候选采用共同 b=2、同步、D=0，真实初始化驱动 A=4、B=0。
理论预测 A 保持4F，B第38次普通更新达到2F−1，此后数值保持，但 time、sequence、
digest继续推进。预期41行、574次真实调用。该候选独立输出，不能替换原33条轨迹。

## 图与描述性结果

![Actual Rust feedback](figures/temporal_tau1_feedback.png)

阴影为四个固定种子的范围，实线为中位数，虚线为原主协议包络，不是置信区间。
同步每事件七坐标，轮询每事件一坐标，事件横轴没有匹配计算成本。
32个主场景在k=420的七维双轨数值误差都为0。
[DESCRIPTIVE_ENDPOINTS.csv](checks/DESCRIPTIVE_ENDPOINTS.csv) 记录首次完整D+1历史
都数值一致的位置；这是验收后的描述性结果，不是新增门槛。
数值相同不要求输入身份或checkpoint谱系相同，也不替代最坏情形证明。

## 构建、成本与原始失败

| 阶段 | 实际结果 |
|---|---|
| 准备v1，job `1a2c29399d5-49c7-17e2a` | 8个真实内核测试通过、360 filtered；脚本误预期7个，测试成功后外层exit1 |
| 准备v2，job `1a2c297152c-49c7-17e9b` | 核对原8个PASS和源码，继续scoped just fix→just fmt，没有重跑测试 |
| fix/fmt | fix未改源码，fmt仅机械排版，完整差异保留 |
| 最终构建 | 新artifact fresh=false；0.789544s，exit0 |
| 一次真实科学执行 | wall4.991644s，user CPU4.859404s，system CPU0.048033s，wait4 peak RSS26,096KiB |
| 根独立主checker | wall13.906842s，exit0，新增原生调用0 |
| 根独立补充checker | wall8.014948s，exit0，新增原生调用0 |

准备v1第八个是嵌套oracle测试，脚本计数错误完整保留。没有删测试或改原日志。
wrapper上传曾收到内部错误，确认目标不存在后才create-only重试，没有重复科学执行。
最终构建只有既有未使用imbl patch提示。资源值是对应命令及等待子进程的wait4读数，
不能当作模型内存或全研发成本；未观测外部成本保留未知。

## 复核入口

- [原始协议](source/PROTOCOL.md)、[冻结checker](source/check_tau1.py)。
- [完整主报告](checks/primary/CHECK_REPORT.json)、[独立补充报告](checks/sharp-supplement/CHECK_REPORT.json)。
- [完整执行包](evidence/build-and-science-v1-results.tar.gz)：全部33条trace、manifest、实际ELF、闭包与执行记录。
- [控制记录](evidence/CONTROL_RECORDS.tar.gz)：原进程请求、启动、终态、输出及上传异常。
- [交付收据](evidence/DELIVERY.json)：取回、大小、摘要与执行身份。

解包至独立新目录并先核对archive SHA。重建时将最终格式化driver放入f8d checkout的
`codex-rs/hepta-neuron/examples/temporal_feedback_tau1.rs`，使用保留的构建请求。
运行checker时独占创建traces之外的新报告，并传入完整revision与ELF SHA。
`COPIED_INPUTS.json` 的/tmp路径仅表示本次复制来源；本目录相对路径是可移植入口。

后续仍需完成父细胞持久冻结、目标准备与路由切换、真实learner产生并消费下一代、
七类训练模块、learned encoder反馈界，以及完整成本下的多代留出任务提升。
本结果为这些工作提供数值与状态基础，没有将它们标为完成。

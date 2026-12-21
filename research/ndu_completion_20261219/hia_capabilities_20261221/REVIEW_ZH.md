# NDU 输出控制所需 HIA 能力：当前源与实际调用范围

本补审固定 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580` 与 hepta-runtime `7c9ed8d93ea3e5b976375315abef3526135ece5b`。八个直接读取的源码／文档完整保留，逐文件身份见 [SOURCE_IDENTITIES.json](SOURCE_IDENTITIES.json)。这是当前源与本次任务执行证据的对照，没有新编译、安装、部署或大模型运行。

## 1. 当前语言边界

Hepta 的 [hia_opcodes.py](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_opcodes.py) 是闭合的 primitive opcode 合同。其 SCALARS 为 8/16/32/64 位有号和无号整数、isize/usize、bool 与 unit；资源另包括 buffer、chain、readbuf、mutbuf。当前表没有 F32/F64 标量、浮点矩阵算子或 GPU/NPU 神经执行指令。

[hia_schema.py](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/hepta/hia_schema.py) 将最新 primitive Core 明确标为 v9。它新增固定宽度字节内存操作，不能把版本升级解释成已经支持浮点神经运算。当前 [HIA_SELFHOST_CORE_SUPPORT.json](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/docs/HIA_SELFHOST_CORE_SUPPORT.json) 的 scalar_types 也列出同一整数域；其 binary64 应用处理 JSON 数值转换和打印，不是神经网络浮点乘加后端。

这些事实不排除用整数实现定点网络或软件浮点；它们说明需要另行实现、校验和测量相应计算，而不能把已有工具名称或类型序列化当作完成结果。

## 2. 对本项目真正有用的部分

| 工作 | 当前适配程度 | 仍须完成的具体内容 |
|---|---|---|
| admission、预算预留、停止和动作 mask | 整数资源状态与受约束控制流适合表达；本研究已有实际原生 selector | 将真实生成／持久提交／调用开销与同一账本绑定 |
| 策略版本、虚拟预算和真实预算的分别维护 | 有界状态、不可变输入和显式所有权适合表达 | 保存旧策略的坐标、mask、随机数和数值合同，证明程序级复制 |
| 小型 actor 的定点乘加与 argmax | 可作为整数 HIA 程序的明确后继实现 | 量化域、i64 累积界、决策 margin、调用费用及实际 ELF 行为 |
| encoder、decoder、refiner 的完整浮点计算 | 本次仍由 NumPy F64 执行 | 浮点或量化算子、张量布局、批处理、目标设备和训练更新 |
| GPU/NPU 以及四种自然模态 | 当前源文档将这些设备语义列为独立工作 | 实际设备算子与端到端任务结果，不能从 ARM 对象生成推出 |

本任务已保留原生 selector 的最终 ELF、独立行为比对和真实路径；这支持有界选择桥的实际接入。输入 F32 位模式转换为有序整数键的适配并不计算神经 actor 的矩阵乘法。

## 3. 定点 actor 的可检查入口

若后续将一个 96 维、三个动作的线性 actor 改为定点核，应先固定每个通道的量化步长、偏置尺度和输入域。令原分数为 `z_j=b_j+Σ_i w_ji x_i`，量化值满足 `|x_i−x̂_i|≤Δx_i/2`、`|w_ji−ŵ_ji|≤Δw_ji/2`、`|b_j−b̂_j|≤Δb_j/2`，则直接展开乘积得到

\[
|z_j-\widehat z_j|\le \frac{\Delta b_j}{2}
 +\sum_i\left(\frac{|w_{ji}|\Delta x_i}{2}
 +\frac{|x_i|\Delta w_{ji}}{2}
 +\frac{\Delta w_{ji}\Delta x_i}{4}\right)=\epsilon_j.
\]

在同一合法动作集合与并列规则下，若原赢家 j 对每个竞争动作 k 都满足 `z_j−z_k>ε_j+ε_k`，则量化赢家不变。未满足这一条件的状态必须保留为需要实际检查的状态，不能把已经观察到的 margin 当作所有未来输入的下界。

整数累积必须使用同一乘积尺度并使偏置尺度对齐；若逐通道尺度不同，重标定的舍入误差与计算费用需另外推导。还需独立证明 `|q_b|+Σ_i |q_wi q_xi|≤2^63−1`，并保留输入域拒绝和溢出行为。由权重和输入范围推出的定点界不需要在线标签；但域外回退、转换和额外校验的实际开销必须进入完整执行合同。本段是后继实现的数学条件，未声称定点 actor 已编译或获得时间收益。

## 4. 源码进度与当前会话工具不能混同

Hepta [当前实现索引](https://github.com/TrillionniumFoundation/Hepta/blob/a2bc7dd6d479ca667098b83bc4c9fcce87e92580/docs/CURRENT.md) 描述 v9、模块化编译器、显式原生 owner 和十二工具 Runtime 接口的源级整合。其自举、模块、冷启动及目标设备观察均各自绑定原源版本和环境；本文没有重跑或迁移这些观察。

Runtime [HIA 集成文档](https://github.com/TrillionniumFoundation/hepta-runtime/blob/7c9ed8d93ea3e5b976375315abef3526135ece5b/docs/HIA_AGENT_NATIVE_MCP.md) 将默认十二工具和另选的旧十一工具构建合同分开。此次会话实际提供的 HIA 工具元数据为十一项，没有 hia_slot_status。这只是会话中可调用表面的观察，不是一次新的完整 tools/list 或安装 manifest，也不能单凭数量识别已安装构建。

本任务较早对默认 manifest 的查询，仍绑定原 x230 作业；其原进程为 failed/127，配置的解释器不存在，未产生有效 manifest。保留这一失败不能推出 HIA 全部不可用，也不能通过改变查询 profile 声称已安装新编译器。继续编写并执行新原生核前，应取得真实安装的语言、backend、验证范围及原请求终态，或走另行明确选择并资格验证的构建入口。已保留的 selector ELF 和本次实际调用证据仍按自己的身份成立。

## 5. HIA 的时间收益仍须实测

[已发布费用实验](../low_cost_control_20261220/runtime_cost_results_20261221/RESULTS_ZH.md) 的48个独立进程、183,504次测量显示：confidence为0.50828毫秒／请求，HIA诊断桥为0.61643毫秒／请求，后者平均增加21.28%。两个实现生成的已检查载荷与路线相同。该差异包含数据转换、校验、桥接及调用路径，不能全部归因于一条原生指令或推广为 HIA 语言性能结论。

因此有价值的下一步是把实际热点连同必要检查一起缩短调用路径，并保持完整费用账本，再验证质量、路径和时间。用固定预算复制、版本绑定及错误边界来约束执行，有明确工程价值；“全模型原生 HIA 训练”及“端到端更快”仍分别需要对应实现与结果。

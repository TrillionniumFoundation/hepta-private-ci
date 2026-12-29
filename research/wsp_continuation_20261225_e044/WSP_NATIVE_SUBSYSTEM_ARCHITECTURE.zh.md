# Hepta 原生 Weight-Space Programming：实施合同与当前边界

## 系统分工

WSP 的可执行对象是带输入身份和行为验收的编辑程序。Agent 提出状态、参数和动作之间的因果假设；确定性执行层检查程序能改哪些字、实际改动是否在预算内、原 Actor 执行什么动作，以及失败后能否恢复完整原文件。参数名称和模型生成的解释不充当因果证据。

v1–v3 从训练世界编译二次目标，再直接求解读出修改，优化梯度调用为零，仍属于数据依赖拟合。v4 只有五个固定的三偏置程序，不编译 teacher/Gram，不拟合参数；选择仍依赖新的行为评价。两类方法均在封存后检验完整风险目标。

## Checkpoint 与接口

| 对象 | 实际参数和语义 | 本轮执行合同 |
| --- | --- | --- |
| Pocket4 Laya adapter | 2,379 个 F32 参数、六张 LoRA tensor、完整文件 9,988 字节；ACT/ESCALATE 为回答分类 | 48 个实际输入角色、72 行历史 ACT2 缓存、两个 B 字修改、质量拒绝和完整文件恢复 |
| E6 Hepta Neuron | 85 维输入、48 个 tanh 隐单元、4 个输出、4,324 个 F64 参数 | 实际保存 checkpoint 和原 Actor，分别绑定状态图、terminal decoder、mask 和风险目标 |
| E6 原 147 参数 | `w2[:3,:]` 与 `b2[:3]`，其余 4,177 个网络字受保护 | 同目标 Direct/Adam 对照、实际 F64 范数、P641 原生写入与逆向恢复 |
| E6 三偏置程序 | 仅 `b2[:3]`，其余 4,321 个网络字受保护 | 固定菜单、有限图原 Actor 前缀资格、独立选择和测试 |

相同的 tensor 数或层名不建立跨模型语义映射。Laya 六张 tensor 不对应六类 Hepta Neuron 模块；ACT2 的 PRICE32 保留门也不是价格预测收益。

## 编辑与质量闭环

程序绑定完整 before checkpoint、来源版本、dtype、形状、坐标支持集、调用数和资源限额。实际变化为 `Fraction(saved) - Fraction(before)`；先做浮点减法再提升为有理数会丢失边界信息。零编辑保留完整原 gzip 身份。

执行依次确认身份、保存原字节、验证全部修改记录、执行 HIA 写入、读取实际返回缓冲区、物化 checkpoint、评价完整目标、保留研究候选或恢复原字节。P641 在任何写入前检查全部记录；重复/乱序、保护坐标、陈旧 preimage、非有限数及错误长度均拒绝。资格包括合法前缀后接非法记录，验证不会部分写入。

逆向恢复使用原字节和实际修改后的缓冲区。`w + delta - delta` 不保证浮点字恢复，数值列表相同也不保证 gzip 完整文件相同。

## 已验证的原生路径

F32 事务通过官方 HIA 服务执行两次 patch 和三轮各 72 行的质量计算，共 218 次 owned 调用，前置准入另计。基线 ACCEPT、修改 REJECT、实际逆向恢复后 ACCEPT；两个 generation-1 lease 与 owner 关闭，重复观察不产生调用。真实数据资格与早期 synthetic 资格分别保留。

F64 P641 对二进制 64 位词进行整数编码校验和替换。固定 18 类资格和实际 v3 selected_direct 桥接均已执行；它未实现 native F64 矩阵乘法、完整 Actor、风险 PMF 或 gzip。精确范数、科学目标和 checkpoint 物化仍由 host 完成。

实际 v3 桥接只有在 HIA 返回的 34,592 字节网络物化为与已评估候选完全相同的 162,022 字节 gzip 后，才复用原科学结果。该候选风险与调用门失败，因此继续逆向恢复完整 172,222 字节原文件。完整相同 checkpoint 的既有结果复用不增加新的 Actor 调用或测试世界。

Rust MCP/socket 组合资格单独记录。Python 直接调用成功不自动证明 `weight_open`、`weight_call`、`weight_read`、`weight_close` 跨进程路径通过。旧 Rust 二进制与更新后的 worker 包分别记录真实版本。

本轮随后实际完成该组合路径：Rust 二进制对应 `73e12d840c9c9a8c47661c0432483d820b01d010`，9 个 worker 模块逐字对应已发布 `fbc389f659327aaa8bcc04b0be554a7fa1b19bae`，隔离启动入口与输入在协议 `5ed3187cd6ea6c22ae9c871fc399f0380a679849175b2a0b2c5a5e5fbf23c8ff` 中另行冻结。实际 218 次 owned 调用加 4 次 native 准入、4 次 Core 准入完成；71.662945770 秒 wall 后，原 client 与 worker 都有完整持久终态，两个 generation-1 lease 释放、owner 关闭、pending 为零。冷 controller 读取同一原 client；相同 key 改内容被拒绝，新增重放调用为零。

独立只读审计核对 387 个 artifact、459 条生命周期记录、123 次 MCP 调用与 651 个源文件。修改后的实际缓冲区用于 inverse，完整 9,988 字节 adapter 恢复。第一次审计仅因存在零字节 WAL 在 SQL 读取前拒绝；原审计和失败回执保留，另一个审计版本只放行缺失或严格零字节 WAL，使用 immutable 只读连接，并核对主 DB/WAL/SHM 前后字节数与完整 SHA256 一致。它不声称保存了 inode 不变证据，未重跑 native 事务。两次更早组合准备失败也保留：依赖文件缺失与旧二进制路径消失均在 Core/native/owned 调用前终止，随后只恢复了原摘要完全一致的私有副本。

这个完成项限定于真实历史缓存的 F32 事务。它不等于完整模型 forward、新留出收益、F64 Rust authority dispatch 或全栈 HIA 自举完成。F64 P641 和 v3 桥接仍保留上述独立类型和 host 分工。

## 不确定状态与恢复

副作用前写入 durable intent，终态绑定同一 profile、owner、request 和原始 journal。丢失 ACK 返回 UNKNOWN，保留原身份读取，不改 key 重派。新进程遇到原未完成 intent 不自动重写。historical receipt 不断言当前生产模型状态。

该约束覆盖同一稳定 journal/profile/owner，不是对任意新建独立任务的全局去重保证。输入授权来自固定服务根、manifest、源码与依赖身份；Agent 的模型字段不能扩展授权。

## 六类模块的验收接口

| 模块 | 必须绑定的接口 | 局部核验 | 最终质量要求 |
| --- | --- | --- | --- |
| 状态表示 | 坐标、量纲、历史窗口、encoder | 函数保持换基；可达状态碰撞见证 | 新时序数据和风险目标 |
| First-Passage/Reset | raw 到导出表重绑、触界、复位、终止顺序 | 概率行和、非负性、边界和重复 reset | 原 Actor 实际消费更新后的表 |
| Call/Put | 金融双通道、数字终端预测、ACT 分类的语义映射 | 已绑定 payoff 与单位下的恒等关系 | 成本后两通道共同表现 |
| Belief | posterior、sigmoid、观测似然、mass | simplex 和更新一致性 | 独立 law 与未来数据的校准 |
| Continuation Q | terminal、mask、first-argmax、费用、状态 | 实际保存词信任球、动作余量、有限图前缀 | 均值、pooled CVaR、调用三个独立门 |
| NDU | 世界混合、路径费、调用价、风险预算 | 支持目标和 Bellman 占用恒等式 | 完整目标、约束及未来数据 |

E6 费用别名见证说明，固定 encoder 下原 147 参数域不能同时表达两个特征相同而目标动作不同的状态；但已观察见证的 teacher 占用为零，尚不能据此证明根价值损失。解析算子正确、网络表达能力和策略质量需分别验证。

研究候选遵循预声明的选择和独立测试。当前有限实验 `J = mean - pooled CVaR95(loss)/4 - inclusive_calls/100` 尚不包含全部实际硬件、研究、滑点和执行成本。进入 Pocket4 未来验证还需数据连续性、执行补账和时间窗口条件；科学通过不自动启用交易。

# B-only ACT2 缓存：已完成逐字原生资格，保留原质量拒绝

## 已完成的结果

在既有 72 行私有缓存上，冻结 base256→2 与 A64→1，由真实 eager Torch 一次捕获 base 和 A 中间输出。HIA 整数 RN-F32 程序再按 mul(B0,t) → add(base0,product0) → mul(B1,t) → add(base1,product1) 计算两个 logit。没有 FMA，也没有先验假设 scalar dot 等同于 Torch BLAS；真实 B 乘积和三组完整 logits 均经过逐字门。

q2 已可信成功退出。222 个预定案例在 baseline Core、candidate Core、baseline native、candidate native 四路观测共 888 项，全部与 q1 已完成参考输出一致，即 444 次 Core 和 444 次 native。两条 native 路径使用同一编译工件，不能解释为两个独立后端复核。

这是实际缓存 head 的原生算术接线证据。72 行已经用于既有研究，没有新 holdout，没有提升模型质量或交易收益的声明，没有修改 live 模型。

## 阶段与调用数

|阶段|新增模型 head|新增参考 top / RN scalar|Core / native|实际结果|
|---|---:|---:|---:|---|
|q1 捕获|72|0 / 0|0 / 0|base、A、B、head 实际顺序与输出捕获成功|
|q1 首次原生尝试|0|222 / 871|0 / 0|官方输入 schema 拒绝，原失败保留|
|q2 wire 恢复|0|0 / 0|444 / 444|完整通过，继承原 oracle|
|封存与公开准备|0|0 / 0|0 / 0|只读核验、文档与归档|

871 个标量参考包括 436 次乘法、435 次加法。216 个实值案例来自 3×72 行，另有 6 个固定合同案例：输入/输出长度、第二通道 nonfinite、第二通道加法 overflow。失败时初始输出字节保持不变；8 个最终 store 只在四次算术都成功后执行，这不表示 CPU 的 8-byte 原子写。

## 时钟和资源

捕获总 wall 9.048065337 秒，协调器 CPU 2.465172839 秒，真实 72 次 head 捕获段 0.024355811 秒；依赖盘点和初始化另有成本。q1 失败 wall 1.143222169 秒。q2 wall 8.875804455 秒，协调器 CPU 2.201225800 秒，初始化 0.163356073 秒，cleanup 0.002367542 秒。官方账记录 native child wall 0.228575899 秒，evaluation through report 为 6.428993240 秒，child CPU 未单独计量。

这些时钟对应不同工作量与阶段，不能相除得到训练加速比。q2 没有导入 Torch/NumPy，没有重新执行模型、参考算术或 v2；固定缓存能够被独立原生消费者使用。没有据此宣称整数原语比 Torch 快，完整研究前史成本也未被冒称已全部计量。

捕获和原生资格分别使用实际核验的 4 GiB、2 GiB 独立 cgroup，CPU 200%、nice19，外层限时 180 和 420 秒。原生 main alarm 为 300 秒，finally 中取消 alarm 后的 cleanup 单独计时；外层 durable timeout 仍为 420 秒。

## 原失败与最小恢复

q1 在 artifact_context_admission 收到 E_HIA_SCHEMA。官方输入 buffer snapshot 只接受 bytes_hex 或 byte_length/fill_byte；kind 属于输出观察，原驱动错误地把它也放进输入。原 journal 保留 6 对 intent/response，最后 context 拒绝发生在 candidate/import/evaluate 之前。0 Core/native 由 journal、执行路径和数据库共同支持，没有按 wall 时间猜测。

q2 仅删除 222×2 个输入 kind，并将它们重新加入后验证整个对象与原 workload 完全相同。payload、案例顺序、sentinel、期望输出、status、数学 HIA 源均不变。官方 schema-only 前检验证原 q1 被拒、既有成功 RN 481 workload 可接受、修正的 222 workload 可接受；未执行旧 481 例。q2 正式进程开始前又做一次 schema 验证。

旧 capture 仍由原协议验证，没有追溯套用新 q2 协议。410,965 B 的已完成 oracle 原字复用，新增参考算术为 0。原 q1 失败、协议准备时的 JSON 展示大小失败及可信终态全部保留。

## 原质量门

|profile|PRICE32 输入上的 ACT2 logits 字节保持|ACT40 raw 正确数|recommendation cost|v2 覆盖|判定|
|---|---|---:|---:|---:|---|
|original|是|20 / 40|1/2|40|ACCEPT|
|实际 B=0 stage|否|20 / 40|1/2|40|REJECT|
|实际 inverse|是|20 / 40|1/2|40|ACCEPT|

PRICE 门核的是 PRICE 输入行上的 ACT2 两个 logits 字节，不是实际 PRICE forecast 的完整模型输出。控制仅因这一字节门被拒，其他三门通过。原始和 inverse 字节相同、实际工件来源不同，不是两个新算法。

v2 概率和 recommendation 来自既有真实记录，只有全部 logits 字节、推理源、校准 profile 和标签身份相同才复用。本轮新增 v2=0，没有实现原生 softmax，也没有将记录复用称为新校准。任意新 B 即使产生有限 logits，也不自动获得旧 v2 证据。

## 缓存身份与范围

函数缓存绑定全部 72×256 feature 字节与顺序、base 权重/bias、A、列支撑、原 class、实际 base/A 输出、捕获源、数值环境及 materialization 顺序。B 不属于固定函数缓存键，但每件候选仍须绑定完整 adapter/payload 和允许的两个 B 字支持。缓存有效与候选可采用是两个独立条件。

本轮只覆盖三件预声明 profile。B 改字、A/base/输入变化、profile/标签/温度/推理源变化或不完整 capture 身份，都不能继承旧质量结论。未来正式 Runtime quality role 需在管理员合同中强制这些依赖，为新 logits 保持未知或进入另一授权评价路径；不能只把三 profile 白名单放宽为任意 B。

## 证据

私有包 B_ONLY_Q1_Q2_PRIVATE_RAW.zip 为 2,138,806 B，SHA-256 899e70e1163a73e96fd76d94af3eb218f913e257209e4aee19704731bdc59c35，包含 187 个载荷和 manifest：原 q1 包、q2 完整源/结果、官方 journal、SQLite、native binary、measurements、7 个 durable job。全 CRC、每成员原字、before/after 源输入身份均已核验。

q2 journal 共 39 对完整调用。SQLite integrity=ok，最终 leases=0、slots=0。此次走官方 HIA 直接资格路径，新增 owned-slot 调用为 0，不能替代正式 Rust MCP quality role 的接线资格。

native 镜像为 30,496 B，SHA-256 74bd29409ccce0127a121c7ec052cd3389b36447c19d2826dafccb5ef3034f1e。数学程序为 20,843 B，SHA-256 8c56bd7a204a5f15e639e95d6363979ca7ed41f0cdcb7034ef622de5ff7a744c。复用既有整数 opcode 与 RN-F32 前缀，没有引入浮点 opcode、修改语言 ABI 或扩大编辑预算。

公开包不含私有 B 原字、权重/特征/logit buffers 或私人绝对路径。公开派生协议有独立身份，原执行身份仍由私有冻结版本承担。完整 native encoder、base/A 原生计算、v2 softmax、任意 B 的 Torch 等价、通用质量角色、新 holdout、质量提升和生产 adopt 均未在此切片实现。

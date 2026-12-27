# Affine 终态对齐：独立 V3 表示候选

## 状态与边界

这是源数据候选和解析证明。作者没有运行 Core、Z3、native、模型、codec、目标读取或新的资格矩阵。已执行的 Python 只构造 JSON 数据、复制已保存 workload 原字、生成差分并做 AST/compile-only。原 split V2、两个 UNKNOWN 证据和所有原预算保持原样。

原 V2 affine Core raw SHA 为 `b118ba793a7ff6e5a5c02fa9669d6720cdd91bc1c6b1d17bf6811c14197e3e8f`。新 raw Core 为 `core/q13_affine_aligned.core.json`；raw SHA 不是未来服务给出的 canonical Core SHA。本候选既没有服务 admission，也没有正式 lowering proof。

## 1. 原始失败查询揭示的结构

原官方第五查询完整 1,555 B，SHA 为 `cbe8f81dbe9fb4c0b3e70d8814c29ee0050b64153abd740354677ec5338899d2`。令

\[
p=(f_1=21203),\quad A=21203 f_0,\quad B=32768 f_0,\quad C=8192 f_2,
\]

所有乘加都在 \(R=\mathbb Z/2^{64}\mathbb Z\) 中。保存的 Core 侧返回是

\[\operatorname{ite}(p,A,B)+C,\]

机器侧按完整终态表合并后的返回是

\[\operatorname{ite}(p,A+C,\operatorname{ite}(\neg p,B+C,0)).\]

原式外层还有 `ite(true, ..., 0)`。双方 abort 均为 false；caller-memory 表达式只是同一个 `initial_caller_bytes` 的条件嵌套，没有不同的 Store 或字节写入。

若 p 为真，两返回均为 A+C；若 p 为假，均为 B+C。故这一保存查询的否等价式在声明的位向量和数组语义下为假。该解析观察不等于官方 proof receipt，不覆盖没有读到的其它查询，也不能把 UNKNOWN 改写为 proved。

查询的困难不是必须推导任意变量乘变量的复杂恒等式。仍不能仅凭 query 文本断言 Z3 内部唯一耗时机制：本轮没有运行、profiling 或改动 Z3。能确认的是合并公式保留了不同的 ITE/加法结构，默认 checker 将这一整式交给 solver。

## 2. 最小表示变更

原 helper `q13_alpha_scale(x, small)` 先选两个乘积之一，调用者再加 C。

新 helper `q13_affine_value(x, z, small)` 先计算

\[A=21203x,\ B=32768x,\ C=8192z,\ A+C,\ B+C,\]

最后 `select(small, A+C, B+C)`。导出函数仍叫 `q13_affine`，六个参数及位置完全不变。它仅产生常量 21203、比较 f1、调用 helper 并原样返回。`mask`、`f3` 和第六 bool 的总函数行为不变，仍由调用域门解释是否允许用于本研究。

这里没有加入新 opcode、trap、foreign effect、期望输出常量或额外参数。新 helper 多一个 z 参数；最大入口仍是六参数。两个函数都单块、empty effects、一个 u64 返回。

新结构为 12 个 source operations、1 个 call site；按原 hygienic call expansion 统计为 11 个 expanded operations、1 次 expanded call。V2 是 11/10。操作数量小幅增加，目的只在于让源码最终 ITE 的两个分支对应完整机器终态值；不承诺减少机器指令或证明耗时。

## 3. 全输入等价与受限桥接要分开

对任意 bool p 和任意环元素 A、B、C，条件表达式的定义给出

\[\operatorname{ite}(p,A,B)+C=\operatorname{ite}(p,A+C,B+C).\]

此式不需要乘法交换律、浮点近似或溢出假设。在 wrapping u64 中加法为总函数，计算未选中的分支没有内存、异常或其它观察效果。因此，新 Core 与当前 V2 affine Core 对全部六参数 ABI 输入是同一个总函数。

与更早的通用 mixed Core `f0*f1+8192*f2` 的桥接依旧只在既有封闭域成立：第六参数必须是 bool True，f1 必须恰为 21203 或 32768，前五参数必须为真正 u64。新包逐字继承 `source/call_domain.py`；非法 alpha/mode 在提交前拒绝，不被改写。

在该封闭域外，新 V3 与 V2 的总函数仍相同，但不能称与原通用乘法相同。外部调用域不能缩小官方新 Core→确切 ELF 的 all-input refinement 义务。正式证明仍须覆盖新 Core 总函数的全部 ABI-admitted 输入。

sum Core 没有任何修改。sum 的 `f1` 是普通输入词而非 alpha；它只要求第六参数 False，不能套 affine 的两词限制。

## 4. 保存病例与组成边完全不变

本候选逐字复制原 `WORKLOAD_20.v2.json` 为 `workload/WORKLOAD_20.original.json`：30,435 B，SHA `61608c4ffb4413e67a1fa13566a51a59db3ce469ce419f2c719b4ff37c944724`。导出函数名没有变化，因此不需改任何 argument、expected 或 workload schema。作者没有计算新的 expected。

计划总量仍为 3,760 sum cases 加 752 affine cases，共 24 个独立 context，每批 188。完整原 752 类 alpha inventory 保留 748 个 32768 和 4 个 21203；本候选没有重新选择 alpha。原 global_case、六步骤及每类五条组成边保持不变。后续读回必须按显式角色 MAP 全局 join，不能重新假设 batch=global_case//188。

## 5. 正式验证与未满足项

保留原 `hia-validation_scalar_calls-v1`、所有旧 target/compiler/backend/lowering 身份和 60 秒 native 验证预算。新 Core 注册与 emit 必须生成新的真实 canonical/Core/native/object/build 身份，不能替换 V2 原证据里的 SHA。

只有正式完整 lowering_refinement outcome=proved 后才能评价对应角色。sum 现仍 UNKNOWN；affine 的这份 source-only 候选不会使 sum 自动通过，也不会制造 4,512 个 actual 返回。所有 proof 或执行失败继续完整保存；不改变白名单、assumptions、timeout 或正式消费门。

如果现有部署确有获正式合同支持的完整 terminal partition 策略，它可能直接处理旧源并保留全部义务；这与本表示候选是两条独立方案。本文没有调用或授权切换策略，也不为任何方案承诺 60 秒内成功。

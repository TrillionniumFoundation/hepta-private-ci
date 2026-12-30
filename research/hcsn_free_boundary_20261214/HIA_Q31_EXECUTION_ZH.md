# 固定中心 Q31 双通道的真实 HIA 执行验收

## 结果与范围

固定中心、degree16 的 Q31 Call/Risk 算子已通过官方 HIA 接口的实际导入、Core admission、直接后端发射、编码一致性检查和有限工作负载执行。**128 个正常输入及 8 个域外拒绝输入全部符合预先冻结的整数参考。** 同一份共享机器代码同时作为 baseline 和 candidate，实际结果为 `unchanged`，没有优化、速度优势或自动采用的结论。

本轮只复用 [原 Q31 证据](fixed_point_contact_v1.json) 的 17 项系数、整数舍入规则和 `|x|<=.08` 域，没有为了后端证明 profile 缩小原算子或修改近似预算。相应 [源码生成器](build_hia_q31.py) 只准备文件；实际远端操作见 [原调用与观察记录](hia_q31_remote_receipt_v1.json)，执行结果的独立本地对照见 [有限验收回执](hia_q31_validation_v1/native_validation.json)。

| 层次 | 本轮实际状态 | 结论边界 |
|---|---|---|
| 冻结整数参考 | 已复用，并重新核对内容 SHA | 原 Python exact-integer 舍入/溢出论证针对规定整数递推 |
| HIA Core admission | `proved` | 当前 whole-program checker 接受精确 canonical Core；不是语言健全性定理 |
| HIA direct emit | 已生成 Linux x86-64 共享 ELF | 直接生成机器代码，使用 GNU ld；未用 C/Rust/LLVM 代码生成 |
| encoding check | `proved` | 同实现完整重发射/链接一致；不是独立 ISA 语义证明 |
| 有限机器执行 | 每个角色 128 正常返回、8 SIGABRT 拒绝；全部符合冻结参考 | 136 个不同工作项，各作为 baseline/candidate 执行；不是 272 个不同输入 |
| 全输入 Core→机器 refinement | 未证明 | 当前独立 profile 不覆盖本 signed i64、多函数、乘除算子 |
| 训练、采用、生产服务 | 未执行 | 不把这次资格检查称为 BP、网络训练或生产发布 |

## 1. 精确算子与已读合同

输入为 signed i64 `tq`，`Q=2^31`，它表示 `x=(2/25)*tq/Q`。两个外部函数为 `call_q31(tq)` 和 `risk_q31(tq)`。入口先检查 `-Q<=tq<=Q`；超域立即执行 `bounds` trap。域内采用原 degree16 Horner：

\[
a\leftarrow c_{16},\qquad
a\leftarrow c_j+\operatorname{sign}(at_q)
\left\lfloor\frac{|at_q|+Q/2}{Q}\right\rfloor,
\quad j=15,\ldots,0.
\]

这就是整数乘积的 nearest、恰好半单位时 away-from-zero 舍入。所有加、乘、除和取负都是显式 checked 整数操作。停止侧 Call 为零，Risk 选择原负侧系数；正侧选择对应原系数。内部 helper 不在外部 export 清单内。

原参考的三个 `maximum_product_plus_rounding_magnitude_bound` 都严格低于 signed i64 上限，因此在规定调用关系和域内，Horner 所需乘加及绝对值操作不会触及 signed minimum。实际机器检查还覆盖入口面对 `-2^63`、`2^63-1` 时先拒绝的行为。这两层证据分别有自己的范围，不能合并宣称全输入机器证明。

源数据 SHA 为 `c629acf9ab89fe659cb934ffeadacb8441a049b83a69ea4b68bd035005983ca2`。导入 JSON SHA 为 `ea8f18aad03236b9b7cc19aeb6330743218de1e2ffc10e8f9581399666db05ae`；去除文件末尾 LF、按 canonical JSON 编码后 SHA 为 `7b08df5b7de0e4028e276bab012c265bcd4f4de8f6b1f24f1932d0c34c456c13`，与 HIA 返回的 admitted Core 完全一致。

[合同缓存](hia_q31_contract_cache_v1.json) 保存实际服务器发出的 assembly grammar、Core、v6 opcode registry、validation/backend/compiler profile 和 workload/objective/cost schema。11 份全文 SHA 均已核对。另有 [target profile 与机器证明指南的恢复记录](hia_q31_contract_recovery_v1.json)。目标为 Linux x86-64 LP64；外部每个函数接受一个 i64、返回一个 i64。

连接器把 `hia_verify` 输入类型显示为 `unknown & unknown & unknown`。本轮通过 [运行时固定源码](https://github.com/TrillionniumFoundation/hepta-runtime/blob/8da8ca25a59c186c155d9456ae17bd3836e53dd5/src/mcp/hia_tool_catalog.json) 读取真实 JSON Schema，保存到 [请求合同](hia_verify_request_contract_v1.json)，再使用明确的 `subject.kind=core` 与 `subject.kind=native_artifact`。未凭字段名猜测，也未绕过 provider 的真实 admission。

该源码提交只用于确认请求结构；实际安装仍由服务器返回的 catalog/worker/backend 哈希绑定。二者没有被宣称为同一源码版本。

## 2. 冻结工作负载及逐项核对

[workload.json](hia_q31_v1/workload.json) 在创建 context 前冻结。新 seed `202612140731` 产生 64 个不同域内整数状态，包含两端、端点邻点、零、正负一个量化单位、正负 268 和半区间。每个状态调用两个通道，共 128 个正常工作项。

`tq=268` 对应先前 `x≈1e-8` 的输入量化示例。输入状态仍非零；这不意味着很小的 Call 值会在 Q31 输出中非零。Q31 是离散有限精度表示，不保留实函数意义下的 C1 或普通 BP 导数。

另外 8 项分别将四个超域整数 `-2^63,-Q-1,Q+1,2^63-1` 送入两个入口。工作负载要求 `trapped`；实际进程均以 SIGABRT（returncode=-6）终止，且 termination 已确认。这里检验 return/trap 行为，不声称机器保留 HIA 的所有细分 trap 码。

本地 [对照脚本](summarize_hia_q31.py) 读取到 EOF 的原始测量 JSON，用 Python 任意精度整数重算参考；同时检查全部参数、函数名、顺序、canonical Core、机器产物、context 和 workload 身份。136 项的 baseline/candidate VM 与 native outcome 全部逐项符合冻结目标；正常返回值逐整数一致。它没有重新执行训练或远端工作负载。

实际机器代码 SHA 为 `feef8b10430c2c3d6b3358f27dacb1a5f6729fb8695d61efc7049170a001c739`，共享 ELF 18,056 字节，机器文本 7,016 字节。外部动态 export 仅为两个通道。原测量 448,975 字节的 SHA 已与服务器 artifact 校验一致；公开验收回执保存全部 native outcome，省略冗长 VM trace ledger，明确保留这个派生关系与原 artifact 引用。

## 3. 初始状态、失败与观察恢复

远端调用最初返回 `accepted`，随后通过各自原 host/job/request 读取完整终态 worker 输出；[操作记录](hia_q31_remote_receipt_v1.json) 同时保留这两个层次，没有改写初始状态。期间一次发射观察返回了非 JSON 的连接错误；后续仅观察原 job，确认该次 emit 成功，没有重发 emit。

target profile 的旧读取最初为 typed `unknown`。该初始记录仍保留，后来恢复到的原 worker 完成输出独立记载；没有将 `unknown` 文本改成 `completed`。本轮创建 context、candidate、verify、emit、evaluate 都使用不同的新 request key，没有重放旧 mutation。

本地第一次准备因为 pretty Core JSON 超过 inline artifact 的 65,536 字节限制而提前失败，尚未创建输出目录或发起远端操作。[失败记录](hia_q31_preparation_first_attempt.json) 保留当时源码哈希。修复只将相同 Core 对象紧凑序列化，现为 20,617 字节；系数、Horner、工作负载与预算未改。

实际 [evaluation 回执](hia_q31_validation_v1/evaluation.json) 保留服务器原字节。构建记录中的 6 个个人运行路径已在 [公开构建回执](hia_q31_validation_v1/build_sanitized.json) 脱敏，列出修改键名；原 artifact SHA 与公开派生文件 SHA 分开记录。全 cost ledger 原始 268,378 字节也已读全并校验，公开 [成本摘要](hia_q31_validation_v1/cost_summary.json) 只保留当前 context 的条目，明确列出省略的无关/未归属条目数量。

## 4. HIA 在这里承担什么

本轮让 HIA 对一个实际神经核近似执行了可审计的“精确源码→Core→机器产物→冻结工作负载”链路。效果与类型检查、明确的整数语义、产物身份、编码检查、预算和失败记录已可工作。HIA 在这里是编译与验收基础设施，没有提供神经元模型、数据学习算法或直接替代上游梯度。

独立机器 refinement profile 目前限单个 unsigned scalar、无内部调用的有界无环程序。它的 64-operation 限制不属于普通 signed i64 导入/发射合同，所以本轮保持原算子。若希望将 Python 的全输入整数递推界连接到实际机器，需要覆盖 signed 乘除、调用、ABI 和最终指令语义的独立 refinement 证据；有限执行和同实现重发射不能补上这一缺口。

HIA 回执明确 `net_optimization_benefit_proved=false`。成本合同将外部 model token、model wall time、discovery cost 保留为 unknown，`full_search_cost_complete=false`。本轮 baseline/candidate 为同一产物，也没有足够计时设计来比较性能，不从单次 FFI 时间推断训练或能耗优势。

## 5. 复现入口

生成同一组源码/输入需要 Python 标准库以及同目录的冻结参考，目标目录必须不存在：

```bash
python -B research/hcsn_free_boundary_20261214/build_hia_q31.py --output-dir /tmp/hcsn-q31-preparation
```

生成器不调用远端、不运行机器代码。真实 HIA 复现需先发现当前安装合同，依次保留上述 4 份输入、建立 context、导入、验证 admission、emit、验证 encoding，再 evaluate；每次使用新的有意义 request key，遇到 accepted/unknown 只观察原请求。已有操作的确切参数、profile 和原 request 身份都在操作记录中。不要将本次已绑定某 context 的回执复制给另一候选或新安装。

取得原 4 个 HIA artifact 的完整 UTF-8 内容并按 capture 结构保留后，可用对照脚本做纯本地再核对：

```bash
python -B research/hcsn_free_boundary_20261214/summarize_hia_q31.py --capture /path/to/private-capture.json --output-dir /tmp/hcsn-q31-validation
```

本轮没有 adopt、rollback、slot mutation 或生产服务请求。该执行验收闭合了“固定中心 Q31 双通道是否能通过现有 HIA int64 direct backend 真实调用”的工程缺口；可训练物理参数、浮点/GPU 轨迹、全输入机器 refinement、网络任务质量与生产学习闭环仍分别需要证据。

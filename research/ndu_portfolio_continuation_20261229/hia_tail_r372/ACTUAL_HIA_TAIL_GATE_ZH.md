# HIA 尾部预算门：正常工具链与实际机器执行

## 结果

本次实现的是一个精确有理数预算充分条件的整数内核。
v2 候选在正常 HeptaRuntime HIA 链中通过 Core 准入、行为等价、
机器编码以及独立 Core-to-machine lowering 验证。
固定 34 项工作负载的 baseline 与 candidate 各实际执行 34 次，全部符合期望。
本次没有执行模型训练、NDU 根求解或自动采用候选。

| 项目 | 实际结果 |
|---|---|
| 候选 Core 准入 | proved |
| 候选相对参考 Core 行为等价 | proved |
| 候选编码检查 | proved |
| 候选独立 lowering refinement | proved |
| 固定工作负载 | 34 baseline + 34 candidate native calls，0 mismatch |
| 有效输入 | 13 sufficient，7 insufficient |
| 非法输入 | 14 rejected |
| 共享库体积 | 13,720 → 13,720 字节 |
| 评价结论 | unchanged；没有体积收益 |
| 自动采用 | false |
| 净优化收益已证明 | false |

## 数学合同

输入 n,d,en,ed,bn,bd 为 u64，每个值不大于 65535；
d,ed,bd 严格正，n≤d。非法输入返回 2。
有效域返回 1 当且仅当

`n * ed * (bd + bn) <= d * en * bd`。

否则返回 0。等号接受。
令 τ=n/d、e=en/ed、b=bn/bd，该判定精确等价于 τ(1+b)≤e。
在上游完整尾部界成立且 α,B>0 时，取 e=ε/(αB)、b=βW，
即可把 `α τ (1+βW) B ≤ ε` 的充分条件落实为机器算术。
B=0 在上层处理；实数转为有理数时必须按界的方向包围。
返回 0 只表示这个充分条件不满足，不能推出实际误差必定超标。

合法路径中最大中间量为 2·65535³=562924184010750<2⁴⁹，
所以每个 wrapping 运算都等同普通整数算术。
参考式把左端展开；候选式提取公共因子，少一次乘法。
实际体积相同，不能从静态运算数推出性能收益。

## 原始失败及修正

v1 正常 importer 拒绝全局 SSA 名称重复，错误为 E_HIA_SSA。
v2 只把 compute block 的六个形参及其引用改成独立的 in_* 名称。
原 v1 源及拒绝记录完整保留。

首次上下文在审阅期间超过原 120 秒生命周期，后续导入被 E_HIA_BUDGET 拒绝。
新的独立上下文使用 900 秒生命周期；native 单次上限仍为 10 秒，
memory 512 MiB，candidate 数量 1，model token 0。
该生命周期不是 900 秒计算工作负载。

原参考共享库的 encoding 已证明，但独立 lowering 的最后返回值等价查询
达到 60 秒期限，结果为 unknown，不能写成参考程序全部机器证明通过。
因式分解候选的全部五个机器证明义务完成，总验证时间约 1.94894 秒。
最后返回值等价查询为 unsat，用时约 1.76937 秒。
这比较的是两个表达式的证明求解行为，不是模型训练速度。

首个 evaluation 因 baseline artifact 来自 seed context，
在执行前被 E_HIA_RECEIPT_BINDING 拒绝。
修正是在同一 optimization context 正常验证并 emit 原参考 Core；
新产物字节 SHA256 与原参考相同。随后完成本次唯一有效评价。
没有重跑参考程序的 60 秒 lowering 查询，也没有降低候选要求。

## 身份与原件

| 对象 | SHA256 |
|---|---|
| authored baseline Core | f12afd48f5216211c1fe1a679835259426603371766cb7dc3f4da19017cb134e |
| authored candidate Core | 2773900417e01abfbc1aa60e098906eb31eb1e5911ffa1285f9dbc36925c3fd5 |
| admitted baseline Core | e8deb9e663a4a779b586f0445d778c31cb649d0c3abe4136e2179e50f6446670 |
| admitted candidate Core | dc25e6c19b98379b534d473a55591a7657b79b4793c5119170e09cc3c4f50314 |
| baseline shared library | c9d87a5da550c6fa981fceb3253144712f693352d085f093f34c1db8ef5d5e84 |
| candidate shared library | da56b8ad1a900ca06804847fad8e94c7edde14e16f52957c0576670e9e4a90a5 |
| complete measurement artifact | a964b8e23b690fcc8f54be2f3f640e7b481ab516c46bced0b90bd705d5652e57 |
| complete evaluation receipt | 7ce8ab8e5cbaf17615b09220573c57c263ab68866100310e40e7d20194c1529a |
| public scoped tool archive | 392f5509bb5e09a4c326d1b79e53c3684f79d40104ede8c99fb480473a3207e3 |

PUBLIC_TOOL_RECORDS.json 保留本次结构化原始工具返回、请求绑定、
失败记录、完整 measurement/evaluation 内容以及两份库、候选对象和五个 SMT 查询。
二进制通过 base64 保留，并按原 artifact SHA256 全文验证。
Library 私有包另保留完整发现资料和当时实际读到的成本台账前缀。

成本工具返回的是包含其他历史工作的全局大台账；本次只取到了前缀，
没有宣称完整下载或完整台账 SHA256 已核实。
没有把其他上下文的成本计入本次，也没有宣称净收益成立。
单次 FFI 计时不具有稳定性能比较意义。

## 剩余接合

本次证明以所选验证器、求解器、loader、SysV ABI 和机器模型为基础。
工具链为 HIA 直接代码生成，前端仍为 hosted Python，self_hosted=false。
这不是旧 178 模块 HIA 资格的恢复，也不是全程序 HIA 自举证明。

仍需由真实 NDU 调用方提供尾质量、统一 payoff/continuation 宽度、
有效预算、策略可行性及向外舍入编码。
本内核不计算这些量；后续接入必须保存它们的来源和误差分配。

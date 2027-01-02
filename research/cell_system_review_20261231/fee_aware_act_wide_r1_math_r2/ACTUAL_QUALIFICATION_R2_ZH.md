# 宽域费用感知 ACT：完整数学预期与分段执行 R2

## 1. 结论与执行范围

固定面板的 8,633 行完整预期字节已经形成：原 R0 实际超时前完成 8,436 行，独立 R2 完成后缀 197 行，再由独立只读 merge 拼接原字节。R0 的原退出码仍为 1，R1 后缀从未执行，R2 后缀与 merge 均退出 0。**这不是一次 8,633 行全绿执行。**

完整结果为 8,591 个成功、39 个 Core 拒绝、2 个 ABI extent 拒绝、1 个 ABI alias 拒绝；uncertain 为 0。原生、VM、拟合、新样本、owner 调用均为 0。未来仍须对全部 8,633 行另行真实原生执行。

## 2. 冻结模型、概率与面板

宽域 R1 Core 为 79,438 B，SHA256 243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174。接受 q∈[1/128,127/128] 的 binary64 原字及五个费用率 0、1/10000、5/10000、10/10000、50/10000，输出 Q16 动作与有向 Q128 效用差证书。本次未改宽域数学算法。

8,525 个保存对象是 55 参数 ×31 前缀 ×5 费用。记录的 word 是 λ 的 Q24 参数字，**不是概率 q**。每行从 exact_probability 有理数独立核验 F64 最近偶数舍入，然后在实际 F64 值上确认原保存动作仍最优；没有把旧有理数动作直接当作新 F64 预期。

原 forecast 的 3 个实际 8 字节输出分别是 seed/t0 的 3fe0000000000000、t1 的 3fdaaaaaaaaaaaac、t64 的 3f9f0ff4d35661c3。每个概率配 5 费用，共 15 行；不是 15 条独立历史，也不调用 forecast 或插入未来观测。

| 分组 | 行数 |
| --- | ---: |
| saved_rational | 8,525 |
| original_forecast | 15 |
| domain_neighbors | 30 |
| deadzone_neighbors | 19 |
| signed_brackets | 12 |
| bad_probability | 14 |
| bad_fee | 5 |
| bad_header | 3 |
| core_length | 7 |
| abi_extent | 2 |
| abi_alias | 1 |
| **总计** | **8,633** |

domain_neighbors 含 10 个域拒绝。完整成功模式为 deadzone 289、精确整数最优 4、严格左邻点 4,148、严格右邻点 4,150，总计 8,591。8,525 个旧动作逐项相同，15 个原 forecast 费用组合全部成功。额外合法边界允许 uncertain，本面板没有出现；不能推出任意合法概率都能排除 uncertain。

## 3. 原失败、未执行修订与实际后缀

原 R0 在 150 秒 wall 信号 14 处退出 1。完整原 8,436 行及同序号证书保留；第 8,437 次 bigint 已完成，limb 已进入但未完成，这次额外成本没有消失。原 producer 缺少 RESULT、CLOSED、自行完成的 ZIP 和 runtime-after；后续保管核对输入不变，不能倒造原 runtime-after。

R1 在执行前发现真实 borrowed ABI 预期错误，因此撤销派发并保留原冻结件，执行为 0。R2 只修三个 ABI-only 预期及 alias 的共同 before 分配，不改 kernel、bigint、limb、oracle、面板源或前缀原字节。

R2 的 ordinal 范围为 [8436,8633)。新 bigint 与 limb 各 194 次 entered=completed；3 行 ABI-only 不调用 Core 参考。新数值证书 155 个，包含剩余 89 个旧动作、15 个 forecast 组合与 51 个额外合法边界。原 32 helper 与 CFG 记录只读复用。

R2 原 RESULT 记录 CPU 4.733281445 秒、elapsed 4.855786661995808 秒、RSS 117,372 KiB；这些是写 RESULT 时的读数，不冒称包含后续所有归档的独立总计时。原控制进程在完成 ZIP 与最后源、环境检查后退出 0，CPU45/50、wall60、outer75、AS1GiB 门保持。

## 4. 独立算术、完整字节与成本

bigint 与 16-bit limb 镜像逐字比较完整返回值、96 B 输出与工作区。独立 oracle 使用 Q384、80 项正幂有向区间，区别于候选 Q192、10 项递推。成功行要求独立较细 Q128 区间完整包含在候选区间内，并核严格符号、相邻候选、动作与完整输出；不是仅核区间相交。

两阶段共保存 8,591 个数值证书。原 R0 的 16,326 个 log 区间/1,306,080 项，加上 R2 的 270 区间/21,600 项，总计 16,596 区间/1,327,680 项。累计 bigint 是 8,631 entered/8,631 completed，limb 是 8,631 entered/8,630 completed；这些调用成本不能当不同面板行数。

merge 不导入或运行候选。它核原失败、原私包全字节、原控制终态、后缀 CLOSED/ZIP、源与环境、唯一连续序号及全部证书，再只拼接原字节。原报告在归档前记录 345,297 检查；含最后 8 项 ZIP/末尾验证的 stdout 为 345,305。两原件同时保留，不回写旧计数。

## 5. ABI-only 修正

固定来源是 Hepta dc7c2d68440cc030426054e19665b6f20a85290a 的 hepta/hia_native_byte_abi.py，blob 1c5e935b9544f824b1f589c36d34c8bf8a3aadce。失败返回 status<<32：

| 类别 | status | 完整 u64 预期 |
| --- | ---: | --- |
| extent | 1 | 0000000100000000 |
| alias | 4 | 0000000400000000 |
| Core 成功 | 0 | 0000000000000060 |
| Core 拒绝 | 0 | 00000000ffffffff |

共同 foreign extent 为 97。alias 用单一 104 B allocation：source=[0,32)，output=[8,104)。重叠 24 B，故 output_before 前 24 B 必须等于 source[8,32)，后 72 B 保持原模式。完整共同 before 已写入末行；不用伪造指针。这三行是官方 wrapper 的预期，仍须后续机器执行验证选中产物和高低状态，不能继承本次数学结果。

## 6. 官方开发门与本次数学门分层

另外已闭合的官方开发门实际完成 assemble 1/verify 3，原退出 0；23 函数、173 块、1,253 operations/terminators 的语法、类型、loan 检查通过。原 3,546 文件工具链清单与前后字节相同。此前两个命名空间前置拒绝保留，均 0 官方调用。

该开发门没有 emit、compile、VM/native，不证明 B3、自举固定点或整体语言健全性。未来 hosted Python direct backend 必须单独绑定实际工具链、环境与选中 ABI，不能与其他源闭包混称同一资格。

## 7. 交付与剩余边界

MATHEMATICAL_EXPECTATIONS_R2.zip 是完整原 merge ZIP，包含 8,633 行 EXPECTED_CASES、8,633 行独立证书、原报告及 manifest，未裁剪。SUFFIX_RESULT_R2.json 是原 RESULT；MERGE_CLOSURE_TERMINAL_R2.json 是原 stdout。PUBLIC_PROTOCOL_R2.json 仅为去操作标识的范围投影，不替代私密原协议。

R0 全失败原件、未执行 R1、R2 控制/源/环境/完整 12 成员后缀 ZIP、全部合并原件已存私密 Library。公开件不含主机、账户、kernel 或私有请求身份。原 R0 的缺失 runtime-after 仍缺失。

下一门仍须真实执行 8,633 行，捕获完整 u64、实际共享 alias allocation、所有 before/after 和 redzones，并由完整终态、源身份、资源门及原件共同验收。数学结果不自动授予原生或任务参数采用、业务 owner 权限。

# HIA 权重编辑预算内核：原生执行与证明证据

日期：2026-12-29，America/New_York。

平方编辑预算检查已实际编译为 x86-64 ELF 并执行。窄接口内核通过独立
机器码模型验证；完整双 limb 内核通过有限执行，独立机器码验证仍因移位
算子不在既有模型内而返回 `unsupported`。两者均未采用到线上模型。

## 结果与范围

| 项目 | u64 剩余预算、u32 delta | u128 剩余预算、u64 delta |
| --- | --- | --- |
| Core admission | proved | proved |
| 直接 x86-64 机器码生成 | 完成 | 完成 |
| ELF 与 object 重建一致性 | proved | proved |
| 独立 Core 到最终 ELF 验证 | proved，受模型假设限制 | unsupported：`int.shr.checked` |
| 固定执行病例 | 47：38 返回、9 预期 abort | 130：96 返回、34 预期 abort |
| 与独立大整数规范比较 | 所有病例一致 | 所有病例一致 |
| 机器码文件大小 | 13,728 字节 | 13,728 字节 |
| 采用状态 | false | false |

编译使用现有直接机器码后端及 GNU linker，没有调用 LLVM、外部汇编器、
C 或 Rust 代码生成器。最终两个 ELF SHA256 为：

- u64：`fc650312ff3f883b12b6e39a080cf48ba33aee1a9f820996e2a696b96a772a84`。
- u128：`0c454951f1c7afda4eab72789425b807e49f0c8d939c24c89c3b110afc5f1381`。

每项评估中的 baseline 和 candidate 都是同一镜像。`unchanged` 与 0 改进率
对应预先设定的执行资格检查，不能据此宣称优于 Rust、BP 或其他实现。
两份 receipt 都记录 planned workload complete、report complete 和
termination confirmed。

## u64 独立验证及负对照

上下文为 `ctx-9551e049811740769ab700446dad99f2`，Core SHA256 为
`10ce59bafa4c7a32f5ec2e54607239e6142fce21e705bdca6ba3a672ed8c2fa4`。
实际 profile 为
`hia.safe-core.unsigned-acyclic-single-borrow.supplied-elf.x86_64.v1`；
Agent 入口进一步限制为一个无借用、无 foreign entry 的 unsigned scalar
无环函数。原始五项义务为：

| 义务 | 结果 |
| --- | --- |
| caller contract nonvacuous | SAT，符合预期 |
| machine memory access bounds | UNSAT，未存在模型内反例 |
| SysV stack alignment and preservation | UNSAT |
| all inputs reach a terminal model outcome | UNSAT |
| Core 到最终镜像的 return/abort/caller bytes 一致性 | UNSAT |

第一项 SAT 确认调用方约束不是空条件。实际模型包含 2 条 Core 终止路径、
2 条机器终止路径、44 条解码指令、43 个符号执行步骤，最大观测栈为
176 字节。完整查询、object、最终 ELF、源身份和结果都在原始归档。

这些结论依赖记录中的 SysV AMD64 调用、有效栈、加载器映射被检查字节、
非返回 abort，以及指定 Python Core/x86/ELF 模型和 Z3 4.15.4 的正确执行。
这不是整个 HIA 语言、完整硬件 ISA、并发、信号或侧信道的正确性证明。

保留的负对照把 checked subtraction 换为 wrapping subtraction。
它通过 Core admission，但等价检查得到 SAT 反例：
`delta=3221225472`、`remaining=8070450532247928832`。
独立大整数计算确认预算小于平方费用，规范应 abort；环绕返回改变行为。

## u128 执行与未闭合证明

上下文为 `ctx-f15e15ed216e422ba2ed71ba378bf7ce`，Core SHA256 为
`412e6a6c0ff2b44c46d5c2ecee7ce4c28b728c90cdf910020106de7d7426f0e4`。
算法及平方、进位、借位推导位于相邻 `hia_u128_budget` 目录。

预算由两个 u64 limb 表示，费用是完整整数 `delta**2`。调用方对同一
原始输入分别请求低、高 limb；低 limb 请求也必须执行全部预算检查。
130 个病例是冻结的 65 组输入各执行两种 `part`，不是独立训练样本。

原始独立验证理由为：

```text
E_HIA_SAFE_CORE: operation lies outside Safe Core: int.shr.checked
```

实际安装的 `hia_safe_core.py` SHA256 为
`fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78`。
闭合算子集合没有 shift、division 或 remainder。没有变更这个集合、
profile 或门禁。数学推导和有限执行不能补成完整机器码精化证明。

`SOURCE_DERIVATION_PRE_NATIVE.md`、预备向量和 Python 验证文件保留执行前
原始状态，其中“未执行”指当时阶段；本目录记录随后取得的实际回执。

## 与权重编辑的连接

原 R1 六个实际坐标差的绝对值为
`[887683, 6879546, 11495500, 13759092, 1775367, 10563432]`。
起始平方预算 `18014398509481984`，完整费用和 `484313290792382`，
剩余 `17530085218689602`。预算改为总费用减一时，最后一个坐标必须拒绝。

这个内核提供可检查的编辑幅度约束，可用于现有 owner 的整批验证事务。
坐标检查成功本身不意味着编辑有用、旧任务保持、轨迹合法或有发布权限。
整批原子采用、实际输入域上的输出变化界、效用评估及撤回仍须满足各自
合同。它没有代替 encoder 学习或整个 BP 训练过程。

## 成本、原始归档及复核

`hia-r2-original-evidence.zip` 为 779,752 字节，SHA256 为
`d863d667a0fd18c90b8dfe6d788d48aeb5ac69b18a5e8d5e1472a65470ce557b`。
包含 48 个 issued artifact、11 份相关请求回执、只读导出器及 manifest。
导出只读取两个已有上下文及其引用，没有重新执行计算或改变运行时。

原 cost ledger 保留服务返回的未归属上下文前缀。u64 有 6 条本上下文
记录和 6,383 条未归属记录；u128 有 4 条本上下文记录和 6,424 条未归属
记录。后者仅含请求身份、工具、状态和时间等计账元数据，累计时间不能
算成本研究投入。两份原始计账均明确 external cost、full search cost
不完整，net optimization benefit 未被证明。

运行 `python review_hia_evidence.py` 可核对归档全部 SHA256，并以任意精度
整数直接验证保存的全部 native/VM 返回和拒绝记录。脚本复核已有观测，
不会启动新 HIA 执行。

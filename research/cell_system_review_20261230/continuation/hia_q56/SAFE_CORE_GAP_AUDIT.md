# Q56 HIA：当前 Safe Core 阻塞的精确定位

## 结论与证据层级

三个原语的 Core admission 与 encoding check 均已 proved，各有 256 次实际
native 调用且零差异，共 768 次。三份原始 lowering receipt 均保持
`unsupported`，没有 adoption。源级 Q56 恒等式、有限 native 观察和全输入
Core-to-ELF refinement 是三个不同的结论，不能互相替代。

本轮只读审计发现：`int.shr.checked` 已在完整 Core 语言、参考运行器和生产
lowering 中实现。当前拒绝不是 HIA 缺少右移语言语义，也不是生产 ELF 编码
失败，而是**独立 Safe Core 的接纳规则、独立 Core 符号语义、实际 x86 指令
解码及执行模型均未覆盖这条路径**。仅向 opcode 白名单加入一个名字不足以
闭合证明；独立模型的下一层仍会拒绝。

证据原件：

- [三模块结果与原始回执索引](RESULT.json)。
- [安装源码身份及完整相关代码块](profile_audit/SOURCE_OBSERVATION.json)。
- [原安装 decoder 的逐字节快照](profile_audit/installed_hia_safe_core_x64.py)。
- [只读 decoder 边界验证结果](profile_audit/decoder_boundary_run_01/RESULT.json)。
- [可重放的边界验证程序](profile_audit/probe_decoder_boundary.py)。

源码读取来自 x230 的实际安装树
`/home/qian/hepta-hia-release-e8e4620c-270d-r3/hepta`。目录名称不替代实际
源码身份。各文件独立读取并保留版本，不声称跨文件原子快照。没有修改该树、
安装 profile、执行 selector、验证器 gate 或调用者权限。

## 每一层现在实际具备什么

| 层 | 已观察到的实现 | 本次所需但缺失的部分 |
| --- | --- | --- |
| 完整 Core 合同 | `hia_opcodes.py` 158–161：同型整数的 checked div/rem/shl/shr，显式 trap effects | 此层无此次右移接纳缺口 |
| 参考 VM | `hia_program_runtime.py` 227–242：除零及有符号溢出处理；shift count 必须落在 `[0,width)` | 此层无此次 u64 右移/除法语义缺口 |
| 生产 x86 lowering | `hia_program_native.py` 359–376：除零 guard、清 RDX、DIV；count 与位宽比较后发出 CL shift | 已生成的 ELF 必须由独立模型另行验证 |
| 生产编码器 | `hia_machine_x64.py` 290–323：C1 立即数、D3 CL shifts、F7 DIV/IDIV | 编码成功不授予独立 refinement |
| Safe Core 接纳 | `hia_safe_core.py` 66–75、215–217：闭合 opcode inventory | checked SHR 与 DIV 均未纳入 |
| 独立 Core 符号模型 | 同文件 481–593：现有 add/sub/mul/bit/cast/compare/select 与内存分支；未实现的操作直接拒绝 | checked SHR 的正常/abort 语义；u64 DIV 的正常/abort 语义 |
| 独立 x86 解码 | `hia_safe_core_x64.py` 180–190：仅 C1 `/4,/5` 立即数 shifts；F7 仅 `/2` NOT | D3 `/5` SHR r64,CL；F7 `/6` DIV r64 |
| 独立 x86 执行 | 同文件 421–428：立即数 SHL/SHR，包括零 count 与 CF/ZF | CL count/alias/flags；128-bit dividend、商余数及硬件除法异常 |

不能笼统说当前 decoder 完全不支持 SHR：它已经支持受限的立即数形式。当前
生产 lowering 即使 count 在 Core 中是常数，仍把 count 装入 RCX，发出 D3
形式。因此已有 C1 模型不会覆盖本次三份实际 ELF。

## 当前精确源码身份

| 文件 | SHA-256 |
| --- | --- |
| `hia_safe_core.py` | `fbe0eaafdbfb7a7e17d0460105d8db07f55dbeb7d594a320dcb6b824f9e51b78` |
| `hia_safe_core_x64.py` | `dc28de7fed8e351147e6d976f93faebb14ac105b585b81ee96094a907a0058d9` |
| `hia_opcodes.py` | `89b65445d62f2b2c1476a8b70bb7dddf432aedba9bc021793c66cdcb5e705a75` |
| `hia_program_runtime.py` | `db118314608168799a0d2c1210cec04ba38981a329e8da6cf4debcd07b267aa0` |
| `hia_program_native.py` | `6af8724c9127b1357ec1d3906f5d5e0a732736fb8f5361b0237c82612dfc592c` |
| `hia_machine_x64.py` | `545b1f8a1a302cb70d30e6432af2b565c9a787454f5286c467fe1a7f0bbaa121` |
| `hia_agent_service.py` | `1f783d7ccb34e4bca69e4f88ec1ee1d496bc9b2232f15e5d4c6ec669b3098068` |

前三个 checker 源码身份与三份实际 lowering evidence 中的当前 checker 身份
一致。源码观察保留完整已读取文件的 size/version/SHA；较大的 service 文件
保存实际 file-info 和所需完整方法区间。

## 已实施的独立边界验证

这次增加的是验证层边界观察，不再增加同型 Q56 数值样本。程序先验证原安装
decoder 快照 SHA 和三份 ELF SHA，再解析 ELF64 `.text`，直接调用未改动的
`decode`。`objdump` 仅反汇编文件，不加载或执行候选。每条相关反汇编指令的
虚拟地址都回查到实际 `.text` 字节。

| 输入 | 原 decoder 实际结果 |
| --- | --- |
| `48 c1 e8 1c`：已有 SHR RAX,28 | 接纳，单条 `shr`、寄存器 0、count 28、长度 4 |
| `48 c1 e8 40`：立即数 count 64 | 拒绝 `unreviewed shift instruction` |
| `mul` 完整 `.text` | 在 offset 291 / VA `0x1143` 的 `48 d3 e8` 拒绝 |
| `ready` 完整 `.text` | 在 offset 315 / VA `0x115b` 的 `48 d3 e8` 拒绝 |
| `boundary` 完整 `.text` | 在 offset 519 / VA `0x1227` 的 `48 d3 e8` 拒绝 |
| 从实际 ELF 抽取的 `48 d3 e8` | 拒绝，`unsupported machine opcode at byte 0` |
| 从 `ready` VA `0x1439` 抽取的 `48 f7 f1` | 拒绝，`unreviewed unary instruction` |

七项全部符合预期。三份完整 text 中首个拒绝确实是 CL 右移；单指令 DIV
观察另外揭示了排在首个拒绝之后的下一缺口。该程序调用 native candidate
次数为 **0**，没有补写 proved receipt。测试的是原 decoder 的当前边界，
不是对未来 verifier 的正确性证明。

## 最小可验证补齐路径：两个明确的上游切片

### A. u64 checked logical right shift

第一切片仅新增一个显式选择的 u64 checked logical SHR profile。先接纳
本次所需的 u64 操作，保留现有 signed SAR、SHL、其他位宽和 memory-form
边界。当前 `OPERATIONS` 同时服务多个旧 profile，直接修改这个全局集合会
隐式扩大它们的资格；应新增明确版本和对应 service/manifest 选择。

独立 Core 模型需同时写出正常与 trap 分支：原始 u64 count 大于等于 64
时 abort；小于 64 时为 logical shift。不要以 CPU 的 count mask 取代
Core 的范围检查。机器模型则应解码严格限定的 REX.W D3 `/5` 寄存器形式，
按照机器的低六位 count 行为建模。先保存旧 operand 和旧 RCX，再更新
目标，避免目标为 RCX 时读到更新后的 count。

零有效 count 必须保留目标及已跟踪 flags。非零有效 count 的结果、CF
和 ZF 应被分别建模；现有仅观察 CF/ZF 的条件分支边界继续保留。新规则
需要按 ISA 合同独立复核，不能从生产 emitter 的预期推导机器的实际行为。

验证的关键不是更多正例，而是能抓住错误实现的负控：移除 count guard、
把无符号右移写成算术右移、破坏 count 0 的 flags、错误处理 RCX 别名，
均应得到真实反例或明确拒绝。覆盖 count 0、1、63、64、128、u64::MAX，
以及最高位为 1 的 operand。其后对冻结 `mul` 和 `boundary` 的原始
Core/object/final ELF 重新申请自身的五项 all-input obligations。

### B. u64 checked division

`ready` 还需要独立除法切片。Core 模型为 u64 除数零时 abort，正常分支
取无符号整数商。该范围不包含有符号 MIN/-1、IDIV 或 remainder opcode。

实际 F7 `/6` 指令的 dividend 是 **RDX:RAX 的 128 位值**。独立机器
模型必须按执行到此处的旧寄存器值计算，不能因生产 emitter 通常先清 RDX
就假定其为零。除数为零及 quotient 超出 u64 的硬件异常路径须显式建模。
最小保守方案是要求所有可达硬件除法异常路径均被排除；不能未经原 abort
观察合同审查就把硬件异常当作既有 Core abort。正确生产路径的除零 guard
与清 RDX 应使这种异常不可达。

结果写回商到 RAX、余数到 RDX；除法后的未定义 flags 不能继承确定值。
负控至少应破坏除零 guard、清 RDX、商/余数目标或 DIV/IDIV 选择，使
独立验证明确 refute/reject。再对原 `ready` ELF 独立证明，保留实际
unknown/timeout；增加 opcode 支持不保证在当前求解预算内一定获得 proved。

### 两个切片共同的成功条件

当前 `ARTIFACT_OBLIGATIONS` 要求一项 caller-contract nonvacuity 为 SAT，
其余四项违反条件为 UNSAT：机器内存越界、SysV 栈/寄存器破坏、未到达
终态、Core-to-image return/abort/caller-bytes 差异。必须保留这五项、
真实 query、solver 版本、源身份、object/final-byte binding 和原预算。

本次三个入口的公开 ABI 输入是全部 u64；内部 guard 对超出 `[0,2^56]`
的输入返回 `u64::MAX`。全输入证明还须覆盖这些拒绝路径，不能只把
数值恒等式的合法盒作为新的 caller 假设。现有 768 次回放只作独立实现
回归，不能代替新 profile 的全输入证明。

## 原 owner 与权限合同

`hia_agent_service.py` 1–5 明确声明：可变状态属于 administrator-configured
runtime authority，不属于模型提供的 user ID。1587 的 context 记录明确
设置 `resource_reservation_held = false` 与
`context_is_execution_authority = false`。

原职责边界如下，未发现可据此指定某个个人 maintainer 的材料：

| 职责 | 原 owner / 具体位置 |
| --- | --- |
| Core 接纳、独立符号模型 | 上游 HIA `hia_safe_core.py` |
| 最终 x86 字节解码与机器模型 | 上游 HIA `hia_safe_core_x64.py`，刻意不导入 encoder/lowering |
| 已安装 proof 的路由及绑定 | `HIAAgentService._independent_native_refinement`，2784–2879 |
| execution owner 的显式选择 | `_execution_owner`，181–189：scalar-call、selfhost leaf、selfhost owner 各自保留 |
| 接受所需 claim | `_required_claims`，3001–3037；必须是相同 native/context 上实际 proved 的 receipt |
| evaluation / adoption | 3090、3375 均调用原 required-claims gate；adoption 还保留 evaluation、ABI、slot、net-benefit 和 lease 合同 |
| 部署、安装、worker 选择及权限 | 原 runtime 管理者及其配置/发行流程；本 repository 的数学候选或研究 context 不授予这些权限 |

上游实施后必须通过其既有 source/native/release qualification，再由原
runtime owner 显式选择新 profile，重新发现 catalog/manifest 并冻结新的
context。旧 receipt 的 `unsupported` 和旧 worker 身份必须保留。禁止
直接修改当前安装树使原 claim 变成 proved，禁止复用要求 proved 的旧
guard/context 去执行本研究 ELF，也不应把新增 opcode 范围藏进已有 profile。

本轮已经在 `hepta-private-ci` 内完成可独立复核的 decoder 边界证据；
生产 verifier 的两个补齐切片属于上游 HIA 及其发行 owner。本轮未实施
这些上游变更，也未声称全 HCSN flow、持久状态 native 端到端或生产资格。

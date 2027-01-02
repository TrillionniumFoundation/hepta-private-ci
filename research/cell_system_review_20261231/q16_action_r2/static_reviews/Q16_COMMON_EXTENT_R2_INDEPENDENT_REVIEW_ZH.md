# Q16 R2 共同借用范围修正：限定独立静审

本次全文读取 R1→R2 的 9761 字节差异（SHA256 fcb7651f279d6609e62b2ff83b5dbf490d1e6a62e07ffa91faf175eea1b5a418）、R2 协议和拒绝构造；同时直接读取固定 Hepta `dc7c2d68440cc030426054e19665b6f20a85290a` 的 `hepta/hia_native_byte_abi.py`（Git blob 1c5e935b9544f824b1f589c36d34c8bf8a3aadce，6602 B，SHA256 65393efd9d0fee950b45e06976f07c917e77843ad6ba151e39f20c763e54be39）。未发现这一修正中必须阻断后续资格的错误。

## 官方 ABI 与拒绝层次

固定实现的 `normalize_exports` 为每个导出绑定一个 extent。原 `emit_wrapper` 对每个 readbuf/mutbuf 展开的 pointer/length 分别比较同一个 extent，在调用 Core 之前拒绝超长、非空 NULL、地址溢出和涉及可写借用的重叠。其 ABI 失败返回 status<<32，低 32 位 Core 结果为 0；这些失败分支不调用 Core，也不写调用者缓冲区。公共函数还保留已有显式 wrapper selection 路线；实际资格仍须使用原冻结的完整安装和选择守卫，不能仅凭本次静读替代环境验证。

因此 f0 的正确共同上限为 max(576,128,64)=576。旧 64 上限会先拒绝合法 576 字节输入。R2 不改变 Core 对三个逻辑长度各自的精确要求：

| 场景 | 入口层 | 预期结果 |
| --- | --- | --- |
| 输入 577 字节 | ABI extent | ABI 1 / Core 0，三缓冲区不变 |
| 工作区 65 字节 | 已满足 extent，进入 Core 长度检查 | ABI 0 / Core 0xffffffff，三缓冲区不变 |
| 工作区 577 字节 | ABI extent | ABI 1 / Core 0，三缓冲区不变 |
| 输出 129 字节或工作区 63 字节 | Core 精确长度检查 | ABI 0 / Core 0xffffffff，三缓冲区不变 |

别名用例仍是原 ABI 拒绝，未放宽借用或写入条件。成功仍要求原完整 128 字节输出及 64 字节工作区等于固定参考，拒绝仍要求全部原缓冲区不变。

## 精确变化和计数

独立按四个文件重建 unified diff，与冻结 9761 字节补丁逐字相同。HIA、reference、generator、source_builder、冻结学习输入和源码构造记录均逐字不变；`pair_catalog`、`rounding_cases`、`positive_cases` 三函数的原源码片段也逐字不变。协议的 acceptance 与 limits 对象完整相等，没有提高时间/内存/产物门或降低原通过条件。

静态循环计数为 55×31=1705 个保存前缀，2×31=62 个参数端点前缀，48−4+1=45 个 RNE/零动作成功边界，共 1812 正例。21 个字段/目录错误加 7 个长度场景为 28 个域或 extent 拒绝，另有 4 个 RNE 单位动作与 2 个极端质量单位动作，故非别名拒绝 34；再加原别名拒绝 1，合计 35。计划总数是 1812+35=1847 次 native ABI 调用，不能写成 1847 次都进入 Core；两个 extent 和一个别名场景在 ABI 前置拒绝。

driver、outer 联合验收及协议的 1847/1812/35 计数同步；原 1 assemble、2 emit、1 compile 计数没有改动。旧 R1 的 ABI 拒绝失败保持独立记录，不能将该失败转换成数值通过。

## 审查范围

另存 `Q16_R2_STATIC_SOURCE_COMPARISON.json` 记录机械源码比较和静态循环算术。本审阅没有导入/执行候选、参考或用例生成器，没有运行官方 compiler、VM、native，也没有重放旧科学请求。上文的计数是执行前预期，不是新的实际结果。

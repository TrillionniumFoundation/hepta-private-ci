# Q147 原生精确整数预检：V12 实际资格与证据闭合

## 已完成的结果

本轮已沿固定 HIA 普通入口完成解析、Core admission、native emission、编码检查与一次有界评价。25 个冻结输入分别由同一 Core 的 baseline / candidate 两个角色在 VM 和 native 执行，共 **50 次 VM、50 次 native**，全部返回状态、只读输入摘要、工作区摘要和完整证书摘要一致。这里两个角色承载相同算法；这是一项算术与接口资格，不是两个优化算法的性能比较。原权威控制器正常 exit 0，原 RESULT 的 completed / passed 均为 true。[1][2][3]

**100 次证书比较中，96 次比较完整 640 字节证书，4 次比较刻意声明为 639 字节的输出区。** 后四次属于长度拒绝用例，不能写成 100 次完整 640 字节证书。25 个输入包括 23 个公开边界用例和两个已有真实端点；没有新增 Actor、PMF、求解器、参数事务或生产采用。[1][2]

V12 的实质新增是：有限性、保护区原字相等和原中心平方范数的计算已进入 HIA 生成的原生整数程序。原中心、完整 checkpoint、producer 来源和当前事务的身份认证仍由 host 完成；本轮没有把它们宣称为 HIA 已认证的事实，也没有重新评价两个端点的策略质量。[1][4]

## 数学合同与实际数据布局

输入是三个互不重叠的 loan：

| loan | 类型 | 固定长度 | 内容 |
|---|---|---:|---|
| image | readbuf | 70,424 字节 | 64 字节头、4,324 个父网络 F64 原字、4,324 个候选原字、147 个原中心原字 |
| certificate | mutbuf | 640 字节 | 14 个 u64 头字段和 66 个 u64 整数 limbs |
| work | mutbuf | 8,192 字节 | 精确整数乘加、进位、减法的私有工作区 |

Q147 对应前三个输出行各 48 个权重和一个偏置。物理索引为每行的 `4128+48*r .. 4175+48*r` 及 `4320+r`，其中 `r=0,1,2`。其余 **4,177 个网络原字**必须与父件完全相同；这包括保护区中的正零与负零区别。原中心固定为历史 E6 的 1,176 字节 Q147，SHA256 为 `1683cd02a039d9d16d714418496a2aa9c5694cef270740bef3df2b49da54d38d`。[4][5]

对有限 binary64 原字，令指数域为 e、尾数域为 f、符号为 s，统一以 2^-1074 为单位解码：

- 次正规数及零：整数大小为 f；
- 正规数：整数大小为 (2^52+f)·2^(e−1)；
- 符号仅作用于该整数，正零与负零的整数值均为零；
- 指数域 2047 一律拒绝，包括无穷与 NaN。

因此平方范数是精确整数 S 乘以 2^-2148，其中 S 为 147 个候选字与原中心字的整数差的平方和。原冻结半径平方为

```text
501547100544088579179142412049 / 1267650600228229401496703205376
```

分母恰为 2^100，故精确门槛直接是 `501547100544088579179142412049 << 2048`。程序没有把半径或范数转回 F64 比较，也不通过改变中心来使候选通过。[4][5]

有限 binary64 整数大小小于 2^2098，两数之差小于 2^2099，147 项平方和小于 2^4206。66×64=4,224 位足够。实现使用 264 个 16 位 digits 累加 P 和 N，再作 S=P−N；对乘法系数、归一化进位、位移以及最终借位逐步检查。证明中明确区分“shift count 合法”与“高位没有被丢弃”：`shl.checked` 本身仅保证前者，后者依赖已给出的数值范围。[4]

## 资格范围

公开用例覆盖正负零、最小次正规数、正规/次正规相邻值、147 个最大有限异号/同值数、混合指数、精确半径的前驱/等值/后继、全部散布 Q 槽、三类保护区改动、父/候选/中心非有限字、两个头字段以及三类长度错误。[6]

两个真实端点继续使用既有输入、完整父 E6 和相同的原半径：

| 已有端点 | 本轮原生范数状态 | 完整证书 SHA256 |
|---|---:|---|
| guard RN32 V92 | 0 | db2a937888d1e0e492ca6763f5d6a88d0e4188b22f43d3923b2224758e7375c1 |
| naive RN32 V91 | 0 | 8cbef9e36a181ea5d87866c4744dea31efb485732e855748e5b48cef30dac893 |

两者都通过范数门并不矛盾：范数门只约束有限性、保护字和原中心半径，策略质量须由原来的 fresh Actor / PMF 门独立判断。V11 的正负质量事务是另一个已经完成的实验；V12 没有调用其历史质量摘要来代替新算术结果，也没有重跑其评价。[1][2]

50 个“角色×用例”的返回状态统计为：通过 20、长度拒绝 6、头字段拒绝 4、非有限拒绝 8、保护区拒绝 6、半径拒绝 6。每项同时有 VM 与 native 两个观察，所以证书比对数为 100。[7]

## 实际接口与来源边界

固定 compiler commit 为 `329f2fa161091262ae6f24bff91256a66047e4f5`；catalog SHA 为 `28673df88e8a1af7403b68c200f6c39df3f63bc9b3b491e349db07326395be2f`。两种导入格式——HIA assembly 与 canonical Core JSON——在普通 parser 输出上得到同一 70,153 字节 Core：

```text
dbbb720b1de1e9b54eda8b4e751b1bef401b205db677accaea3d649290aef3c2
```

两份实际 emitted native image 也逐字相等，均为 42,408 字节，SHA256：

```text
7410bf2cfcadae4315b48be83642c91fc141d57192259219214506e292d82174
```

16 个实际 selector 边界检查均证实 selector 未设置、selected owner 与 active owner 为 None、native identity 为零长度；没有改动 selector、切换实现或在拒绝后 fallback。此环境实际选中了已经审读的 reference byte wrapper。wrapper 检查任意至少一方可变的非空 loan 两两不相交；原生子进程分别分配三个存活映射，VM 观察同时确认三个 distinct roots。只援引一个未被选择的 wrapper 源码，不能替代这些实际来源记录。[1][7][8]

普通 measurements 保存完整缓冲区的 SHA，而非直接公开每个 native limb。carrier 对这些由实际 parent snapshot 产生的完整缓冲区摘要，与完整精确证书和 VM 观察逐项比对。本报告不声称已从原生进程重新下载 66 个 limb 的裸字数组。实际输入、证书和工作区摘要已逐项保留。[2][7]

## 真实成本及其范围

| 项目 | 实际结果 |
|---|---:|
| VM 用例执行 | 50，位于两个 reference 子进程 |
| native 调用 | 50，位于两个 native 子进程 |
| 最大单用例 VM steps | 489,969 |
| 源码推导的全输入 VM steps 上界 | 2,634,997 |
| 冻结单用例 VM limit | 10,000,000 |
| 两个 native 子进程累计 wall | 166,154,261 ns |
| native wall 预算 | 120,000,000,000 ns |
| 完整资格 wall | 19.623607077170163 秒 |
| carrier parent CPU | 4.423720598 秒 |
| 子进程累计 user / system CPU | 14.408073 / 0.078545 秒 |
| 新 Actor / PMF / solver / 参数事务 | 全部 0 |

native 子进程 wall 包含进程启动、序列化和 snapshot 等正常执行费用，不能当作纯算术内核的计时。120 秒是预算上限，不能写成实耗。原 HIA journal 共 84 对完整 intent/response；其中普通工具调用为 describe 1、artifact 5、context 1、candidate 2、verify 4、emit 2、evaluate 1、read 68。[1][3][7]

`FULL_COST_LEDGER.json` 原样保留，其 scope 是观测到的请求前缀，`external_costs_complete=false`、`full_search_cost_complete=false`。因此这里报告的是本次资格实际进程/工具费用，不宣称已经计齐整个研究史、未来部署或所有外部发现费用，也不以此次结果证明净优化收益。[3]

## 原件回收与 after-only 独立判定

远端 byte-only exporter 正常 exit 0，保留 166 个原始文件共 26,854,927 字节；ZIP 加一份导出 manifest，合计 167 个成员。1,860,206 字节 ZIP 的 29 个固定版本分块已全部耐久回收，整件 SHA256 为：

```text
ad95ca7cf2c2c2d8b37a61bbb3298778ab609e19ce8dbf922321089872d0da8b
```

after-only 审计在一次有界本地运行中逐件流式核对全部 166 个 SHA/CRC、独立 index 与嵌入 manifest、实际 owner 发出的结果/measurement/cost 引用、Core/native image、16 个 selector 记录与 84 对 journal 记录。随后只对保存的 25 个输入，用独立 Python 整数公式重建精确证书，与保存的 oracle 原字、实际 native snapshot 摘要及 VM 结果比对。该审计完成用时 0.3422456400003284 秒，外层 wall 0.4711235510039842 秒，0 新 HIA/VM/native/Actor/PMF/solver/参数调用。[7][9]

原 ZIP 留在私有证据目录，不公开 checkpoint、输入 word images、完整 measurements/workload、机器配置或 source-stage base64。公开白名单保留新源码、canonical Core / assembly、范围证明、固定协议的明确投影、实际结果、实际费用、逐用例摘要、判定脚本与原审计结果。公开源原字另封装于小型 source ZIP，防止发布格式化副本与已执行来源混淆；原科学来源以 manifest 和原协议 SHA 为准。[8][10]

## 下一步及尚未关闭的边界

下一项最小修订是在既有事务完成源/父/中心绑定后、首参数写入前，通过同一成本 owner 预留并执行这个原生门；全量原写集、fresh Actor/PMF 质量门、失败 inverse 规则保持。当前 V12 仅完成独立的数值与 ABI 资格，尚未执行该事务接合。

对另一族 196 字正文中的 B49，可在新显式 profile 中冻结独立索引、半径和输入布局后复用整数乘加核；本轮 Q147 的真实资格不能自动充作该新 profile 的资格。profile 方案与最小差异测试仍属于后继源码准备，不是已经完成的 B49 native 运行。

## 证据索引

1. `actual/RESULT.json`（原字）；`actual/ACTUAL_CONTROL_PROJECTION.json`。
2. `actual/ACTUAL_CASE_QUALIFICATION.json`（原字，含 50 个角色×用例记录）。
3. `actual/FULL_COST_LEDGER.json`（原字）；`actual/EVALUATION_RECEIPT.json`。
4. `proof/INTEGER_RANGE_PROOF_ZH.md`、`proof/SOURCE_BOUNDS_SPECIFIC.json`；`source/generate_preflight_core_v12.py`。
5. `source/preflight_contract_v12.py`；`protocol/PUBLIC_PROTOCOL.json`。
6. `protocol/QUALIFICATION_25_CASE_PLAN.json`，保留23→25的真实范围区别。
7. `afteronly/RESULT.json`、`afteronly/audit_saved_preflight_v12.py`。
8. `provenance/SOURCE_MANIFEST.json`、`provenance/PUBLIC_EXECUTED_SOURCE.zip`。
9. `afteronly/TERMINAL.json`、`afteronly/stdout`。
10. `provenance/ARCHIVE_CLOSURE.json`；公开文件范围由交付 publication map 固定。


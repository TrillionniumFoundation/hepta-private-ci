# Bulk HIA：三例原生数值资格的实际结果

新 bulk 候选的唯一冻结请求已完成，**原外层 exit 0**。原 RESULT、CLOSED、完整 679,196 字节 measurement 及原 provider 终态已读回；FAILURE 不存在。全部原件来自同一次请求，没有重跑。此前因观察通道故障而暂未获知的终态，现已用原身份对账闭合。

## 实际通过的范围

三个固定输入，各在服务的 baseline/candidate 两个角色中执行。两个角色使用的是**同一个新镜像**，所以实际是 3 个不同输入、6 次 CoreVM case 和 6 次 native kernel 调用；不是 6 个不同测试，也不是旧程序与新程序的全域比较。每个角色 warmup=0、repetitions=1。

| 固定输入 | 返回码 | 每个角色的 CoreVM 步数 | 输出 |
|---|---:|---:|---|
| ordinary 根查询，b=1/2、p=3/4、c=1/64、horizon=3 | 0 | 6,663,754 | 完整 106,136 字节摘要为 `8316b4980f5bcf6300d5e95d9aca5d3e749f0942f5088221b1416faad49fad21` |
| 配置 magic 改为 BAD! | 10 | 807 | 原输出逐字节摘要保持 `99d029f9350280b76599ef0476618256d1fe0b303866a6ac3a6b2ad0f1a459a7` |
| offset 32 的概率整数为 D+1=65,537 | 11 | 2,445 | 同样保持原输出 |

三个外部 buffer 的完整摘要在 CoreVM、native 报告和原 native 子进程退出后的 snapshot 中逐项一致；只读 config/query 保持不变，拒绝用例不修改输出。两次正常 case 的 6,663,754 步一致，低于源码条件上界 7,540,370，也低于保持原样的 **10,000,000 步/例** 服务门。六份 CoreVM ledger 都无存活的 Core owner、loan、chain 或 heap 资源。

固定源为 135,837 字节，SHA256 `9ab814164f9dd60b3ca60fd955a2dc97bde4657e8e28ec5547118bfac68e9444`；实际 ELF 为 150,008 字节，SHA256 `e3848ba6d5064a141ab3fbdfd90136dddf9dbc464695c168ae8cbf30bd2959f2`，严格等于此前 compile-only 的新镜像。Hepta 安装保持 `4959d90065628ef211531e7272e74d4f980d11b3` 和原 backend/catalog/worker 身份。实际计数为 **2 次编译发射、1 次 evaluate、6 个 reference case、6 次 native kernel 调用、0 adopt、0 owned invocation**。

## 两个 workload SHA 为什么不同

磁盘上冻结的 ADMISSION_WORKLOAD 文件有 650,493 字节，SHA256 为
`079161cc50c28055ec862f8564ac8a2f370bd4098cf4dba440d19424ba48931e`。它的内容是 canonical JSON 后跟一个 LF。
原 Session.freeze 按同一对象产生不带该 LF 的 650,492 字节 artifact，其 SHA256 为
`d6d6e06ef6b6160e10f76bcfc3cad3dee4043e326f5e2c8214cb735c1c9fd966`。本次已从此前完整保留且验过的 build ZIP 原文件独立计算这两个身份；它们不是输入内容变化，也没有改动任何冻结数据。原 context 与 measurement 绑定后一种 artifact 身份。

## 原计数、耗时和关闭

reference 两个子进程的 wall time 为 6.810166202 秒和 6.732752287 秒；native 两个子进程的 wall time 为 0.084724422 秒和 0.084974354 秒。六次 kernel 的 ctypes 内部调用计时合计 0.003007372 秒；这个范围包含 FFI 调用开销，排除了 snapshot reset 和完整字节散列，不能将它当作整个请求延迟。

原 wrapper 在结果出版前记录 27.355499688001146 秒；provider 原创建至终态发布记录相隔 28.539 秒。父进程 CPU user/system 为 4.501722 / 0.432317 秒，已收割子进程为 13.962636 / 0.114367 秒。context 总墙钟保持原数值 R2 的 600 秒，native 两批累计门仍为 5 秒；此前 compile-only 单独使用的 120 秒 context 未被修改或复用。

服务和 journal 的原关闭回执均成立。所有四个计算子进程确认退出，原父 PID 在之后保管时也不存在。没有创建 slot owner。完整 cost ledger 继续明确 external costs 和 full search costs 不完整；本结果不宣称全搜索净收益。

## 证据与剩余边界

完整私密归档有 **111 成员**，其中 110 个被 manifest 指定的成员逐字节 SHA 与 CRC 均通过；本地再验得到同样结果。ZIP 为 934026 字节，SHA256 `997004c4bb83018c7ade0b650c9bccf0bfdb925d2dbcabec2c208c0b667fea13`。原 measurement SHA256 为 `ab352ff4fee3092f3ae82c4f484748a5bb2370bb02997a4f2656b9c023df824e`。原宿主账户路径、session/lease 标识和工具原回执留在私密证据中。

这是原三例的 CoreVM/native **全 buffer 摘要一致性资格**。evaluate 没有返回可用于本层解码的完整新输出帧，因此本请求没有直接核出根 Q=413/512、15 个路径节点、10 个唯一(k,h)坐标，也没有 owner 当前性或 Cell/Agentd 资格。expected stopping time=19/8 和 success=27/32 仍只是冻结理论 oracle。下一步的完整帧资格须建立新的明确 profile、原 owner/receipt/artifact 关系和独立执行协议；不能在已过期旧 context 上补 adopt。

旧 R2 在首个 CoreVM case 的 10,000,001 步失败和 native=0 仍原样保留。新结果来自另一个经过审查、三 helper 改动有源码边界的新 bulk 候选；没有跳过原 reference 门，也没有改大服务步数预算。全宽 ABI、任意输入、整个语言 soundness 或独立 backend refinement 仍未由这三例证明。

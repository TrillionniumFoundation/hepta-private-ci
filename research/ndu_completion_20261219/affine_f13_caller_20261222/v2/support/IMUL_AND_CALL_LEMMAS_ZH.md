# f13：固定整数乘法与单一 f12 调用的下一片

## 精确对象与最小增量

同一实际 affine image 的 f13 为 [26802,29314)，2512 B，SHA e1a5cf8672fdf7a9c141a2c2aa4cd38389c34aaac7979a2d584e8d40f6c74710。原函数源 2406 B，SHA 5ed92d52f6caf46048d308a5ee09a5d902c4f3c7298d734748c7e478f7159cb9；7 个 Core 块、52 个操作、82 个 first-encounter SSA 名称。整 image、原 Core 与六来源输入仍由已冻结 R2 绑定器验证。本片仅源码，未导入或运行。

唯一调用位于 local 2470 / absolute 29272，目标 f12=23309；完整 marshalling 窗口 [29202,29291) 共 89 B。四参数按原源码 v61,v91,v85,v94 的顺序，从 RBP 偏移 −784,−1264,−1168,−1312 复制到 16 字节步幅表；结果存回 −1328。实际 parent frame 为 1904 B，scratch argument 表 −1904 起 64 B，result 表 −1392 起 8 B。

旧 call-capsule validate_layout 的 arity≤3 原门保持原字节。本片新增 validate_layout4 只接受上面这一固定四参数、帧和完整区间，不放宽旧门。未来 child f12 组合栈前提为 8192 B；加 caller 的 1904 B 和两个 8 B 返回/帧字，实际覆盖 10112 B，以显式 12288 B 组合分离假设包住。每个父普通栈操作仍使用原 4096 B 门；这不是 H 内存预算扩大或已观察映射。

## 原 d3 IMUL 语义与低积引理

四个实际编码均为 48 0f af c1，local PC 1832、1857、1882、1907，目标 RAX、源 RCX。新 decoder 只接受固定 REX.W、寄存器形式和这四处精确位置；不是新增原生 F64 opcode。

固定 d3 的 hepta/hia_safe_core_x64.py（20925 B，SHA 8a6e2248ecf57df25718b59e918cd6c0db1090ec1898a8d902e42efb75e762a7）已有双操作数 IMUL：先读取两个旧寄存器，符号扩展到 128 位，保留低 64 位；CF 是该 128 位有符号积与低积符号扩展是否不同；ZF 为每次执行新建任意布尔值。后继 machine 复用这段精确语义，不把 unsigned overflow 当 CF，不对未定义 ZF 赋确定值。

设 M=2^64，输入字 x,y∈[0,M)，其有符号解释为 xs=x−ex M、ys=y−ey M，ex,ey∈{0,1}。因此 xs ys−xy 是 M 的整数倍，Extract(63,0,xs ys)=(xy mod M)。这恰对应 Core int.mul.wrap 对 u64 的结果，包括全部 overflow 和两个操作数别名。CF/ZF 必须按上述独立语义建模，低积等式本身不能授权错误 flags。四个分肢乘法到原软件 binary64 数学的关联另由已保存源码证明给出，本片不重写它。

## 条件组合的边界

f13 Core 保留原 7 块和全部操作，对唯一 f12 调用使用共享纯字返回/abort 函数。机器端将从实际 scratch 地址独立读四参数后应用同一函数。待完整 caller checker 验证内存、ABI、覆盖、返回/abort 与外部字节，才有条件源→固定 image 的局部等价命题。

本片不嵌入 f12 的实际通过值。最终入口必须读取其真实完整证据，确认同一完整 Core/image 与 f10/f11 的传递前提；即使得到该证据，也仍要求 immutable text、与整个可写组合栈/result 分离、callee frame/termination 以及调用者实际到达 private entry。文件 SHA 不证明硬件映射。

## 对完整 affine 的具体剩余依赖

原 f0 源的静态调用语法为 f1 三处、f3 九处、f4 六处、f13 一处、f8 两处；这些是代码位置数，不是动态调用/MAC。f13 的直接依赖只有 f12；f8 还依赖已核 f6 与尚需完整 loop/refinement 的 f7。与 f0 无关的 f5、f9、f14 不作为这次最小路径的新任务。

f1/f3 各有固定八次字节循环及 readbuf/mutbuf 边界/abort 前缀，尚未由本 scalar 证明覆盖。f0 的双循环、三个外部缓冲区、最后原子输出复制和公共 wrapper 的 pointer/length/alias/overflow 门仍须独立连接。此片不是 public lowering_refinement、整个 affine、硬件 ISA 或生产采用；所有旧源码、image 和已有 proof profile 均不修改。

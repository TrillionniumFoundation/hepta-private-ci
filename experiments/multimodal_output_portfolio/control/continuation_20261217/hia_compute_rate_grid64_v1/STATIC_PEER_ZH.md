# HIA grid64 标量候选独立静审
状态：PASS_STATIC_UNDER_DECLARED_INTEGER_SEMANTICS；不是 HIA admission／VM／native 通过。
## 实读与精确身份
全文读源 5f3fe06a88d29264c11713444b4dbdb9fdefe043（227 行／12,067 B，SHA256 4c9a0c7b6d05c5b0a5766fd843fd5b9c8024988411506424c170989982199da6）。
全文读合同 4360f105d1ea3d7593fc539b52f17b51d3dcee2d（58 行）和 PLAN 2ab92022510a9588e6a5e51c7cae9149d26ead7c。
对照冻结 Python 8e77dc638c587c9398879c599ec8af1e4d21a80b 的 domain、root24、solve、pack 与独立 p96 oracle 接口；没有运行或重放任何 case。
全文读实际 grammar 343bb1586547965232f85fa3ba57141aead69cf5、backend 18a4af739b79f0b30cc0fb1a58bedcda7563df02；Core 057c4874d37f9a42ae0bf749680987f18ae1dd97 取完整字节并实读标量／SSA／effects／export 相关段，未冒称本轮重读全部 831 行。
以上源 Git／UTF-8 字节／SHA256 独立重算同针。没有 AST、assembly parser、候选 import、HIA verify、VM/native、H 进程或 ref 修改。
## 算法逐步对应
输入先拒负数／48、44 位之外高位；逐 12-bit h lane ≤2048、11-bit d lane ≤1024，减 h 偏移 1024 后恰为四个合法整数域。
这层打包 ABI 不接 Python 的 bool/list 类型；不同入口的类型拒绝不得冒称同一测试已执行。
root_floor28 在内部实际 n≤2^54 上保持 low²≤n<high²。初宽 2^28，每次中点令宽恰减半，28 轮宽 1，返回 floor。
mid<2^28、mid²<2^56；全部正整数除 2 与向下除一致，ceil 只在平方严格小于 n 时加 1。
k=0 的缓存根 1 为 2^24，前沿精确 (h+8d)2^24；无需调用根程序。
归纳不变量：round 的 k 是已分配数，ln/un 是 sqrt((k+1)2^48) 的端点，lo/up 是该坐标当前前沿。
严格 greater 比较按 0→3 扫描，故最大 L 并列选最小 index，与 Python key=(L,-index) 相同。
δ 的四项先排除 winner 再与 0 取 max，恰为 max(0,max_other U−L_winner)，没有把 winner 自身区间宽误计为竞争者。
所有 k+1 虽被先计算，round 前各 k≤63，均安全；只赢家的 count 被 select 提交。
前 63 轮 refresh 以赢家旧 ln/un 作为新 k 的根，再求新 k+1；不改其他通道。第 64 轮直接 finish，没有 roots[65]。
因此条件于所声明指令语义，每个合法 packed 输入的四 counts／gap／packed 均与冻结 solve 同一算法，而不是仅比较近似目标值。
## 类型、范围与结束性
root_loop 的 4 参数、round 的 30 参数、refresh 的 31 参数及五值 finish 对应完整；block 只使用本地参数／前序局部值，内部 call 的 i64 参数／返回与 trap effect 对齐。
源仅导出 allocate_grid64；root 的合法内部域不是任意外部 n 的承诺。没有递归、owner、buffer、外部调用或浮点。
前沿 |值|<2^41、相减 <2^42；每条 U−L≤16d≤2^14。max-L 给每步 δ≤2^14，64 步 gap≤2^20。
四 counts∈[0,64]、和 64；低 28 位四个 7-bit lane 不交叠。gap=2^20 合法，其左移 28 位占第 48 位；总返回 <2^49，不是 48 位格式。
int.shl.checked 只检查移位数并截丢高位，源的安全性另由 n≤2^54 与 packed<2^49 证明，不能从 checked 名称推断无溢出。
非赢家 select 的中间算术也已纳边界；负 h 的乘法／减法均处于 i64。
最多 63 次 root call、每次 28 轮；是手证算法界，不是实际 VM ticks、CPU、栈帧或 OS 内存。
## 资格边界
当前 source/PLAN 的 ready=false、canonical Core／workload／host／资源等 null 保留。历史 native 资格不外推到本带循环 signed 程序。
真实 backend 支持所用标量 opcode／两 i64 入与单 i64 出；仍须 ROOT 实际 admission、lowering、frame、VM/native 及资源原件。
本审阅没有取回／比对 ROOT 成功 Python 运行的全部 16 原数组，故不声称已完成实际逐值接收。
后续应把真实 h/d 数组按冻结 ABI 打包，逐项核 counts、gap、packed；另核非法 packed 输入返回 −1。仅值区间或近似 gap 不够。
p96 穷举是 Python 参考独立 oracle；HIA 源没有实现 p96、CE/log、一般 NDU、带 signed d 的后续算法或自然模型收益。
未见当前整数源／接口范围内静态阻断；无源码修改建议，不替代任何正常执行门。

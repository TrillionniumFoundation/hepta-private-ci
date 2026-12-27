# 多噪声 C0 原生参考 worker：第一版源码

本目录把已冻结的多噪声 C0 与隐式 VJP 公式实现为独立 Rust/std 程序。它是可供真实编译与合成数值资格的源码，不是已通过的内核。当前没有执行 rustc、候选二进制、测试、模型、native 数值、目标读取或科学 normal。已有 scalar worker、HIA manifest/ref、48 次二分的 manufactured numeric 源码均保持原件。

## 1. 真正的调用路径

`main.rs → protocol::run → Session::handle → c0::forward / c0::vjp`。每个新 primal 的全部输入词、根、风险、中间量、偏导、残差和范围检查结果由同一次返回输出；VJP 只能使用这个活进程实际发出的不可变 primal。`MAX_SELECT/MAX_VJP` 选择有限动作的最大根，并返回每个动作的完整梯度布局。

Rust 代码只用 std。没有 Python 数值代理、Cargo 外部依赖、网络、文件读取、模型加载、HIA 调用或产品主仓改动。`sha256.rs` 只是标准 SHA-256 身份实现，Q01 给出公开已知答案的功能核对；不涉及密码分析。

## 2. 数值模型及完整偏导

每个 child 行严格是 `[plus, minus]`，不能按旧 scalar 的 minus/plus 顺序直接替换。

\[
\mu=\frac{1}{2m}\sum_j(c_{j+}+c_{j-}),\quad
z_j=\frac{c_{j+}-c_{j-}}{2\sqrt{mh}},\quad
(1+\beta h)y+\kappa h y^3=\mu+h\ell-\nu hR(z).
\]

`coefficients` 的顺序为 `ell,beta,kappa,nu`。`h` 是调用方给出的完整 F64 模型词，固定在本次求导之外；没有转换到整数微秒。两个风险分别为 `sum tanh(z_j)^2` 和 `tanh(norm(z))^2`。后者用逐项 `hypot` 得到范数，在 `norm==0` 分支直接返回零风险梯度；非零小范数没有阈值截断。

令 `g=∇R`、`D=1+beta*h+3*kappa*h*y²`、`a=seed/D`：

\[
\bar c_{j\pm}=a\left(\frac1{2m}\mp\frac{\nu h g_j}{2\sqrt{mh}}\right),\qquad
(\bar\ell,\bar\beta,\bar\kappa,\bar\nu)
=(ah,-ahy,-ahy^3,-ahR).
\]

这包含四个系数槽，零系数也不自动删除其导数。ell 是外生独立槽；若上游 ell 本身依赖状态、参数或系数，调用方须把那条链加一次。费用位于本原语外；`net=y-fee` 的费用余切为 `-seed`，worker 没有默默扣费。

该实现计算的是**实数隐式公式在保存 F64 根上的数值值**，不是 64 次二分或 std/libm 浮点指令图的 AD，也不是 hard codec 梯度。普通根残差不自动成为实数残差外包。

## 3. 精确输入 CFL 与浮点返回门

范围固定为 `m=1..8`，`h∈[2^-16,1]`，children 与 ell 在 `[-8,8]`，beta/kappa/nu 在 `[0,1]`，种子绝对值至多 65536。所有请求数值必须有限。

`dyadic.rs` 将 nu、h 的原词解码为整数尾数乘二次幂，精确检查

\[
16m\nu^2h\le27.
\]

三个尾数各不到 53 位；乘上 `16m≤128` 后整数不到 166 位。三个 u64 limb 足够，u128 只用于单次乘积和进位。比较先比位长，再仅在必要时构造 `27<<shift`，不会为次正规 nu 构造几千位整数。本模块没有通用大整数 API。

这个输入门包含实数 CFL 等号。另一个独立的浮点门检查实际返回 child partial `>=0`、有限值和求和残差；负 partial 不裁到零，零 partial 可通过。负种子对应非正 child bars。精确 CFL 不保证舍入后的全部 partial 一定通过，所以数值拒绝仍有可能且完整返回须保留。

求根使用固定 64 次二分，立方显式写成 `(y*y)*y`；普通 F64 初始界、端点、宽度、根、残差全部返回。当前根残差门是 `1e-12`。这是新 native 算法的明确版本，不修改先前 48 次二分源码或它的实验门限。

## 4. 有限 max 与类型/身份

`MAX_SELECT` 只接收 1..8 个已发出、互不重复的 primal handle；m、风险枚举及 h 原词相同。所有动作根及其 request SHA 都进入返回。第一次最大值获选，只有严格更大才替换；`+0` 与 `-0` 按数值相等并保留第一次根的原词。没有 isclose。

并列处，该规则仅给一个分支/Clarke 选择，不能表示所有方向导数。F64 的“最大”也不自动证明实数根的最大，后者需独立区间与间隔。`MAX_VJP` 将 seed 送入获选分支，其余动作梯度完整置零。若动作输入在上层共享同一参数，调用方按真实共享关系合并这些槽，不得重复加链。

上下文只活在当前进程；VJP 绑定 source/profile 与原请求 SHA，每个 primal 最多一次。未知、重复、跨 source、形状错误、非有限输入或任何拒绝均停止会话。QUIT 结束该协议会话；调用方不得在 QUIT 后发送仍希望被执行的命令，也不能把未获应答的多余输入算作完成。

## 5. 记录与失败边界

规范传输是 sorted-key compact ASCII JSON，每条一个 LF，F64 为 16 位小写 hex。请求摘要不含 LF，持久文件的摘要包含 LF。输入单行 32768 B、4096 条命令、1024 个上下文均有硬上限。

worker 的 `complete_returns` 只表示完整数值结构已产生，不等于宿主已经记录或持久 ACK。stdout flush 也不是 fsync。宿主后续资格必须先保留请求/意图，再保留全部返回、错误、完整两流，分别核 returned/recorded/durable/unknown；源后验、QUIT/exit0、normal 完整终态及归档 SHA/CRC/EOF 共同决定成功。

如果数值检查拒绝完整 primal/VJP，worker 仍输出完整原返回和 `numerical_admitted=false` 后退出失败；禁止自动 fallback、截断身份、重复计算或修补返回词。输入准入错误没有完整 primal，但原请求由调用方先保留，错误给出原请求摘要与实际前缀计数。

## 6. 首轮纯数据矩阵与当前证据

`TEST_MATRIX.json` 固定 Q01–Q16。全部通过时计划有 88 个 fresh forward、17 个成功 VJP，另 3 个明确非法 seed 的拒绝尝试。两个风险各对四个 children 和四个系数做两个步长的独立差分，共 32 个对照、64 个扰动 forward；另检查隐式 JVP 与 VJP 的内积一致性。解析线性例、零/极小半径、精确 CFL 邻词、并列 max、完整协议与错误会话分别覆盖不同风险。

这些只是**未执行的固定测试源码与计划数**。每次返回先打印完整词再断言，后续授权 normal 必须保留完整 stdout/stderr。测试里的 synthetic source/profile SHA 只用于内存协议例，不冒充真实编译的来源身份。

`execution/COMPILE_ONLY.py` 的实际未来工作仅为工具版本查询、worker 编译、test 二进制编译。它不会运行生成物，连 `--help` 或 `--list` 也不会运行。保留两个 ELF 的实际 SHA、全部编译两流、source-before/after 与完整归档。编译成功也不是十六组通过，更不是当前主仓 CI、Runtime 注册或 HIA 浮点内核已完成。

## 7. 预算与下一步

准备的 normal 合同为 240 s、1 CPU、1 GiB、nice 15；两个 rustc 依次执行，每个最多 90 s wall/75–90 CPU s，outer 30–200 CPU s，版本查询 5–10 CPU s。子进程 hard CPU 不超过父进程继承的 hard 200，避免以前出现过的 setrlimit 提升错误。它们是分别声明的上限，不是成功承诺，也不把 outer 开销伪装成子进程费用。

编译源/产物采用 create-only、完整 SHA 读回和流式归档。输入仅使用已有 Python/Rust 工具；系统 linker 与当前 Rust host libraries 在实际编译时逐字记录前后，不安装、不联网。这个 selected build closure 不声称覆盖全部 OS 共享库。真实数值资格前仍须另冻结编译 ELF、运行环境、实际 raw 请求/返回记录器及独立 normal 授权。

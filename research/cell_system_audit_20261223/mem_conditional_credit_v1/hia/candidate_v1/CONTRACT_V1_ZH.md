# MEM direct-quarter：新 HIA forward 与安全返回适配候选 V1

## 1. 本切片的出口与边界

本版本只增加一个有参数的实际 forward：读取已经由上层真实 head 选出的 θ，原生计算 m=θ/4。
它是受限 direct-writer 功能 profile，不是 SequenceReader forward，不是学习收益或 RSI 结果。
本目录没有修改仓库、lib.rs、旧 MEM、旧 version_trace、CJ03、CJ04 或 HPTAMR01。
head 来源、真实 owner、权限、时钟、READ/outcome 与参数采用由其他已分工的调用链负责。
当前所有文件均为静态候选；本冻结时 render、assembler、compiler、f0、Rust、训练、正式数据次数均为 0。

## 2. 原生 ABI 与完整字节

Q=2^24，输入恰为 128 字节，输出容量至少 128，workspace 长度恰为 0。
f0 的返回为 u32；B3 编译器的独立入口返回仍为完整 u64，不得混用。
平台固定 Linux x86_64、SysV、little endian；实际 ELF、调用帧和依赖在构建后另审。
所有字段按 ABI_V1.json；输入 magic HPMDWI01、输出 HPMDWO01、版本 1。
word2 是有符号 i64 θ；word3 输入必须为零，输出是有符号 i64 m。
bytes32:64 是 owner-bound context；bytes64:96 是完整输入 binding；两者不能全零。
word12–15 全零保留；成功输出除 magic 和 word3 外逐字 echo 原输入。

Core 检查顺序固定：input/workspace 长度 → 输出容量 → header/保留字段/非零身份 → θ 范围 → 4Z 格点。
Core 只检查 context/binding 非零并 echo；完整 binding 重算及其来源在 host。
binding 为 SHA-256(domain || frame-with-zero-binding)，域为 hepta.mem.direct-quarter.frame.v1 后接 NUL。
这是完整性/关联键，不证明任意输入来自真实 parameter owner；library digest 另由 owner/request 绑定。
所有检查、加载和除法完成后才开始 16 次 store；所有拒绝路径无 store。

## 3. 逐表达式算术与有限灵敏度

合法 θ 满足 −Q≤θ≤Q 且 θ mod 4=0。先判范围，随后才做有符号余数和除法。
因此不会对 i64::MIN 求负，也不存在 i64::MIN/−1、零除或中间溢出。
除数固定为 4；合法格点的 θ/4 是整数，故 signed division 的舍入规则不改变结果。
m∈[−Q/4,Q/4]=[−4194304,4194304]，写回 i64 无截断或饱和。
输入 word2 的 bitcast 保留有符号二进制表示；域外极值只走零写拒绝。
校验前不使用 θ 作为地址、长度、索引或循环上界；索引 0..15 全部是文本期常量。

连续扩展使用 θ_real=θ/Q、m_real=θ_real/4，条件导数为 1/4。
实际整数函数只定义在合法格点；不能声称它在任意实数上具有普通整数导数。
对同一直接线性 profile 的合法格点差，Δm=Δθ/4 恰好成立；此处没有近似的时序梯度。
固定特征/其他参数、同一个写入来源与同一条件初态是该解释的前提。

## 4. 原 trace 的正确复用

旧 trace 库原件不变；它已经完成的 220 native + 6 host 是旧版本结果。
新 safe adapter 只准备消费原 ABI，不把旧通过记录当作新 Rust 适配器已通过。
本 profile 的原生生产链须是真实 genesis → BIRTH → ADVANCE(b=Q/4)，其余输入按旧合同。
从零初态得到 E=Q/4；必须保留这两个实际返回、源/库/命令/context 及前驱状态。
之后冻结该 origin 的状态，MEM HOLD 不调用 ADVANCE。不能把 q=.75 当作持久 MEM HOLD 的衰减。

真实 READ 选定 first 或 latest 的来源并取得 m，迟到目标 y∈[−Q/4,Q/4]。
若本 profile 的损失为 L=((m−y)/Q)^2，外生 READ 位置固定，则 g_q24=2(m−y)∈[−Q,Q]。
对该冻结 E 的实际 trace READ 给 C_q24=RNE(E*g/Q)=RNE(g/4)；READ 不推进 tick，不改状态。
|E*g|≤Q²/4=2^46；通用旧适配器的 |E|≤Q+2 给乘积小于 2^49，i128 校验路径足够。
已有版本标识或槽位不能代替数值 E；新 origin 必须持有真实已返回的完整 trace 状态。

多个已授权信用先做有界整数累加；再 RNE(η*C/Q)，再单独投影 4Z，保留两次 ties-to-even。
不得把两次舍入合并成另一个公式；累积生命周期的上界也不能用 8×8 在途数量替代。
信用提案只指向原 θ/head；不能给推进后的 CURRENT 静默应用旧信用。
上述损失/候选算法不由本 forward 资格执行；最终 owner 消费切片另行冻结并实际验证。

## 5. Rust 安全接口与原始失败留存

forward_port.rs 暴露 CellDirectQuarterRequestV1 / NativeReturnV1 / ReceiptV1 / PortV1。
cell_version_trace.rs 暴露相应 CellVersionTrace 类型及 OperationV1。
cell_version_trace_state.rs 是私有子模块；父模块仅 re-export StateV1。
不修改 lib.rs；最终接线、构建和 repository 资格由共同 owner 切片统一安排。

Request::new/decode 是纯结构/完整 binding 校验，不授予 dispatch、MEM 或 parameter authority。
Request::dispatch 先比实际 port 的 library_digest，再唯一一次调用 invoke，直接返回未经语义过滤的 raw。
owner 必须在调用前 fsync BEGIN；得到 raw 后先保留完整原始返回，再调用 validate_return。
未知或缺失 reply 保持 UNKNOWN/pending；任何失败无自动重派发、无静默重新计算。
冷材料 decode/validate 无 native 调用，不补造 Admitted token。

Raw 包含 status 与 input/output/workspace 的 before/after 六个完整 guarded buffer。
forward 每个 input/output buffer 固定 160 字节，workspace 每个为 32；trace 对应 864/864/32。
每边 16 字节 redzone；input=D3，output 初始=A5，workspace=C7。
这是受信 host port 的物理 buffer 合同；trait 不是任意实现的真实性或资源证明。
owner 序列化必须维持该有界合同；非法长度的故障 metadata 不得被当作成功完整帧。
validate_return 逐字检查输入、不变 workspace、redzones、输出尾部、status 和完整预期输出。
成功 Receipt 保存实际 raw；失败 raw 仍由 caller 持有，不因校验错误被吞掉。
State::decode 只证明结构合法，不能单独证明该状态从真实零出生链而来。

## 6. 新 forward 的必要有限资格

固定 33 次原生调用：10 成功，23 Core 拒绝；另 6 次 host 拒绝，后者原生增量为零。
完整顺序在 PROTOCOL_V1.json 与 direct_cases.py，不能换案例或失败后重跑。
成功覆盖 ±Q、相邻格点、±8/±4/0、160 字节较长输出的完整尾部。
Core 拒绝覆盖 magic/version、空 context/binding、全部 5 个 reserved word、四种越界、四种非格点、
两种 input 长度、两种输出不足、非空 workspace，以及 shape 优先于 short-output。
无效 Core 帧按需要重新绑定后实际入核；host binding 负例另列，不能混成原生拒绝。

独立 direct_reference.py 仅用 literal bytes 与 Fraction，不导入 generator/emitter/native。
每次调用前保留 input.frame、三份 before buffer 和 BEGIN，文件及父目录 fsync。
调用后保留全部三份 after buffer、实际 u32 返回、原计时和 RETURN；之后才比较 oracle。
发生原生 trap/超时/进程取消时，保留已有原件；BEGIN 后缺 RETURN 不能追认零调用。
单次 f0 计时只覆盖调用本身；完整 child/wrapper 与外部原始终态另行记账。
check_direct_retained.py 从原件重算完整输入/输出/guard/tail/顺序/计数，不打开 ELF。

本资格不运行旧 MEM/trace、不运行 Reader、不训练、不读取正式数据。
它不能代替伴随 owner 的真实 head→forward→MEM commit→cold READ→credit 消费验收。
后续该纵向验收应核：库/来源错配零提交、raw 错误保留、HOLD 零 advance、
冷回读零 dispatch、first/latest 分别指向真实写入、迟到信用不续期、不越权采用。
这些是下一共同源码切片的出口，不在本 33+6 分母内。

## 7. 构建与执行分阶段门

build_direct.py 分 render 与 build；前者只得到文本/assembled program，后者只消费已冻结 render 原件。
旧 254 compiler 文件、B3 image、recovery receipt 全部前后绑定；只允许一次实际 B3 入口。
复用 b3_transport.py 原字节：CPU10s/AS256MiB/stack8MiB/FSIZE1MiB/NOFILE32，只保持或降低继承限制。
若继承 FSIZE 无法容纳 1MiB 输出，拒绝；不能提升父级 hard limit。
compiler 前写 DISPATCH_INTENT；其后缺 marker 或 reply 仍是 [0,1]，不冒称零。
只有完整 u64 返回、状态、1MiB 原输出、source/image/output 身份都一致才确认一次。
新 build 内部 linker 固定 exact executable SHA；不隐式改 compiler、linker、账户或资源重试。

优先采用已存在 HeptaRuntime Colab CPU600 profile；这不是对当前账户可用性的判断。
先读实际 profile/readiness/继承限制，冻结 wrapper 与 render/input/artifact 身份后才可执行一次。
本冻结没有实际云 wrapper/input 包的最终 hashes，EXECUTION_PLAN 明确 pending，不能直接派发。
Colab 无资源时保留原准入失败；任何 fallback 必须独立说明主机/限制变化并取得新 GO。

actual ELF 生成后另行只读核 ABI、依赖、实际帧/调用图及栈上界，禁止在此时顺手 dlopen 探测。
application runner 要求新的 build receipt、实际 ELF admission、源 manifest、解释器及 root GO 全部精确绑定。
application inner30s、artifact checker30s、wrapper120s，外部 provider/h 终态是另一个必要门。
科学原件逻辑上界8MiB，预留64KiB最终报告；每文件≤1MiB、总数≤450。
最后统一 sample 后的报告写出/print/exit 尾部用外部权威终态说明，不声称自计量闭环。
全局一次部署/构建/资格成功不能证明任意 trait、任意 writer、七谱系闭环或净学习效用。

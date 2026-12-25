# 八槽版本资格迹：冻结实现与有限资格合同 V1

## 1. 当前范围与来源

这是一项独立研究内核候选，尚未生成 Core、构建或执行。原始设计、V2 补充稿与 draft-a 六源保持原件；本冻结实现不改 A1、B1、CJ04、原库、默认 HIA 安装或任何 Git ref。原始来源身份见 REFERENCE_PINS.json。编译使用固定 ef784… 的 B3 映像及完整 254 文件恢复来源，不将旧 A1 成功当成本核成功。

本核只提供固定八槽、独立参数坐标、标量状态的 birth / advance / read。满槽拒绝，不截断、不覆盖旧版本。它不是生产 owner，不提供持久写、签发权限、任务评分、参数采纳或 RSI。

## 2. 条件连续参考与整数语义

令 Q=2^24，原步递推 x⁺=(3/4)x+b_t θ_{v_t}+u_t；对每个独立版本参数 θ_v 求条件参考灵敏度时，b_t、u_t、g_t、版本日程以及初态均固定且与所求参数独立。缺少这些条件时，还会出现系数、路由或初态的导数项。本实现没有替这些额外项给界。

版本出生 E_v=0。每一原 advance 推进所有已保留版本；仅 active 版本注入当前 b。b、g 是同一参考中的精确 Q24 输入：|b_int|≤Q/4，|g_int|≤Q。若它们近似其他真实量，误差需另外传播。

整数更新只有整体一次 RNE：
E_int⁺=RNE((3 E_int+4 b_active,int)/4)。
不得替换成 RNE(3E/4)+b；E=2、b=1 时两式分别为 2 和 3。
read 的每槽输出为 C_int=RNE(E_int g_int/Q)。birth 与 advance 要求 g=0，输出全部 credit 为零；birth 同时要求 b=0，read 要求 b=0。

从真实零出生历史出发，一次更新误差≤1/(2Q)。若某槽已经经过 n 个原 advance，则
|Ê−E|≤(1−(3/4)^n)·2/Q≤2/Q；
每槽 read 信用误差≤|g|·2/Q+1/(2Q)≤5/(2Q)。
这两个界是每槽标量界；本资格不把八槽范数误差也写成相同标量常数。完整独立块可进一步使用平方和，但不在本版新增实验。

|E_int|≤Q+2 是闭合的整数范围：|3E+4b|≤4Q+6，故单次 RNE 的最大绝对输出≤Q+2。退休输入 b=0 后，E=±1、±2 可以在 RNE 下停住。不能声称存储的整数迹严格几何归零。抽象无限重复规则的误差极限与本 ABI 总原步≤128 的有限域须分开。本版满槽直接拒绝，不借用连续尾界默许丢槽；16 步最大连续注入幅度为 1−(3/4)^16。

## 3. ABI 与完整结构

ABI_V1.json 是逐字段规范。应用 f0 为三对指针/长度，返回 uint32_t，输入恰 832 B，输出容量至少 832 B，只写前 832 B，工作区长度恰零。它与编译器三借用、完整 uint64_t 返回 ABI 不同。

输入为 24 字 header + 8 字 control + 72 字状态；输出为 24 字 header + 72 字下一状态 + 8 个 i64 credit。不能整帧直接反馈：必须取实际输出的 576 B 状态，再构造下一 header/control。header 四个 32 B 标识非零；宿主以域分离 SHA256 重算完整输入与实际前态绑定。Core 只验形状、非零和回显；这些摘要不是 authority、时效或抗重放机制。

空 genesis 除状态 magic/version/profile 外全零。非空 v=retired+1≤8，retained_retired=total_retired=v−1，版本连续，最老版本 birth=0。每个退休版本 retire−birth=injection_count∈[1,16]；相邻较新版本 birth=较旧版本 retire。active 的 tick−birth=count∈[0,16]，count=0 强制 E=0；退休 age=tick−retire。未用槽全部零。全槽 count 和等于 tick，因此 tick≤128；revision=v+tick≤136。active 的 retire 用 UINT64_MAX，age=0。

birth 不推进原 tick，仅 revision+1，保留并搬移所有旧迹；原 active 变 retired，新 active 从零出生。除 genesis 外，原 active 必须至少 advance 一次才允许 birth。v=8 的正确 birth 请求 target=9，通过结构范围后由容量门拒绝；不能先把 target 上限钉成 8。counter 门优先于 full 门，因此最大 tick/revision 下 birth 返回 counter，而较早满槽返回 full。

所有正常拒绝都发生在首个输出 store 前。范围检查、依赖减法和真实分支分阶段执行，不能把 eager and 当短路。signed 中间数有界：|3E+4b|≤4Q+6<2^27，|Eg|≤Q(Q+2)<2^49，均远小于 i64；RNE 的绝对值、倍余数、加一也在界内。输出段只剩固定偏移及 wrapcast/store，不再引入依赖输入的失败算术。

宿主拒绝非空输入/输出重叠、负地址表示和地址端点溢出；这些是六项宿主检查中的一部分，不能记成原生拒绝。裸核前提是有效、不重叠的三缓冲内存，零工作区不访问该指针。正常返回零写合同不涵盖无效地址、进程崩溃、信号或磁盘持久性。范围合法状态不证明其真实出生历史。

## 4. 固定 220 + 6 名册

PROTOCOL.json 逐项固定 220 个原生 case id、顺序、类别与 literal 返回码。cases.py 不读取标签、数据集或事后结果来改名册。

| 组 | 原生调用 | 内容与可声称范围 |
| --- | ---: | --- |
| 真实输出串联历史 | 152 | 八版各 birth、fresh read、16 advance、end read；下一输入仅取上一实际输出状态 |
| 算术端点 read | 8 | 在一个真实一原步状态的数值栏置入 ±(Q+2)、±Q、±2、±1；不声称可达历史 |
| 较长输出 | 4 | 容量 833/840/848/864，核对 832 B 后全部原哨兵 |
| Core 直接拒绝 | 56 | 长度、workspace、header、结构、整数范围、旧 revision、错误 target、满槽、原步/总量上限及拒绝优先级 |
| 宿主拒绝 | 0 | 六项帧绑定/前态绑定/重叠/地址表示，合计六记录，全部在 f0 前 |

成功计划为 164 个原生成功、56 个原生拒绝、6 个宿主拒绝。每项 Core 结构负例在修改后重算宿主输入/前态绑定，确保实际进入 Core，而不是被宿主拦住后冒称 Core 覆盖。slot 未用零值、最老 birth、相邻 retire、active sentinel、age、count、kind 等都有具体负例。用 full_slots_birth 与 counter_before_full 分别检查两条门；满槽拒绝不抹掉实际已有八槽。

reference_integer.py 独立字面实现完整状态、返回优先级及输出帧；reference_fraction.py 独立实现算术 RNE 和条件连续历史，但共享 wire，不能称两个独立完整 ABI validator。所有成功输出完整字节与整数参考相等；成功数值另与 Fraction 算术相等；仅 152 条真实串联链核零出生误差界。check_retained.py 只解析已有原件、查录制一致性，不重跑数值参考或 native，也不产生新的科学通过次数。

## 5. 原件、成本与失败

每次真实调用先 create-only/fsync INTENT 与完整原输入/三缓冲前像，再调用。返回后保存三缓冲完整后像、完整 u32 返回、库身份、顺序号、起止 monotonic 样本、f0 周边进程 CPU/wall 与 CHECK。history 另存逐次 Fraction 误差原记录；它们不代替实际缓冲。

INTENT 存在而合法 RETURN 缺失时，调用数只能报区间 [0,1]。不得因进程退出、未知或超时重发、补造 RETURN 或换成 HOLD。Python 异常留下 FAIL；信号/kill 可没有 RESULT，外层保留日志、INTENT 和未知上界。失败后的原件保存错误也不能被改称没有执行。所有结果以实际为准，220 是成功计划上限，不是失败时自动填入的实际数。

外层一次运行只启动一个资格子过程，120 秒原截止，不重试；子过程内部使用原单调起点并在 RESULT 写出后再给终态门。外层还要求实际 child 已正常终止且总 child wall<120 秒。磁盘 fsync 不是硬实时事务，原记录与终止观察分列。compiler f0 单列；模型、训练、数据、Cargo 计数为零。独立 CPU 峰值/RSS 值分别记录，不能把不同时刻峰值相加冒称精确同时树峰值。16 MiB/4096 文件是本片资格原件 envelope；超过即失败留存，不删除原件以通过。

## 6. 单次 B3 构建与资源合同

render 与 build 是两个分开的授权阶段。render 仅生成一次新 Core、调用固定 ef784 parser 检查，保存原 Core、selfhost 模块名适配字节、program JSON、SSA/指令/块计数。该阶段 compiler/native=0。build 必须绑定实际 render receipt、三份渲染原件及实际 linker SHA；旧 B3/254 源与新科学源均前后核对。

新 b3_transport.py 派生自固定旧 hia_selfhost_child.py；只接受所钉 flat B3、1 MiB output/workspace、零 workspace 初值，不开 trap 观察或其他格式。它不 import compiler authoring/parser。CPU≤10s、AS≤256MiB、STACK≤8MiB、FSIZE≤1MiB、NOFILE≤32、CORE=0，每项新 soft/hard 仅可保持或降低继承值；绝不提高服务 profile。继承 FSIZE 任一有限界<1MiB 时，在读映像/调用前拒绝并留失败。记录实际前后 rlimit。原 B3 调用前单独 fsync marker；没有返回只给 [0,1]。

编译器返回完整 uint64_t，必须同时核 ABI high32=0、low32、输出长度、完整 output hash、input 未变和映像身份，不忽略 ABI status。检查实际 ET_REL x86_64 object，再用钉住的 ld 链为 ELF；唯一 build 计划一 compiler f0、零应用 f0。每条实际命令、stderr、退出与 timeout 独立保存。当前 ET_REL 结构检查不等于实际 frame/最大调用栈检查；build 后须另读新 object 的实际机器布局并记录该门，通过前不得进入应用资格。linker --version、Core 渲染、链接都不是应用资格调用。

优先计划 HeptaRuntime Colab CPU 小 payload。03:38 的 qiqian 已有 runtime 状态与03:44全账户 ready/active0 是不同原时点观察，均保留；它们不是后续分配保证，不复用未知 runtime。已读 private_cpu600 源的保守单文件4MiB/总8MiB、FSIZE4MiB 和 source262144B 约束；通用64MiB额度不能替代该具体执行路径。冻结源码/原 B3 压缩包须实际量字节，新的 cloud wrapper/plan 与子过程真实继承限额还需后续独立审阅。若装不下或限额不兼容，停止在明确环境边界，不能抬 profile 或绕过工具投影。

## 7. 发布与未闭合项

本冻结只到静态 AST/原件 hash；没有原生结果。首次 render、实际 build、数值资格各需 root 明确 GO；允许失败留存后另版窄修，禁止自动重试。Git 发布由 root 完成。按仓库规则，最终格式化保留资格时原字节和差分；格式后不重复科学资格。

后续真实 owner 的版本 authority、完整来源/currentness、合法参数采用、真实梯度 g、独立任务净收益、祖先映射和有误差预算截断，均不因这 220 个有限案例而闭合。不同 K 或版本采用会改变完整训练轨迹，本核和条件误差界不推出最终任务损失差距。

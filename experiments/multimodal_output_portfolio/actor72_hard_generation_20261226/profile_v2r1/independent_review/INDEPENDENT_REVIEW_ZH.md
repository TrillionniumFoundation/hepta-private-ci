# Actor72 G/C v2r1 独立源码审阅

## 结论与确切范围

本审阅针对 `SOURCE_PACKET_FULL_V2R1.json`：644671 字节，SHA256 `62e20f8ef9be98fe248d02aee8994d31a0e49e63968aaaae9e009cd0e7948fc6`。科学源清单 SHA256 为 `3f70d9e082908ad0166e1dbcf7d3eca99f77945b3f8591fe6301348f0033328b`，执行器清单为 `33c041094e064cdf2d3a68f0a3985433e9174ba3b3ae1b4039446a47fe5b3cf0`。包内有 59 个科学成员（含清单）和 5 个执行器成员（含清单）。64 个成员与两份清单、模板及计划的身份检查通过；50 个核心快照成员逐字未变。

在下述完整已读范围内，没有发现确定的源码阻断。本结论不代表 G、C 或新梯度已经执行通过，不替代根的发布、实际授权、正常终态或完整归档验收。没有运行候选模块、NumPy 运算、生成器、银行读取、目标读取、评分、FD、C0、native 或训练；没有修改候选、已发布源或 Git ref。检查脚本只读取源码、JSON 和文件字节，使用标准库核对身份及静态整数计数。

完整审读范围包括九个新核心模块、七个新增执行/准入/读回模块、两份协议说明、两份清单、两角色 normal 请求与实际授权/成功绑定模板。继承模块按下文列出的具体接口审读；其余继承文件只做原字身份核对，不能把这种核对写成重新完整审计 35 个 vendor 的全部算法。每个文件的身份和阅读范围在 `REVIEW.json` 与 `IDENTITY_CHECKS.json` 中独立记录。

旧 full-v2 包 642188 字节、SHA256 `1766db0bd16b13dbc885d8303e20c4704ebe50738208c9963423a659db14b44c` 保留。此次发现并由作者在 r1 明确修正了一项真实记账歧义：原 Bank 的 `target_reads=8` 表示首次释放，postcheck 又完整读取同八份目标源文件。r1 将其分为 8 次首次释放、8 次完整性复读、16 次目标源 payload 文件返回，并增加 reader、success 和 C 准入的相应验证。九个数值核心、全部继承文件、1342 个 G 命名调用、360 个 codec decode、35 个 C 命名调用和所有预算没有改变。

## 一、实际对象与数据来源

G 的数据是原银行已暴露的 train 索引 8、9。它不是 GenV3 新视频 16 行的继续评估，也不是新 IID 留出。原 d891 owner 的 17 块、825327 个参数词、32 个 kernel 词和 N2 embedding/missing/observed Memory 来自固定 compact 原件；Walsh 三块只取已保存的 `fwd_002_input_*`。旧 NPZ 的 42 个 G/M 数组只随全文件作不透明身份读取，不解码，不用作新叶质量。

新 readout 势固定为 `((arange(3136)%9)-4)/8`，mix 为 1/2，actor_mass 的 24 词为零。这些是预先定义的新参数，不是声称从原 owner 恢复出来的词。它们改变 head 输入，因此 G 必须重新生成并硬评分。新 owner 为 23 块、829287 词；本轮 C 可变子类仅 W(15,3)、b(3)、R(8,3)，合计 72 词，固定其余 20 块、829215 词。

`a72g_inputs.load_fixed_input` 的 24 次数组解码为 21 个 compact 成员和 3 个 Walsh 成员。它恢复已保存的 Memory 字段并核 packet seal，不调用 `memory.admit` 或 codec.decode。三个输入文件的 request/return 共 6 个 callback，24 次数组 request/return 共 48 个，最终 provenance 一项，共 55 个。不能把这 24 次 NPY 解码混进后面的 360 次媒体解码。

输入门重新核对银行中的八份 observed payload 和两份原 F32 embedding，再比较原 F64 promotion、missing 和 packet 身份。银行对象、Path 和 gate 状态不传入 generic Meter；完整 fixture、bank_root 字符串、原文件返回和序列化 binding 仍被保留，并没有省略决定模型输入的来源。

## 二、目标前封存与实际读取顺序

G 顺序为：输入准入 → 一棵动态 N2、21 节点树和一棵同 owner 静态 N2 根树 → 两次完整 emit_all → 44 bundles、176 payload 全部返回 → group checkpoint/fsync 与完整 typed 读回 → seal 自身保全并 flush → 首次目标释放 → 原 score_tree → 原 used-file postcheck → 最终 close、读回、归档和正常终态。

`TargetGate.seal_generation` 在检查开始时进入 SEALING；任一错误使它进入 FAILED。它核两树为同一个实际 owner、同 kernel、同输入、同 fee，核动态根与静态根硬 bytes 相同；它对四个完整生成 capture 检查实际返回角色，并比较完整 payload/decoded/visible。`readback_checkpoint()` 与 reader 之间没有插入新 Meter request。seal 返回也必须完整追加和 flush 后才进入 SEALED。

`release_once` 仅接受本实例 seal 的请求及相同生成投影，一经尝试不能重试。第一次目标 `_take` 前，Bank callback 先保存 request，再检查 RELEASING 阶段。目标来源的 bytes/hash、decode 和 corruption_check 都有保存返回。旧 `Bank.reward_targets` 的 exact old Tree/N8 门完全未改、未调用；新受权 profile 使用新的 actor24 Tree，而不是伪造或重封旧 Tree。

成功读回又核查 seal 帧先于所有目标 request/return、目标释放返回晚于这些帧、postcheck 全部在目标释放后。十份 input、八份目标及 manifest 的 descriptor 与完整原字对应。r1 的物理目标源读取数为 16；其他 archive/hash/typed 读取会再次读到保存副本，但不是再次打开银行目标源。C 对完整 G ZIP 的核验也会不透明地读过这些保存副本；“C 无新目标调用”不能解释为它从不读取含目标字节的归档。

这里是受审源码与普通内容身份组成的执行来源合同，不是阻止任意恶意 Python 读取文件的安全沙箱或不可伪造授权能力。

## 三、C 的准入和数据恢复

G 不能在自己尚未正常退出时授予 C 完成资格。C 的独立实际输入绑定必须指向固定 G output/key 和同一发布 commit、科学/执行器 MF。C 先核 request/start/status/logs：job、command、host、cwd、key、资源、成功 exit0、无超时/取消/自动重试、完整持久两流，以及 offset=0、EOF、next_offset、bytes_hex 和 status.log_bytes 完全相符。

随后 C 独立读取 outer 与 science 两个完整 ZIP，核成员集合、全部成员 SHA、EOF/CRC 和展开文件原字，核 G 源、执行器、RESULT、PROCESS、SOURCE_AFTER、完整生成读回和 ACK。所有这些条件通过后，才读取五个明确 capture 并恢复动态 Tree。

`a72g_typed` 默认产生 inert 字段结构；实际 Tree 恢复必须显式选择白名单，并逐个核 dataclass 字段集合及次序。它通过 `object.__new__` 写回原保存字段，保持对象 alias，不调用 initializer、forward 或 reseal；未知类、缺失字段、重复字段、前向引用和 cycle 拒绝，数组用无 pickle 的有界 NPY 读取。树恢复后仍执行原 validate 和保存 hard projection digest 对照。该路径不会调用新模型来“验证”旧模型输出。

完整恢复支持原 owner、input、Walsh tape、learned/legacy readout tape、head tape、kernel/signal、packet/Memory、q.State/Step/Rollout 和 core Node/Tree。原保存的 `SignalStep.owner is tree.kernel` 等 alias 约束由真实对象图恢复保留；不是仅把所有字典重建成互不相同的对象。

## 四、72 个 actor bars 的数学核对

固定 context i、终止历史 h 的条件硬 moment M_ih>0、事件因子 K_ih、额外根费用 c_i 和 context 质量 ν_i。actor 控制达到并终止在 h 的因子 Π_ih(θ)。本轮理想实数目标为

S(θ)=Σ_i ν_i exp(4c_i) Σ_h K_ih Π_ih(θ) M_ih，

J(θ)=−log S(θ)/4。

保存的 M 来自这次 G 的真实硬 singleton 评分。固定一个动作/sign 历史后，物理 state、readout/head 和 event kernel 不消费 actor 的 W/b/R；完整离线树也不随 actor 删分支。因此只改 W/b/R 时，条件 M 和 feature 可缓存。改任何非 actor 参数、initial mode、输入、kernel、费用或目标 law 后，这一缓存论证不再成立，接口必须拒绝或重新生成。

令全局倾斜权重 ω_ih=ν_i exp(4c_i)K_ihΠ_ihM_ih/S。于是任一非终止节点 s 的动作 a 的 log-policy bar 为

β_isa=−(1/4) Σ_{h 经由 (s,a) 终止} ω_ih。

Emit 只对应当前节点终端；Refine A/B 各包含其两个创新 sign 分支和全部后代终端。实现先求每行 path posterior，再乘 context posterior，得到同一个跨两行、21 路径的全局 ω。不能用逐行 CE 的算术平均、递归 NDU 的后验或旧 primal 的信用替代它。

设 s=softmax(l)，π=1/16+(13/16)s。softmax 链式法则给

r_j=(13/16)s_j[β_j/π_j−Σ_k s_kβ_k/π_k]。

因此 barW=Σ fᵀr，barb=Σ_rows r，barR=Σ uᵀr，分别为 45、3、24 个词。depth2 强制 Emit 不消费 logits，bar 为零。R=0 的原字前向分支省略 residual matmul，但实数延拓在此仍有 barR=uᵀr；不能因为零参数分支而把它置零。额外根费的 bar 为负的对应 context posterior。源码的 subtree 聚合、floor pullback 和三个块汇总与这些式子一致。

这一导数不通过 codec，不是完整物理 VJP，也不是 recursive NDU/C0 导数。C 只在原 actor 点实际求一次，没有执行 owner_with_actor 提案、更新、选择或 FD。若另做 NDU 路由优化，新的 child values 会改变 C0 primal，必须重新计算相关 implicit 值与 factor，不能复用本轮或旧轮 handle。

### 浮点范围

上述为固定实数表达式及其链式导数，实际实现使用 F64 actor、exp/log 和 stable logsumexp。存下来的 event log、logπ、np.log(M) 和 context log-prior 自身已经舍入。实现复核原 actor 下 reach words，并检查 path mass 残差不超过原 3e−14，但这不把保存 log 质量变成严格归一化实数概率，也不构成整张 IEEE 函数的导数或向外误差包围。源码明确没有做 FD；后续不能仅凭 C 返回成功宣称 72 梯度已独立数值验证。

对任意固定正有限质量，CE 的单调、平移等变及 sup 范数 1-Lipschitz 仍成立；未归一引入的常数偏移要在不同 law 之间比较时单独处理。这里不得把 N1 CDF 归一化后的运行 law 与 N2 保存 log-law 默认为同一个机器字对象。

## 五、费用与同信息比较

原 terminal 的 exact Fraction 费用为 static15 或 dynamic(16+18d)，每单位 1/2000，加 setup=1/1024 和可见 copy 项。新 profile 另预收 3/2000，得到 static18、dynamic19/37/55；core 的 clock cap52 仍是原可见参考，未变成新的余额变量。

旧整条路径费用已经在 M 中，C 只在每行 path CE 后、context CE 前减一次额外 F64 费用。不能再扣 emit、refine、setup 或 copy。原费函数按同一 packet、同一深度核验；同 owner 静态根已独立真实生成，动态根硬 bytes 必须一致。名义 3/2000 与其 F64 字不是完全同一个精确数，报告必须保留这个区别。

这 3 单位是冻结的规范性研究惩罚，不是 initial/readout/actor 的硬件成本测量。离线 G 全树枚举的真实 320 批 tick、全头与 codec 工作远大于一次部署路径；它们不能按单路径55单位概括。C 所得 routing 梯度也不能证明 16 tick 自身带来正质量价值。

GenV3 的既有负结果保持：原 16 行 r=16 时，router 与 fixed repair 硬 payload 完全相同而每行多付1/2000，因此在同 law 下 real CE 恰低1/2000。新 G 是不同旧 N2 输入和不同 owner/profile，不能覆写这份结果。若新 G 的所有叶质量也不超过同 owner static，则固定表上再调 actor 不会制造有用的 continuation。后续应同时给同 owner static 和同信息 Direct 路线；任何已能由更便宜 Direct 产生同 law、同硬 payload 的 Hepta 路线，都必须保留其被支配的事实。

## 六、计数、失败与资源

| 项目 | G | C |
|---|---:|---:|
| 命名新调用 | 1342 | 35 |
| 完整 capture | 2514 | 72 |
| event / frame | 322 / 2836 | 2 / 74 |
| 实际 hard bundle / payload | 44 / 176 | 0 / 0 |
| q_step 批 / example | 320 / 640 | 0 / 0 |
| 媒体 decode | 360 | 0 |
| 首次目标源返回 / 完整性复读 | 8 / 8 | 0 / 0 |
| work / child wait / normal 秒 | 180 / 188 / 300 | 60 / 68 / 150 |
| raw cap | 768 MiB | 384 MiB |

G 命名 request/return 产生 2×1342−320=2364 captures；320 个 tick request 用 intent event。再加55输入 callbacks、94银行 callbacks和1完成返回，得2514；320 intents加终态两event，得2836frames。C 有35 request/return对，另2总返回，得72captures；终态两event，得74frames。wrapper 计数不等于库内部每个浮点或 I/O primitive 的计数。

两角色固定1CPU、nice15、2GiB地址/normal内存，science ZIP 1536MiB、outer ZIP 2GiB、入口 free3GiB。消费者60秒包括两层旧归档/全部成员和来源准入；G188秒 childwait 也包括前置、finalizer和science归档，不仅180秒工作。当前没有证据保证这些预算足够完成，也不能由原始帧上限推导总磁盘一定够。它们是明确的有限尝试合同，不是完成性证明。本审阅不建议无实测依据地扩大预算；若失败，应保留实际 stage、CPU/wall/I/O 与完整已完成前缀，不能自动重试。

Store capture 仅表示完整追加，group ACK 才表示 durable；所有实际 returned、recorded、durable frontiers 分开。成功 gate 要求最终 close、完整 typed 读回、source/environment 后验、science archive、outer archive和normal终态共同成立。异常保全失败或归档超限不会把 RESULT 中的中间 passed 字段升级为最终成功。完整 G 失败时 C 必须拒绝。

## 七、仍未闭合的实际条件

最终实际发布、source materialization、normal G、真正的44硬 bundles、16次目标源读返回、完整G归档和来源绑定尚不是本审阅事实。C 也尚无实际35调用、72bars、完整归档或FD。selected-prefix 尚需新的同N1参考验收，具体最小接线见独立 `PREFIX_INTEGRATION_MINIMUM_ZH.md`。这些 pending 项不能由静态身份或AST通过替代。

本审阅的唯一源修订建议是已纳入 r1 的目标文件读取口径；没有要求作者另造 producer、扩大矩阵、改费用或重跑已有资格。

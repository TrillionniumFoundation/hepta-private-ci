# J1 共同事件、四模态联合配置：独立源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 对冻结 `af26cc3ef88c7435841120f484868056ae1c7f7add606a7c2d2a0e091da61d34` 的全部 19 个新运行模块、2 个控制入口、协议和下列关键继承接口，未发现要求修改冻结源的确定执行或数学阻断。该结论允许根线程继续实际输入审查与唯一预定执行；不等于 J1 已运行、已改善硬质量，或独立成功结果 reader 已实现。

本片只进行了逐字源码阅读、手工链式核对、标准库文件/归档/JSON 身份检查及 AST/compile。没有导入候选模块，没有执行 QP、verification、C0、codec、模型、native、目标释放、实验或 reader；没有 H 启动或 Git ref 写入。旧源未改。

## 1. 精确身份与实际读取范围

| 项目 | 独立核验结果 |
|---|---|
| 冻结 MF | 136,613 B；`af26cc3ef88c7435841120f484868056ae1c7f7add606a7c2d2a0e091da61d34` |
| 完整源 ZIP | 4,090,245 B；`5a2eb8fdcfd33fa9099396c5a3e5d49abfb45eb4cc4e7fe6f1dc4c5eecc139e0` |
| payload / ZIP | 603 / 604；每个成员原字、长度、SHA256、CRC、EOF、完整 namespace 均核 |
| 原字继承 | 505 个 same-point `58b6b8de…` 文件及 42 个 QP `bb681ca6…` 文件；父 MF 和每个子项 pin 全核 |
| Python | 306 份仅 AST/compile，无 warning；并非执行了 306 份模块 |
| 独立元数据检查 | 3,671 项；完整标签和读取 pin 在 `STATIC_VALIDATION.json` |
| 安装输入 | 547 个原文件复制 + 56 个完整 inline 文件，共 526,196 B inline；886,977 B stdin，小于 1 MiB |
| 正常安装请求 | 897,809 B；`1c3d747565dd608165341f398be408b1ce8ab48e5c90d00d2b4229e255e4da1a`；stdin 和实际脚本文字逐字核同 |

全部 `source/*.py`、`controls/BUILD_METADATA.py`、`controls/INSTALL_SOURCE.py` 均完整语义阅读。README、THEORY、PROTOCOL、RESOURCE_BOUNDS、ROOT_EXECUTION、INDEPENDENT_READBACK_PLAN 及实际模板/合同元数据亦已阅读。

继承部分以接口风险为重点：完整阅读 actual F 准入和 source configure、GC contract/capture/reverse、ActiveStep/contract、gain parent、共同物理执行与状态缓存所需函数、原 NativeClient、actor/kernel、SmoothTerminal、费用与 whole-box 合同。qvi_batch 的 State/Rollout/pullback 和 driver 的 Coefficients/ContinuationBox/cubic 段按实际调用阅读；未把局部阅读写成重新证明全部继承数值内核。`SEMANTIC_READSET.json` 单列完整与限定范围，所有继承文件均另有全字节身份检查。

## 2. 本次问题定义

这是一份新的共同事件配置实验。固定原 row 0，复用两份已准入 F 的输入/共享 W 身份，仅为该 row 生成新共同 parent。它以同一事件 law 枚举两个 sign，每个 child 同时运行四个完整 candidate；不是把四个旧单动作 C0 相加，也没有实现按 r 比例节省 candidate 计算。

固定外生偏好为 rho=1/16、kappa=1/32、A=1/8，实际 linear word 为 17/16，H 的 eta=4。源码明确不用旧 state-dependent psi，不训练这些系数，也不把它们称为已经校准的用户偏好。两端点必须保有同一 parent、law、费用、目标和评价定义。

控制中心为四个 1/4，信赖盒半径 1/64，exact-word 总和不大于 1；mask=15、duration=1。原 owner 的 16,255 个词和共享 W 不更新；本次只提出一份四维 r。`accepted_local` 不是外部模型采纳。

## 3. 真实前向与状态/支持 ABI

`prepare` 调用原 prepare_root/common_static，实际支付四块公共 candidate，再做原 visible critic、actor feature 和一个原 kernel law。critic 输出虽真实计算并计费，但不用于 J1 配置提案，因此反向将其参数 bar 留零；没有把未用输出编造成训练信号。

每个 sign 使用 `encoded + sum_m r_m * OFFSET * tanh(D_m + sign*DELTA)`，encoded 只加一次。child 从共同 parent 的独立 q.State copy 出发，完整运行 16 次 q.step，保存 Rollout、readout 和 head cache；carrier 保留共同 parent 的原 raw/output 对象，physical/cache 则绑定新 child。ActiveStep 随后真实执行 mask15。

接口上区分 q.State 的裸数组与 StateWords 的具名字段：J1 的 identity 通过 `getattr` 读取四个完整 F64 字段，carrier 交给原 gain_parent.validate；没有复用 N1 曾失败的“将 `(name,array)` 送入 seal”路径。

文本 first4 通过原 `selected_positions(packet,m,0)` 校验，numeric 支持沿原 missing 集；未把文本完整 missing 数量硬写成 4。原 ActiveStep 的 indices、raw/output 双 carry、候选身份、fresh context、共享 readout 和一次消费门均保留。

## 4. r 双路径与共同父反向

在固定 active set 下，raw flow 是 `R' = R + (1-exp(-r*t))*(C-R)`。直接 gain bar 是原 flow primitive 的 `t*exp(-r*t)*<raw_bar,C-R>`；numeric output seed 只在原 selected 坐标合入 tanh 链，文本不穿该 tanh。

另一条 r 路径经过实际物理 drive。原 q.pullback 的 16 个输入 bar 先求和为 held-drive bar，再分别形成 `gain_drive_m=<held_bar,offset_m>`、`modal_drive_m=r_m*OFFSET*sech²(raw_m)*held_bar` 和 encoded bar。新模块将 gain_raw 与 gain_drive 相加；没有重复乘事件概率。

两个 child 的 raw/output/physical/feature/encoded bars 先累加，再调用一次原 common-prefix pullback。公共四 candidate、root readout、initial、input 都保持原实际图的所有权。input 和 initial 的 embedding bar 均保留；这仍不是新 foundation encoder 反传。固定 base/body/kernel 的有关输出为诊断，未宣称这些参数已更新。

kernel 接收一个共同 p bar。其 15 维 feature bar 中，前 8 项回 parent readout feature，后 5 项回 encoded，末 2 项为 clock 诊断；actor 的 logits 在本目标中未使用。固定 ν 没有额外 psi 链；固定费用没有额外 r 费用导数。

## 5. C0 与 native 会话

driver 以 `a*y+kappa*y^3 = mean-A*tanh²(z)` 为实数参考，a=17/16。分母 `D=a+3*kappa*y²` 为正。源码的 mean seed、z seed、outside-fee bar 和系数诊断与隐式微分一致。

二原子原 native 保留 raw q/p 的归一化、实际 increments、covariance 和完整 13 字段 primal，不把 covariance 强制写成 1。对于理想 q=1-p 的标准化 increments，源码组合 `pbar=wplus_bar-wminus_bar+xminus_bar*xminus'(p)+xplus_bar*xplus'(p)`；两项 increment 链符号正确。F64 q/x 与理想实数关系的数值误差没有被该链式证明消除。

ContinuationBox 和 exact-Fraction whole-box 正性门均真实调用；child utility 须落在 [-0.35,1]，raw 权重正、increment span 非退化。pullback 还核非有限值、child bar 符号与 duration=0。原 cubic 仅至多 128 次 F64 搜索；residual 门不是严格实数包络，也不使整个求根程序可微。

新 JointC0 的 conditioning 绑定完整 endpoint/parent/packet/owner/control/law/terminal-definition/fee/source/preference，而非伪造单动作索引。三个 LINEARIZE 分别属于 before hard、before smooth、after hard；仅 smooth context 做一次 VJP。issued handle 必须是原对象，且用后永久 consumed。

原 NativeClient 的请求/完整返回/失败/终末流保全和 wire 门保留。成功路径是 HELLO1、LINEARIZE3、VJP1、QUIT1，共 6 命令、3 contexts、23 回调；unused hard contexts 允许在该一次会话 QUIT 时完整关闭。异常路径 abort，本轮拥有的 worker 在绝对 hard deadline 被终止。

## 6. 目标释放、codec 与费用

每个 endpoint 有 Stop、joint-minus、joint-plus 三 bundle，共 12 payload。先全部 compose/serialize/decode/visible，再对完整保存前缀 readback，分页完整报告并取得 root ACK，之后才允许本 endpoint 的 target release。两端点合计 6 bundle、24 payload；不能写成旧 N2 的 72/144 口径。

第一次 release 只读取原三份已曝光 export 的固定字节；第二次复用同一缓存并核相同绑定。旧目标来自两个开发样本，新生成只用 row0。无新 private target、无 holdout、没有把旧成功 seal 冒充这次 12 payload 的 seal。

每份 hard score 均从实际新 bundle 经原 exact_reward 返回四个 Fraction 和 joint 分数，并绑定 node/output/bundle/release ACK。SmoothTerminal 是另一个明确的 SSE/soft-min提案对象，使用 output-only 接口；没有 fake Frame，也没有将其 output bar 称为 hard codec 梯度。

总 codec 计数为 serialize24、decode56、visible48。decode56 包括原 observed 的 8 次和两端点生成/评分各 24 次；score 的额外 decode/visible 计入同一账。固定计数在源码与交付元数据一致。

费用位置正确区分：terminal 为四块 whole-flow 的 4P 加 emit，进入每个 C0 child；common sunk、critic、dynamic entry 和单次 physical refine 在 C0 外。Stop 付 common、critic、emit，不付 dynamic entry/refine。r 不缩减整块价；离线两个 child/两个 endpoint 的实际工作另计，不能把规范一条路径的现金价当硬件总耗时。

## 7. QP 与实际端点接受

四个实际 F64 gain gradient 先精确转 Fraction。非零用 Linf norm 归一，全零才用 1；nearest-even 到 2^-40 的误差逐项核 ≤2^-41。非零向量至少一个归一坐标恰为 ±1，因此不会被量化成全零。原 |g| 上界只是明确输入域，不是从观测估计出来的 Hessian。

固定代理为 `max proxy·delta - 8||delta||²`，使用 16I、原 162 面 exact QP 和独立 KKT verifier。其全局性只属于该严格凹代理。实际正有理解转 F64 后必要时向下一个 adjacent word；再以 exact Fraction 核 box、sum 和原始 g 对实际 word 位移的正点积。不合格仍生成第二个 center endpoint，保留无改进结果，未自动重试/调精度/扩大矩阵。

最终 J 是实际词值的 max(Stop,joint)，tie 选 Stop。只在 eligible 且完整 after J 的 exact word 差严格正时 accepted_local；四 H 完整报告，不设逐项 floor。该分支选择保证完整执行成功时所选已实现 J 词值不降，但不保证真硬梯度、实数严格改善、四 H 同升或全局最优。

当共同 parent/law/ν/费用固定且两 paid child 的实际 utility 词均不变时，确定性 native/driver 接受同数值输入，J 不会因控制标签改变而升高。接受必越过共同 Stop 和 before joint；这个范围与作者另封的逐式补充一致，未将作者补充冒作本独立 peer。

## 8. 保存、资源与失败边界

每个完整 typed return 先保存 CAS/entry、fsync、原字读回和 comparison 才 ACK。stencil 与 dense 表示保留原字；跨 stencil alias、完整节点、pool、entry 和文件上限仍可拒绝。分页把 readback 报告按原 grammar/顺序/node-stream SHA 绑定，实际 global-alias=0 门并未因旧样本而取消；不缩减生成图。

两次 target seal 和最终 close 都完整 readback 至各自前缀。未采用后来 cache 性能结论。self AS3GiB、normal memory4GiB、evidence8GiB、raw7GiB、ZIP9GiB、前置 disk24GiB 是硬门，不是实测峰值或完工承诺。64 q.step、全 typed/ACK/CRC/SHA 与大量 fsync 可能耗尽预算；本片未作任何新性能测试。

work3600、close600、absolute4200、normal4500；work/SIGXCPU 到期先锁定并武装同一绝对 closing deadline，再展开异常。hard handler 直接终止本轮 worker 和进程，timer 保留至 stdout flush 后 `_exit`。普通异常尽力保全 error/INDEX/archive；不可捕获期限、存储错误只保证已有 durable prefix，不虚称完整封档。

成功合取包含 result.passed、无 work expiry/保存错误、完整 retention readback、无 store failure、native 6/3 正常 close，以及完整 archive/report/receipt。SOURCE_BEFORE/AFTER 核 own 完整清单和 actual provider；归档错误会明确撤销成功。

## 9. 安装与真实输入边界

installer 的 delta 分区精确覆盖全部 603 payload，加 MF 为 604。已有两份父源只读，逐项单链接/无 symlink/完整 SHA/stat 核 before/after；仅允许两份已钉住的既有 transport sidecar，未复制或泛化忽略任意文件。目标 create-only，每文件 fsync/完整 readback，有限目录集合闭合后核全 inventory 与 306 AST。300+60/normal420、512MiB AS 不变；本片未执行它。

BUILD_METADATA draft 的七项真实审阅 flags 全 false，输入未具备不造 PASS。finalizer 要求 source、完整输入 identity、七 flags、原证据和同 key reconciliation。实际 binding 仍由根提供；current environment 绑定 Python/NumPy/core 二进制字节，旧 08d F、58b6 checkpoint/原三 export 与新 caller 分列。

source peer 不证明当前磁盘/内存、worker单链接、旧 F normal/全档、当前 environment 或 same-key 历史已经满足。root review 是显式上游信任边界，不是从 metadata 自动推断的全局首次执行证明。模板没有填入新的 actual source、target 或成功结果。

## 10. 尚未完成的交付层

1. J1 实际 normal、两硬端点、资源消耗与接受决定仍是未来实际；本片不预填 PASS。
2. 本包只有独立 saved-reader 的完整计划，没有已实现的新 J1 consumer；旧 N2/三臂 reader 的拓扑、计数和目标不同，不能直接冒用。producer 自读回不等于另一实现的完整语义读回。
3. 同点 smooth VJP 只有条件链式保证；没有新的数值资格、FD、统一 IEEE 误差或 J1 严格实数区间。旧 raw-log N2 区间不能替代此新两原子 max 定义。
4. 单一曝光 row、一次 r 提案、固定 ν 不构成全模型训练、在线采样、用户偏好校准、跨模态无退化保证或 Bellman 全域最优。

上述均与冻结合同已声明的范围一致，未添加会改变科学矩阵或接受条件的新门。结论为所审范围无确定源码阻断，原 `af26…` 保持不变。

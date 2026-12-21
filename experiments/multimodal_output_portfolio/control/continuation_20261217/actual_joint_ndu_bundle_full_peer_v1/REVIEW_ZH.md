# 实际 joint NDU 固定功能包：独立源码与合同审阅

## 结论

对作者 DEL 5eb8340da17d591e1d8a331851134e96e76a0c9d 的最终四份源码、完整 INPUT/PROCESS/MENU/WORK、理论、接收方案和闭包进行了独立静态审阅。四份新源码共 1574 行均已全文读完；17 项 payload 逐字获取并核对 bytes/SHA256/Git。另完成 241 项仅文本、JSON、身份和计数检查。

未发现阻断该固定功能菜单的数学或源码接口问题。此结论不等于运行通过。原 INPUT 明确 execution_binding_complete=false、affinity=[]，不可直接执行。ROOT 已发现原模板 receiver manifest 路径写错；独立补充 158ffabb0438e95a449495d7bb5a0f1da36d65d4 准许只把 ARTIFACT_MANIFEST.json 改为同一原件的 MANIFEST.json。该字节身份与正常旧 ROOT 的 receiver_original_files 一致，不改变数据内容、科学菜单或预算。具体 INPUT 492618… 的三字段绑定已另外完整核对；实际启动仍须在新作业自身真实 cgroup 内观察 memory.swap.max=0 等门通过，见第 7 节。

没有执行任何候选、import/AST/compile、模型/codec/VJP、接收器、H 或 Git ref 操作。本轮不以作者自己的 metadata 280 项或早期 b62 核心审阅替代本次独立检查。

## 1. 最终版本与范围

| 文件 | 完整 Git blob | 字节 / 行 |
|---|---|---:|
| joint_ndu_bundle.py | acf04653bb2187254e145fa7150b0b8b5cd61e22 | 42725 / 775 |
| saved_forward_tangent.py | 7c32a0f42263059c620c2968ff4041101f02e755 | 11851 / 246 |
| verify_joint_functional.py | eb5861fef225ad2efa0c3a2920b2540777e408c3 | 13183 / 199 |
| run_joint_functional.py | b365e2379c08448eb24a26191b905cce37341726 | 17456 / 354 |

INPUT 为 3082355c61c553001c1303b2cafbf92e24098a1b；PROCESS 为 d3285ac4dd98e7c7c170900a3919f23782f72b6e；MENU 为 019423cb70542307ff116d79c928751632dfd605；WORK 为 8ea6b82424ea4ec1cbd3ef7e1cd0ab7441c9cff6。原模型、codec、bridge、core、feedback、worker_helpers 六个来源保持既有完整 blob 身份。本轮核对其引用身份，结合既有已读来源；不冒称又全读六个旧模块全部内容。

固定点为 d0827d711b067bc0cc24d3e9737487fc4688d916a6170c8d2736d92efc43544b，来源正常 ROOT 42e44bf0795ce7676421c8d5e733faa2bffb031a 和 PARAMETERS d1a66f5eaaf2d6b4774db9638099d5e0064dff82 的 endpoints[1]。原半径原点仍是 677d…，四保护块原字节相同；已有 79/96 状态只继承正常原件，当前任务不新评价 κ，也不生成 θF、候选或训练臂。

## 2. 全输出、捕获与公共 alias

archive admission 不运行 model/codec。它绑定 8 个原 ZIP、每树 78 个成员、76 份 payload、9 policy 节点、73 物理叶和完整独立质量记录；实际新的 bank input/target decode 另计 64 次。每叶四个输出均保留，不把单 modality 的局部效用替代联合质量。

每图先 4 初始 head，再 8 首次 refine head，然后后继 head。全部 76 原 head 索引仍各出现一次。原模型是无隐式状态写回的调用；本代码又逐个核 F32 head SHA、初值、9 个 state/policy 原词，确保改变日程不会仅凭假设通过。

质量图一次完成 detach 参考捕获；目标图重用同一个内容 hash 及全部固定 hex 词。没有在目标图重捕获新参考，也没有额外隐藏 forward。参考保存质量、反馈、continuous actor、六个期望、73 个 joint 值及固定 rho。

ROOT 完整 STRUCTURE 被逐项核为 8 个不同 root、56 个 child 成员类、无跨 root alias。当前每 context 的 text 两分支共类，六个非 text 分支各自单类。后继真正复用同一个 canonical state/actor tensor；重复的 advance/policy 仅保留原前向审计，不创建独立可优化决策。当前多成员类只为 text、反馈切向量为零；不能据此宣称任意未来非 text alias 合并已验证。

## 3. 同一 θ 的两通道数学

质量和终值使用固定锚代理：
\[
\tilde q=q_{\rm hard}(\bar\theta)+q_{\rm soft}(\theta)-q_{\rm soft}(\bar\theta),
\quad
\tilde\phi=\phi_{Q32}(\bar\theta)+g(\tilde q)-g(\tilde q(\bar\theta)).
\]
\(\phi_{Q32}\) 已包含一次原 fee，后续不重扣。resource 的常值终端是 19/64−fee。text quality 固定为已实际验证的 1；text feedback 的零导数不意味着 text 动作后的 flow/policy 或非 text head 无梯度。

概率采用实际 F32 softmax 词 p，经 F64 归一得到
\[
q_C=(1+11p/\sum p)/16,\qquad
\tilde q_H=q_H(\bar\theta)+q_C(\theta)-q_C(\bar\theta).
\]
这是 legacy 值锚定的连续代理，不是 Hamilton 或 fine64 的真导数。anchor 的 legacy actor、leaf、raw edge 必须精确等于原有理值，continuous 采用固定 2^-48 点值门。

公共 DAG 有 73 terminal、7 child 内节点和 root；raw edge 次序为 72 个 child 内叶质量、root STOP 和 7 个 group mass，共 80。对非 STOP 物理叶 i 属 G，
\[
{\partial J\over\partial\mu_i}
=c^{inner}_i+c^{root}_G.
\]
两项均已含各自上游伴随。独立 actor_pullback 保留这两条通道，再按 q_root×q_child/2 或 /4 逆推，最后先合并同一 actor 的所有物理使用。令 R=Σp、s 为合并后的 q 灵敏度，
\[
{\partial J\over\partial p_k}
={11\over16R}\left(s_k-\sum_j{p_j\over R}s_j\right).
\]
源码完整保留 1/R，未把 raw p 与 logits 坐标混淆。

共享参数回传为
\[
\nabla_\theta J=J_\phi^\top c_\phi+J_w^\top c_w.
\]
这里两 Jacobian 来自同一 θ、同一目标图；每 context 根不平均，功能菜单也不除 8。未来八 context 聚合只可平均一次，不从本测试外推共享 θ 的最优性。


## 4. 独立性与有限检查的含义

_Minimum 对表示 F64 的并列最小值取均匀超梯度。唯一最小值时等于通常导数；并列时只是一种支撑向量，不是所有方向的真方向导数。独立 tangent 使用同一已声明 tie 规则，检查实现一致性，不把 nonsmooth 情形称为光滑。

F64 tangent 不调用 autograd，不运行额外 head/codec。它从保存值展开三个自由方向：flow1_b 第 0 坐标、policy_b 的 e0−e1、head2_b 全 1。flow/head 用实际保存输入和输出；policy 的中间 tanh 用 math.tanh(F32 preactivation) 重建。固定 2^-32 绝对、2^-10 相对门仅为数值功能比较，不是严格 roundoff 界。

三个方向不是新候选或完整 827123 维 Jacobian 独立穷举。完整 NDU 与两个单通道 VJP 逐词相加是内部一致性检查，不是另一个独立自动微分系统。alias probe 先核同一 tensor，再核全部词数值零；它不单独证明任意公共分区正确。

每 context 每目标另有 8 actor×5=40 raw policy 坐标的独立逆推，不依赖三个参数方向投影，补上两 mass 通道及 alias 累加检查。原 mean/NDU 与正常 half assessment 的 Q80 两端比较，resource 与原有理费用期望比较。24 次输出伴随仍调用原 binary64 core；没有新增 exact Q80 搜索，也不因此形成实际 F32/codec 的严格导数证明。

## 5. 固定计费与保存能力

| 工作 | 数量 |
|---|---:|
| initial / head / advance / policy | 16 / 1216 / 128 / 144 |
| captured model.linear / 初始 adapter TF.linear | 1616 / 64 |
| quality / objective / channel / alias 全参数 VJP | 48 / 24 / 16 / 8 |
| 另列 actor VJP | 24 |
| 独立 JVP / matvec / math.tanh | 48 / 3792 / 640 |
| 方向 / actor 坐标 / 原值比较 | 216 / 960 / 24 |
| 全词 channel / alias 比较 | 各 6616984 |
| actor/leaf/raw-edge 点值比较 | 5056 |

96 个完整 VJP 都核全部16块827123原生F32词，并保存块SHA、未使用零的标记。72个质量/主目标VJP保存三个投影；24个channel/alias用全词比较。没有保存全部96梯度数组，后继不能从hash声称已恢复训练方向库。保护块可以在功能图中收到梯度，不意味着允许更新；checkpoint始终原字节不变。

每图212段、3647856 B，16图58365696 B，完整写FORWARD.bin和索引。接收须核连续offset、dtype/shape/长度与每段SHA，不只核承诺。三个方向和有限actor检查不扩张为任意参数点全部Jacobian证明。


## 6. 输入、预算、失败路径

独立metadata核对102唯一固定路径、19450928 B；10源215706 B、8 ZIP 8829309 B、72 train文件863846 B。INPUT/INVENTORY逐项bytes/SHA一致。两遍固定pin、helper额外读、解释器和模板合计47874632 B，小于64 MiB；具体INPUT增加3 B，不改变此门。动态Python库导入不属于该显式字节账，其CPU/wall/cgroup成本照计。没有把bank全部目录额外文件当消费闭包，不读heldout媒体或重新运行基础encoder。

8 ZIP已超过当前Colab private 8 MiB合同，本包未冒称适配。工作180 CPU/240 wall，总含出版188 CPU/250 wall，RLIMIT_CPU189/190、外层260 wall；真实1GiB/swap0/100%CPU、单CPU、nice15。自身CPU与整个cgroup累计CPU取较大者，不减前缀费用。这些是有限失败边界，不是完成耗时或内存预测。

正常产物37件，单件4 MiB，总72 MiB，留512 KiB失败出版。Writer独占新输出目录，最终按实际已有文件重新封存，包括被异常中断的stream/JSON前缀。硬终止可能阻断publication，只能保留原外层终态和真实文件。完整mismatch仍保留逐项误差、exit1，不能加容差挽救。

资源准入在Torch导入前；Writer目录创建在资源准入前，故准入失败目录不等于模型已调用。成功必须同时有原exit0、完整菜单和数值门、完整manifest/postimages及未改checkpoint。若publication失败使code1，即使已有RESULT.functional_passed=true，也不能称整体正常接受。

## 7. 具体INPUT与ROOT资源bootstrap

原模板误把receiver_manifest写为ARTIFACT_MANIFEST.json。正常旧ROOT42e44… receiver_original_files实际是MANIFEST.json，1160 B，SHA256 d6e9e7b9f5a17ed4c22a0e0b91d066800493c2af87242c239fda30fd9454803c，Git5b6d94e1af62f2a3d7c22cf50b27fc1370640c02。本peer直接核对原字段与补充158ffabb0438e95a449495d7bb5a0f1da36d65d4。ROOT另报告正常file_info，本peer未H复现。

具体INPUT492618bc1c321c6f6c84e6d089da79410daf3e2c，33082 B，SHA256 20be6c4f02194966a7424d4be79e6c38d67220959bc47c9aaa2a5feed77b2114，已完整Git读取并递归比对。仅三项改变：complete=true、affinity=[0]、上述receiver_manifest路径。全部源/数据身份/科学菜单/门/预算原字未变，旧模板和零科学preflight失败保留。

ROOT bootstrap2484f653717a9d96f786b7f93b22d719e061c423，2149 B，SHA256 4b9c112fb3bd4b3a9fea50db496322e9713be80e91f6ff923a0846fdc769ebec，已全文读。它核入口和INPUT SHA、新输出不存在、自身hepta-runtime-job unit身份；正式systemctl只把自身unit的MemorySwapMax收紧为0，随后本PID affinity设0。实际memory.max/swap.max/cpu.max与nice逐项相等后，exec原Torch Python -B、原source、具体INPUT及SHA。

这一个systemctl子进程仅为明列的前置元数据准备，科学源仍零子进程；完整cgroup累计CPU计费。没有重设HOME、改旧namespace、重新发UNKNOWN、修改数学菜单或提高预算。ROOT报告正常自身unit探针已观察1GiB/swap0/CPU100%/affinity0/nice15；本peer只确认静态源码及字节，不把ROOT报告冒作本人实测。每次实际启动仍由源码实际准入决定，不凭旧probe自动通过。

## 8. 最终判定

未发现需先改四份科学源的阻断问题。ROOT可在create-only staging、具体请求和实际资源门正常后按既有授权唯一调度；独立即时结论已冻结为3ed384af455f3c36ade264ffa5c5dad64e3962cf。

即便功能通过，也只关闭固定partial d082点的本接口菜单。17个κ、共同θF、九候选三律验收、强mean家族比较、实际NDU训练提升、任意codec/topology切换及HIA/MP1接入仍各自开放。旧UNKNOWN、失败和正常partial结果不改写。

本轮四科学源作者N、独立审阅T；没有把本人历史phase helper作者身份混成独立peer。READSET明确新四源全文与旧依赖继承范围，METADATA仅是实际241项文本/JSON/hash/计数关系；实际远端运行和结果验收只由ROOT承担。

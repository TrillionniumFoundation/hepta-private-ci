# GC 同图硬终端：独立源码审阅

## 结论与身份

结论为 **ADMIT_SOURCE_ONLY_CONDITIONAL**：在本文列出的有限开发输入、原目标导出、同图反向与完整准入条件内，没有发现需要修改冻结作者源码的确定阻断。此结论不是实际运行通过、真实数值导数证明、严格实数端点接受或新样本泛化结论。

被审目录为 `repo_audit_gc_hard_terminal_v1`。作者 manifest 为 `ac602bdf6a30e6d6dbd903bb1c7da7cec2c581003b57b7638d9cc11cbd619ad7`；完整 1,408,066 字节 source ZIP 为 `74cbeba9bf39dce33ce40727f0d2173061d0915140d902df1a724c0e77c58203`；4,371 字节作者 HANDOFF 为 `a53a536e132b812a61e75ccd4d05051c8d19589cfd441a283dd846dfe8537504`。

本次独立完成 359 个 payload 的 bytes/SHA 核对、360 个 ZIP 成员的完整字节/CRC/EOF 核对、322 个继承成员的原字核对，以及 169 个 Python 文件的 AST/compile-only。没有导入候选模块，没有执行梯度、codec、目标读取、native、区间计算、安装器或 reader。元数据检查数不是独立实验次数。

全文阅读了 18 个新增 Python、5 个说明稿及 8 个请求/准入模板。继承源码的全部身份已核，语义阅读限定于下文列出的接线闭包；不把 322 件身份相同扩写成每件都重新全文语义审阅。

## 1. 真正接通了哪一张图

`gh_experiment.py` 先从固定起点作一次真实 GC N2 forward。每行含 Stop 和四动作的正负两孩子，因此每端点是 18 个实际节点。`gh_codec.py` 对这些节点已有的 `outputs` 调用原 `natural400_media.compose`、序列化、解码及 visible readback，再调用原 `exact_reward`。

这不是把旧 Frame 重新命名为新节点。新包明确采用自己的 18-bundle / 72-payload seal。它没有借用旧 48-bundle / 192-payload 消费门，也没有声称旧数字终点消费者会自动接受这个新 schema。

第一次真实 forward 的节点供三个明确目的使用：实际硬评分、固定监督 SSE proposal、以及这同一生成图的完整反向。之后独立恢复 trial owner，重新 forward 和硬评分。没有把 before 的输出或 after 的诊断标签作为新 forward 的替代。

硬输出的存在不等于硬 codec 可微。实际硬 provider 的梯度为 None；唯一反向来自明确的连续 SSE provider。原有 scalar probe 没有替代这次同图的 SSE 端口。

## 2. 目标释放和原材料范围

`gh_targets.py` 校验 source、run、phase、cohort、packet 身份，并要求新端点的 18 bundles / 72 payload、完整字节及 typed readback 达到 durable seal。随后第一次 release 才读取三份已授权、已曝光的旧 export body，使用原 `direct_target_cache.load_exports`。

第二端点在自己的新 72 门通过后复用已固定的旧 export 内容。它没有调用旧 Direct 128 门并把其 ACK 冒作新图的准入；也没有为新来源补造旧回执。旧 export 的身份和原 admission 仍由冻结依赖及 root 实际 binding 约束。

因此本包需要的是既有两个开发输入及其旧目标导出，不是七个 prospective 目标。代码中“未新读目标”不能被解释为此前没有目标曝光，也不能把这些开发数据称作 holdout。

## 3. SSE proposal 与五列导数

`gh_terminal.py` 调用继承的 `SmoothTerminal.evaluate`。它使用真实节点的连续输出和固定监督目标；原实现将四个单模态 SSE quality 汇成均值与 normalized soft-min 的组合。

若四质量为 q_m，原组合对每个 q_m 的系数是 `1/8 + posterior_m/2`，严格大于零。四个输出块彼此分离，故在该固定 SSE 定义下，将 joint output gradient 除以本模态系数可恢复对应单质量的输出梯度。这一步只是原连续目标的链式规则，不是从硬 joint 分数倒推四个硬分数。

反向消费 surrogate 的真实 C0 tape。before hard 的 native contexts 与 surrogate contexts 分开，只有 surrogate 的八个 context 接 VJP。五列的 shared actor/value、event law、物理状态、raw/output carry 与 common 端口由继承 GC reverse 完成。

同一个参数被多条路径使用时，梯度按原接口累加。原 native state pullback 已含系数 ψ 的状态链，额外 coefficient 诊断不再次加回 state。raw seed 不重复乘候选 tanh；output seed 只在对应输出链转换一次。

本 profile 活动的 16,255 个词是八个 generator block、20 个 drive 参数和 115 个 critic 参数。四个 768 维 embedding cotangent 是出口，不是已经执行的 encoder 训练。固定旧偏好头权重通常不等于固定状态依赖系数；本次 root state 及其偏好计算不随这 11 块更新而重新改成另一初态，但未来若更新 encoder/initial，必须保留该依赖，不能沿用这句局部说明。

## 4. 唯一提案与硬接受

`gh_experiment.py` 取完整 SSE J 列梯度，按所有活动块共同的 `max(1,maxabs(g))` 缩放，再使用原 proposal 接口作一次步长 1/16 更新。drive 使用原 ±16 box，其余新块使用原 ±4 box。原始梯度、方向、投影和实际 trial owner 都保留。

这是共同 max-abs 缩放，不是另一个逐块归一算法。没有 line search，没有按 after 结果重新选步长或换起点。零梯度或 box 截断也不允许略过 trial 实际生成；它们可能导致最终 HOLD。

before 与 trial 的实际硬 J、四个实际硬 H 分别重算。接受条件严格是有限保存字上的 `J_after > J_before`，同时四个 `H_after >= H_before`。如果不满足，则研究运行可以正常完成并返回 HOLD；不把 HOLD 当作需要重试的执行失败，不自动采用新权重。

这不是实数包含证明，不认证 Armijo，不以提案梯度保证硬目标改善。四个 H 是两行聚合量；它不保证每一行或每一次输出均不下降。这个 floor 是本新研究声明的质量约束，不能扩成所有 NDU 目标的普遍必要条件。

## 5. J、四质量和费用位置

J 保留继承 GC 的 raw-log F64 递归目标。terminal/current/dynamic/critic 的位置按原接口执行：孩子侧 terminal 费、节点内 current、节点外 dynamic-root 和行外 critic 不因新 hard provider 重排或重扣。

四个 H 使用同一策略和条件事件路径上的 gross 模态质量，在 event、action、context 层按 `rawCE(logs,values)-rawCE(logs,zeros)` 明确归一；它们不扣现金费。这个 normalized gross 目标与 J 的 raw-log 目标具有不同语义。

行费用虽对这次参数的显式偏导可能为零，仍参与 J 的值和 context posterior。不能在形成 posterior 前丢掉费用，也不能将各分支后置费用无条件搬到根。

新数字终点消费者的 exact-word normalized J、此处 raw-log F64 J，以及原 IEEE 整体执行图，是三个不同对象。此包没有把后两者静默改成前者；后续若要严格实数接受，必须另设具体端点接口和包含证明。

## 6. 固定调用矩阵的源码核对

本包是两次完整 N2 forward、一个 proposal、一次五列 reverse；没有 FD 检查。生成部分是四行、32 个孩子、512 ticks、32 个 active candidate、36 个 readout/head 对以及 16 个 common actuator。

每个端点 18 次真实 compose，内部 72 次 serialize、72 次 decode、72 次 visible；18 次 hard reward 内再有 72 次 decode、72 次 visible。因此两个端点共 36 bundles / 144 payload、144 serialize、288 visible、288 payload decode，另加八次公共输入 decode 得 296。端点 codec/reward Recorder 为两次 396，共 792；输入 65 和 checkpoint 61 使用各自独立 Recorder，不能混入端点计数。

共有 54 个 terminal provider 调用，其中 18 次 SSE；141 个 CE cell 对应 282 次 raw CE；24 个 event log rows。反向为 80 active candidate raw PB、80 active readout PB、40 common candidate PB、80 physical trace PB、10 root readout、10 initial、10 input、10 critic 和 40 event-law PB。

native 成功路径预声明 24 LINEARIZE、8 VJP、HELLO/QUIT 各一，即 34 commands、135 callbacks。序列为 HELLO；before-hard 八 LIN；SSE 八 LIN；针对这 SSE 八 context 的八 VJP；after-hard 八 LIN；QUIT。该计数是静态调用图核对，不是已经观察到这份新包的实际返回。

## 7. typed 原件、endpoint capsule 与保存 reader

`gh_retention.py` 继承完整 typed/alias 表示与边界，不因原件体积删字段。新 phase 为实际 packet 设置身份；GC V1R1 的 reverse phase/packet 修复被原字继承。新 seal 必须先完成字节与 typed readback，才能返回 release 所需 ACK。

`gh_endpoint_capture.py` 每端点保存 18 节点的实际 physical/raw/output/payload：每节点四类各四件，共 288 数据件，再加一个 CAPSULE。两个端点共 578 件。这不是旧 386 件数字 capsule 的自动替代。

capsule 的正文先落盘，再记录包含它的 ACK；CAPSULE 自身不被放入自己的待计算哈希内容，因此没有前瞻 SHA 自引用。JSON 投影中 tuple/list 以既定公共投影比较，完整 typed 层仍另行保留真实类型和别名。

`verify_saved.py` 与 `gh_saved_relations.py` 核完整 archive/source/CAS/typed、端点释放、原 proposal 和实际 owner、原硬返回及选定 before/after 的接受关系。它们不重跑生成、codec、CE 或 VJP。独立关系核对不等于把每个保存算术返回重新计算一遍；不能把此 consumer 的范围扩写成全 IEEE 数值证明。

## 8. 真实准入与执行边界

所有上游 GC producer、独立 typed reader、source install、preflight、root review/publication 和本次 binding 的实际 pins 必须由真实原件填充。模板中的 null/false 不能被别的 profile 的 PASS 或本报告替代。

根后来通知已有 GC fixed5 producer/reader 成功，这是可供根绑定的上游事实；本 peer 没有独立读取那两次完整 normal 与科学原件，故不在此追认其实际准入，更不把它写成本包 hard proposal 的实际通过。

冻结 normal 为 1 CPU、3 GiB、4800 秒；工作/关闭/总期限为 3600/900/4500 秒，CPU 软/硬门 4200/4500。存储合同包括 64 GiB 可用空间、24 GiB evidence、23 GiB raw、25 GiB stored ZIP 等明确门。它们是硬拒绝边界与容量合同，不是已测峰值或必能完成的承诺。

`run_once.py` 工作超时先固定并武装不可延长的关闭期限，再抛出工作异常；关闭截止使用不可捕获退出，避免 ZIP unwind 继续重 I/O。正常关闭也使用同一绝对期限。native 子进程由拥有者清理。CPU、OS OOM、存储失败或绝对截止可能只留下已 durable 的前缀；不能普遍保证失败时仍有完整 ZIP/receipt。

安装器和 preflight 不执行科学，源码/环境/输入身份门未放宽。不能把 source-only 资格当成当前主机资源足够；root 必须执行自己的正常准入。

## 9. 已核源码闭包与未覆盖范围

新增源码为 `gh_contract/codec/targets/terminal/capture/experiment/endpoint_capture/bootstrap/io/retention/load/admission/saved_relations`、`run_once/verify_saved` 及三个 executor 源。完整副本在本 peer 的 `reviewed_new`。

继承全文接线重点为 `gc_objective`、`gc_cells`、`gc_reverse`、`gc_capture`、`gc_terminal`、`supervised_terminal`、`direct_target_cache`；另核 `natural400_media.compose/exact_reward`、`modal_proposals` 的原更新规则、`am_step.release` 及旧 saved-relations 公共投影/引用接口。具体读取粒度见 READ_SCOPE.json。

未执行且不声称覆盖的事项包括：新 hard proposal 真实结果、全生成器实数 Jacobian、硬 argmax/round/codec 导数、encoder/backbone 更新、前瞻数据泛化、统一优化收敛或全局最优。

## 10. 交接条件

本次没有发现要作者另版修正的确定源码或数学阻断，也没有修改作者任何冻结文件。建议根在实际 pins、资源和原 normal 门闭合后，按这一次固定协议执行；完整负结果和失败前缀必须保留。

后续若改变端点数量、normalized/raw 目标、质量约束、候选步长、依赖 ABI、资源或保全方法，须新版本并重新核对；本报告不向未来修改自动延伸。

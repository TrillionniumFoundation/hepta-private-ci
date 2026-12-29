# 主线前移 20 次提交后，哪些 HCSN 结论仍成立

**保留两状态 renewal 主干和局部权重编辑，更新风险判断及接入说明。** 上游增设了可显式调用的 Agentd 联合估值接口。三档编辑及 Rust 分片试验依赖的关键源码未变。新接口尚未把主干接入普通请求。新增的配对风险检验只使用离线模拟，在 156 个旧替换建议上，比双方分开估计最坏情形多保留了部分机会。[具体方法和结果](RISK_ZH.md)列明了错误、放弃与适用条件。

## 核查范围

通过只读 GitHub 接口固定[比较范围](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/6f9c1d5adba582098378573a56cee66a112c15ec...6bb85878eed3cacb0e1f11a18efcae0d610e734e)。共同祖先等于起点，向前 20，向后 0。20 对相邻提交逐一比较均为向前 1、向后 0。按次统计有 134 次文件变化，合并为 127 条不同路径，与端点差异完全相同。新增 115，修改 12，未发现删除或重命名。

- [变更清单](CHANGESET.json)记录提交链、文件序号、全部新文件与 12 个旧版本的 Git blob、SHA-256、字节和行数。共回读新版本 2,537,909 字节。Rust 9 路径、文档 2、实验 54、研究 52、工具 10。全部文件做了字节检查，重点源码和结论另作语义审阅。
- 比较接口把 38 个有实质变化的文本文件记为零行。其传回的总和为增加 18,446 行、删除 63 行。用原始字节和本地 Git Myers 差异重算，124 个文本文件增加 49,335 行、删除 72 行，另有 3 个二进制文件。二者均保留，不能据接口行数为零判断没有变化。
- [旧主线盘点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/research/hcsn_rollover_review_20261228/README.md)覆盖起点 22,563 个跟踪条目。其 13,257 份指定文本中有 2 份本地源与固定 blob 不同。6,065 个分支头的历史压缩清单经解压后摘要相同。按本段增量推算终点条目为 22,678。这个数字来自基线加增量，不能说明所有分支已逐行审完。
- 核对了 rollover 的 58 份交付物、robust_joint 的 24 份主文件、dirichlet_joint 的 18 份主文件，全部与各自清单相符。另有两项跨目录证据断点，已保存在[复核记录](REVISION.json)。[robust_joint 清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/robust_joint_20261228/ARTIFACTS_SHA256.json)所列 METHOD_ZH.md 为 12,670 字节，终点实际文件为 13,047 字节，摘要不同。[Dirichlet 清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/dirichlet_joint_20261228/ARTIFACTS_SHA256.json)所列 C2C_INDEPENDENT_REVIEW_ZH.md 在终点固定路径读取时返回 404，不能把它计作已复核的独立意见。上述两项不影响下面直接重跑的数值测试。

## 依赖和判断

| 既有工作 | 终点复核 | 后续适用范围 |
|---|---|---|
| [Rust 三个 crate](../hcsn_rust_consume_20261228/tree.json) | 165 条固定路径与变更集无交集。另直接回读 8 个相关 blob，与原树身份匹配 | 先前共享编码器和七头读取的结果可以沿用。Agentd 或 NDU 的新控制器不在三 crate 验证范围内 |
| [PFT 分片和局部候选](../hcsn_field_binding_20261228/README.md) | 两个 PFT 模块与 digest、identity、bounded 五份原文件逐字节对应实机 Rust 日志。10 个 Rust 核心文件与前次本地副本一致，两个核对集合有重叠 | 保留已证实的局部 prepare。真实清单上游准入、参与者、租约、登记及发布仍要由宿主验证 |
| HIA 和主干 | 两端直接读取的 Q24 插值、upstream/model.py、config.py 三个 blob 均相同。无主干和 HIA 算术源码变更 | 这次没有重新发现其他仓库的运行时。主线承认研究分支 Q27/Q29 与稠密核的有限域结果，实际服务所列整数和缓冲区能力仍不足以推断原生浮点、全特殊函数及设备性能 |
| HCSN 顺序编辑器 | README、preserved.py、test_preserved.py 已改。候选绑定先前留存的内部快照与原始信赖半径，旧权重和新权重两次评估回调后均重新检查，最后提交实际检查过的权重 | 旧版只校验候选字段的做法已过时。新逻辑属于进程内 MovingImplicit 编辑器，不能当作三档主干已获得跨进程原子提交 |
| NDU 与参数场 | [规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/docs/learning/NDU_FBSDE_SPEC.md)改引 hepta-papers/journal/jmlr 的 da462553，登记 blob 一致。ALGORITHM_SPECS 仍标记不推导实现状态 | 直接赋值必须说明固定先验、可控坐标、观测与终端目标。不能从一对输入输出反推唯一权重。规范记录 R17 构造和原生头通过，但预设的 64 篇留出集平均 NLL 和上四分位 CVaR 均失败。这里核对的是规范陈述，未重新审阅论文仓或运行 R17 |

## 顺序编辑器和两个调用方均已实跑

首次导入缺少 edit.py 和 bounds.py。此后从固定终点补齐两者和全部直接依赖，按三份上游资格文件核实 14 个不同文件的 SHA-256，另逐一比对 GitHub 返回的 Git blob。三组程序分别在隔离的 Python 进程中运行。两次复跑的[本地记录](EDITOR.json)逐字节一致。

| 运行项 | 结果 | 与上游记录比对 |
|---|---|---|
| 顺序编辑器原版 test_preserved.py | 14 项单测全部通过，零跳过 | 测试名、结果与 6 组观测逐项一致。三次顺序写入后的留存动作泄漏和留存回放漂移均为零 |
| 监督目标原版 qualify() | 12 项条件全部满足 | 去掉时间戳和用时后完整结果一致。准入门重放 28 步 |
| 时序目标原版 qualify() | 30 项条件全部满足 | 同样逐项一致。共执行 272 次 Cell 步进，3,211 次隐式根方程求值 |

调用方条件与单测分开计数。顺序编辑器沿用原版 unittest 套件，未重建读取本地 Git HEAD 的旧资格收据。该收据的历史基线为 6f9c1d5，复跑源码逐份固定在 6bb8587。单独改变 edit.py、bounds.py 或时序资格文件任一副本的一个换行，均在执行前被拒绝。三组都只覆盖 MovingImplicit 的合成输入，真实数据样本为零。求逆、奇异值分解、失败试探等开销没有完全计入，上述数字不能外推到三档基座。

## 有无后续提交补足独立报告

[追查记录](FOLLOWUP.json)保留固定路径、另外四个 NDU 分支的提交号和查询结果。三次比较中 main 均与 6bb8587 相同，最后一次反向比较也得到相同的完整提交号。因此查到的主线上没有更晚的提交可补交。固定终点及其直接父提交、main 和四个分支样本读取原路径均返回 404。

在本段 127 个变更文件的终点原始字节中，没有同名、同为 5,636 字节或符合清单 SHA-256 的文件。仅清单与 README 引用了该文件名。GitHub 代码搜索甚至漏掉这两处已知引用，且四个分支中有一个差异列表返回 300 条，可能截断。没有核实到其他路径的等价文件，也不能排除其他分支或更早未变路径存在副本。独立审阅仍不计入证据。下列离线命令能重验固定版本字节及记录的内部一致性，无法重建远端查询当时的状态。

## Agentd 到 HCSN 还缺哪一步

[研究控制器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/codex-rs/hepta-agentd/src/research_joint_portfolio.rs)现在可以显式构造。旧描述中“尚无适配器”的结论需要更新。它固定目标、生成器、单位、状态编码、奖励、模型、延续目标与四个按名称映射的动作。每次决策先核对完整快照，索取 MP1 所有者允许的动作，估值所有可用的 Refine 候选，再将外部提供的 Emit 终值一起交给所有者。缺少可用候选的联合结果、缺少后续估值、工作量超限或取消时，不能以零分填补。净效用已含节点成本，避免再减一次。

[MP1 所有者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/codex-rs/hepta-ndu/src/modality_portfolio.rs)固定文字、音频、图像、视频顺序。351,232 MAC 总额里，初始计算占 3,584，四路解码预留 330,240，每次改进计 8,704，恰能改进两次。估值耗时、结构工作量和这个 MAC 额度是三个不同的量。不能用该固定费率代替三档主干每次实际推理成本。只有确认执行后才能推进，非选中模态的摘要必须保持，最终需四个输出。决策的 AuthorityPosture 为 DENY_ALL。

[新增测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/codex-rs/hepta-agentd/src/research_joint_portfolio_tests.rs)用数值夹具演示了两次改进图像坐标后交付四个输出。此处核读源码，未重新编译该 Rust 控制器。调用方仍要从真实请求提供可复用状态、完整费用、可信执行观察和独立结果。三档七头的四个事件通道也没有天然的四种媒体含义。适配时先把边界、ready、预算、许可和实际模型代次绑定到可重放的决策状态，另收集按动作配对的奖励和后继状态。状态语义或生成器改变时，应重新核准统计依据。

[初态实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/README_ZH.md)给出了保留输入上下文、联合状态读入、单模态更新、最多两次改进的 21 条停止路径。隐藏目标不影响前向是有价值的隔离要求。它用小模型、可训练初态和合成特征进行功能资格，原自然特征库尚缺。不能据此认定三档已获得自然生成能力，也不能把其中 Adam 拟合算入直接赋权。

## 对 RSI 的影响

[上游六项待解决问题](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6bb85878eed3cacb0e1f11a18efcae0d610e734e/research/hcsn_rollover_review_20261228/BLOCKERS.json)中，本次缩小了固定目标下分布不确定性的判断缺口。仍需区分所选 renewal 动力学的适用域、七类 Cell 的真实任务、同质量完整成本、深层编辑和表示漂移、Agentd 日常跨请求消费、完整 HIA 与设备资格。新发布的历史 HAR 回收中，HCSN 的 87.6485% 接近 GRU 的 87.7616%，且完整拟合更慢。这个九通道分类实验无法决定大基座的优劣。连通条件接口和局部数值通过均不能替代独立留出结果、旧能力保护和含失败成本的净收益。

## 离线核验

使用[核对代码](../../tools/hcsn/main_delta_20261228/inventory.py)和本分支已有研究记录即可验证提交链、文件集合及依赖计数。若有两个固定版本的干净完整检出和[风险复算](RISK_ZH.md)生成的新 results.json，可逐文件复验并重算 [REVISION.json](REVISION.json)。Git 的行数按 LF 原始字节计算，避免对已绑定的 CSV 自动变换行尾。此流程无远端读写。

令 BASE、HEAD 分别为起点、终点的完整检出目录，RESULT 为重放生成的 results.json 路径。[追查程序](../../tools/hcsn/main_delta_20261228/followup.py)只读新版本的变更文件。[编辑器复核程序](../../tools/hcsn/main_delta_20261228/editor.py)使用 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0 和 mpmath 1.3.0。

~~~sh
set -eu
D=$(mktemp -d)
T=tools/hcsn/main_delta_20261228
R=research/hcsn_main_delta_20261228
python -B "$T/inventory.py" "$R/CHANGESET.json" research
python -B "$T/followup.py" "$R" "$HEAD"
python -B "$T/editor.py" "$HEAD" > "$D/editor-replay.json"
cmp "$D/editor-replay.json" "$R/EDITOR.json"
python -B "$T/inventory.py" "$R/CHANGESET.json" research \
  --old-tree "$BASE" --new-tree "$HEAD" --replay "$RESULT" | cmp - "$R/REVISION.json"
~~~

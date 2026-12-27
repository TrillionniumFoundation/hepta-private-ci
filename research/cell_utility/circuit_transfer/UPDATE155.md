# 02:32 UTC 两仓更新与直接编辑复算

2026 年 12 月 27 日 02:32:09 至 02:32:19 UTC，较[前次记录](UPDATE145.md)有如下变动。本页的复算对象是公开记录。没有重新运行别人的私有权重、真实用户工具或共识网络。

| 仓库 | 可见分支 | 移动 | 新增 | 主干 | 比较路径 |
|---|---:|---:|---:|---|---:|
| Hepta | 5,913 | 10 | 3 | [8308c431](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8308c4311be34fd59997d52ecc6ed3e7db662fb5)，比上次多 2 个提交、40 条路径 | 47,187 |
| Chain | 434 | 4 | 0 | [660e56dd](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/660e56ddb933c9a30740599d86ea932d07dc6f5e)，未动 | 142 |

[快照](snap155.json)按上次分支名与提交逐项更新后与当次分页清单一致。两个仓库的读取相差十秒。移动包含本研究分支，路径按分支相加。新增分支都从前一次 Hepta 主干比较，不能把全部差异都记作这半小时的新工作。

[大型 Rust 整合](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/daa2c6ab73f9d89bf11d73fccb08154979c9ac23)在 GitHub 比较中返回 10,000 个提交和前 300 条路径。对同一对 Git 树以不折叠改名方式重新清点，新增 43,861、删除 9、修改 2,260。对变动后保留的 3,150 个 Markdown 路径逐个核对内容对象，共 2,989 个不同对象，按路径为 21,859,001 字节。[清单摘要](inventory155.json)可用[捕获器](scan_integration.py)从对象库重建。其余分支共计 245 个比较提交、1,199 条路径、155 个变动后保留的 Markdown。另取大型整合前页两份文档进入[常规逐文件验证](scan155.json)，合计 157 份。文件校验不代表通读每行或重跑所有实验。下文选取[15 份数表](source155.json)进一步核对。

## 直接编辑能否省下训练

[主干 E6 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/comparison/E6_Direct_Adam_Comparison_20261226_ZH.md)使用相同的 1,386 个训练支持状态和共同仿射头的 49 维方向。两边都在六个菜单中选 tick 4，均改变两个训练决策，训练 J 同增 0.000966875。复算 6 次线性求解和 6,144 次 Adam 更新的计数。内部 CPU 为 2.347、23.115 秒，内部墙钟为 2.359、23.185 秒。直接法缺少整进程 CPU。Adam 含 6,709 次约束投影 QP 求解。这是特定受限读出的对照，无法从中推出全模型反向传播的替代加速比。

从 18 行有理数上下界复核 J = mean − risk/4 − calls/100，配对差将候选下界与对照上界相减。下表风险和调用均写成节省量。每种合并面板有 128 个独立配对单元，共 256 个模拟世界。两种概率律复用这些世界。

| 概率律与对照 | Δmean | 降低的风险 | 节省的调用 | ΔJ |
|---|---:|---:|---:|---:|
| learned 直接比原版 | −0.002623 | 0.015687 | 0.205574 | +0.003354 |
| learned Adam 比原版 | −0.002513 | 0.006135 | 0.097172 | −0.000008 |
| independent 直接比原版 | −0.002793 | 0.015637 | 0.205544 | +0.003172 |
| independent Adam 比原版 | −0.002510 | 0.006431 | 0.097187 | +0.000070 |

直接编辑改善了合并效用，降低了平均回报。18 个比较中只有分布外两种概率律的直接法对 Adam 同时得到四项样本改善。18 个有限样本 J 下界都小于零。两项研究的误差分配各 1/40，用指数级数的前 25 项逐项验证对应阈值。这不验证抽样独立性。[E6 的 147 维目标不可行](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/math/E6_Weight_Editing_Findings_20261226_ZH.md)限于该线性表示。它不能排除其他编辑，也不能授权采用这两个候选。E6 与 Laya 是不同模型。

[Qwen3.5-0.8B](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0511816887e61191e043fb14a6ba1d2d79ac341e/research/wsp-3331bda-20261226/qwen_full/README.zh.md)的两次报告合并后共 320 条生成记录，来自同一批 40 题。关闭思考时原版 22，两个单层和双层改动各 21，每种改动只多错一题。打开思考时每组 5,120 个词元，均未在每题 128 词元内交卷。没有把超时解释成能力上界。[WSP4VLA](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8308c4311be34fd59997d52ecc6ed3e7db662fb5/research/wsp_continuation_20261226_29b5/official_solver/NEW_MECHANISM_AUDIT.zh.md)机制对照里，相同表示需要相反决策时改对四个、损失四个。共享 Cell 需先检查表示是否足以区分新旧任务。

[统一输入对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e74120e13c5297d780babacc961265f9f02f4386/research/cell_utility/action_transfer/MATCHED.md)在 53,093×769 训练矩阵上剔除一次预热，取随后三次拟合中位数。测试分母 1,004 段，校准门槛为整段至少 200、真调用至少 1,389、误发至多 426。

| 方案 | 拟合秒 | 整段 | 真调用 | 误发 | 过门 |
|---|---:|---:|---:|---:|---|
| 直接岭 | 1.193 | 193 | 1,372 | 422 | 否 |
| 普通 BP，41 / 83 / 127 | 2.214 / 3.141 / 2.277 | 207 / 213 / 193 | 1333 / 1412 / 1357 | 382 / 397 / 409 | 仅 83 |
| 旁路 BP，41 / 83 / 127 | 4.237 / 3.486 / 4.046 | 195 / 209 / 200 | 1295 / 1390 / 1393 | 348 / 400 / 436 | 仅 83 |

相同输入未固定网络结构、损失与精度。拟合不包括全流程。两种 83 的优势来自已见数据，不得按结果挑种子作为盲测证明。

## 从多端一致到接收端有用

[四端独立求解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/44071c23e5a0eb2f5e32b98c078529eed0bda068/research/cell_routing_20261226/COLLECTIVE.md)的 512 题中，完整输入下词项表示单端到全体为 26→60，Q 表示 27→61。检查每次汇总等于四份小计，八帧共 126,528 字节。按完整正确每份 100、调用每次扣 1 的目标等权分数，分别增加 16,008 与 43,516。早期 Q 表示有一端损失 28 个正确权重，撤回 Q 示范后词项表示有一端损失 12。材料是同一操作者的四台设备与公开合成任务，预处理和中继仍有中心协调。不能按总和自动奖励每位贡献者。

[Chain 扩容](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/93dfd76032a2d55de03f2e416cbf80b6c565d42a/tests/experiments/v10b_route_capacity/README.md)的五折校准均改善，但 150 个留出文件逐一重算，7 胜、15 负、128 平，净少 11 个正确行，按文件等权少 0.591 个百分点。[历史路由](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/93dfd76032a2d55de03f2e416cbf80b6c565d42a/tests/experiments/v10b_causal_file_routing/README.md)在相同 1,005 行上改动 137 次，净少 11，文件等权少 0.386 个百分点。教师历史对照改 210 次，净多 47。两种净少 11 的分布不同，不能互相替代。二者均是公开开发材料。

[聚合发布历史](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a57eb72b9c811b165c6eff633b5d5830f9f564fe/qualification/trajectory-useful-learning/cohort_release.md)中，八位参与者分别看到单次大组和时仍有歧义。多次按成员排除后，七个其他分量可能被单独确定。复核 13 种拟议公布安排、每种八位接收者，均未给出发布授权。跨端方案必须按累计信息与撤回后的新发布重新审查。

[新 Cell 系统复盘](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f0db8d4aae3054d9ef42e793309b292dbbcc2ddc/research/cell_system_audit_20261226/RETROSPECTIVE_AND_NEXT_TRIAL.zh-CN.md)区分七个入口完成任务与七种学习模块共同改善任务。[Q32 原生对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f0db8d4aae3054d9ef42e793309b292dbbcc2ddc/tools/cells/hia_plasticity_q32_20261226/RUN.md)报告 10,337 个返回值一致，126 个预期中止。现有独立原生检查尚不覆盖这个双函数带符号程序。[候选选择约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f0db8d4aae3054d9ef42e793309b292dbbcc2ddc/research/cell_system_audit_20261226/SELECTION_VALIDITY.md)及[冻结目标下的停止](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cf7efd356b86616120e10448419fe30d7a419bcb/research/ndu_portfolio_20261226/ANYTIME_ENTROPIC_ZH.md)给出的共同限制是以已见结果调整过候选时，需单独的后续确认，不能给同一批样本重设检验预算。

## 复核

[算术程序](review155.py) · [结果](review155.json) · [拒绝异常记录测试](test_scan155.py)。使用逐次保存的原始对象目录可执行下列命令。常规快照复核验证大分支收据的绑定，重抓大分支需另提供含两棵树及对应 Markdown 的 Git 对象库。

```sh
python3 -B scan_steps.py "$AUDIT_STEPS" 88 94 99 105 110 115 124 130 133 139 145 155 | cmp - scan155.json
python3 -B review155.py "$AUDIT_STEPS" | cmp - review155.json
export SCAN82="$AUDIT_STEPS/recheck82" BRANCH82="$AUDIT_STEPS/recheck82" SCAN88="$AUDIT_STEPS/recheck88"
python3 -B -m unittest discover -p 'test_scan*.py'
python3 -B scan_integration.py "$HEPTA_GIT" 26eb2d635916be55600fdd1c47cc4d07d24e2805 daa2c6ab73f9d89bf11d73fccb08154979c9ac23 | cmp - inventory155.json
```

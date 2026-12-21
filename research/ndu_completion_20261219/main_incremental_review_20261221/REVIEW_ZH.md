# main 新增研究的固定版本审阅

## 结论与范围

实际 GitHub 观测时刻为 2026-12-21 19:28:34 UTC。main 固定在 `f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95`；本次比较的旧基线为真实 40 位 SHA `6007681c4e37a4d99ea03890a670628737e0cb5f`。

此区间新增 27 个提交、240 个文件，全部是 `research/` 新文件。两个未截断的顶层 tree 各有 56 项，除 research 外其余 55 项的类型、mode、SHA 全相同。这同时说明本区间没有修改生产 Rust、七 owner 接线、HIA 编译器或资源执行合同。不能把本次增量统计当成重新完成当前全树 census；旧全仓数量仍只属于当时固定版本。

本审阅读取并校验 21 份固定文件的 Git blob 与 UTF-8 字节，覆盖数学契约、现有原生仿射编辑器、公开状态/预测 bank 源码、三个保存结果和风险案例核验摘要。没有重跑 Actor、DP、训练、原生资格或保存数据科学复算。下述其他作者运行结果均来自其已发布原件，不归为本审阅执行。

## 真实可用的接口

`codex-rs/hepta-neuron/src/weight_edit.rs` 的 blob 仍为 `3deb8df3bb722d27858d9dd0929b35af0ba8ed06`，与旧 main 审计相同。它是冻结特征上的仿射读出编辑器：最多 256 个特征、16 个输出、512 个约束，采用两次重正交的行 QR，返回候选参数而不改变运行时状态。EndpointSign、FirstHitWithSurvival、EverHit、ContinuationQ、NduValue 有显式类型组合；checkpoint、encoder、state schema、decoder、objective 身份由调用方提供并仍须消费 owner 验证。其最小范数含义限于实数线性问题，浮点残差通过不等于输出质量或全局 NDU 改进。[源代码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/codex-rs/hepta-neuron/src/weight_edit.rs)

新增研究中的 E6 是 43 维 public、33 维条件质量、9 维预测 bank，经 85→48→4 的网络读出。NumPy 部署源只将已经完成的 observation_tick 纳入过滤，再沿已知公开日程预测至 deadline6；bank[7] 是该终点正号概率，不是已经达到边界的概率，也不是当前时刻正号概率。它提供可迁移的“公开历史→充分性须另证的内部表示→动作”结构；它本身不是四种自然模态 encoder 或联合生成器。参考 law 是有限空间 CTMC 的 SciPy expm，源码明确没有声称精确连续 Brownian 模拟。[部署源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_allowed_information_robust_endpoint_20261221_0b80/source/joint_deploy.py)

与本任务的实质连接是把“内部信念估计误差、动作选择、真实轨迹分布、完整费用”分开核对。已有 Hepta 状态模型可成为受控生成状态的一部分；不能把隐藏 evaluator、完整 future observation 或 teacher posterior 填进 encoder 后称为可实施推理。

## 已保存结果必须保留的方向

| 他方保存实验 | 正结果 | 同时存在的失败或限制 |
|---|---|---|
| 冻结 87-word WAIT 门，开发 177 世界 | LP 相对 E6 两 law 均值约 +0.00599/+0.00621；两 BP 约 +0.00262/+0.00267 | 同容量并不等于同目标/同优化预算；不是直接编辑优于训练的因果证明 |
| 首次 64 世界，32 IID+32 OOD | BP 动作与 E6 相同 | LP 两 law 均值 −0.013586737930/−0.013523387433，各 2 个负根、51 个负状态；两 BP 无正根；三个推广门均 false |
| 固定 241 世界同环境重放 | 210,800 Actor、316,200 gate、2,410 DP；可比历史字与动作/值相同 | 只排除此组的数值 producer 混杂，保留泛化失败；原 177 的历史 R3 全 forward 缺项未被补造；不增加新 holdout |
| A：父策略已经提交时只改终点标签 | 两 law 根均值 +0.018862457697/+0.014905561175 | independent 有 4 个负根、660 个负状态；两 law 合并的开发门 false |
| B：替换两个 terminal Q 后重选动作 | 两 law 根均值 +0.021233472100/+0.015938859818 | 18/15 个负根、3716/3073 个负状态；开发门 false，continuation 与新终止值可能不一致 |

保存 RESULT 中均显式拒绝 production NDU 资格。旧 fresh64 README 尚保留 producer 混杂说明；同一区间较后的 241 重放具体消除了这批数据的该项混杂，不能继续把旧说明当成尚未解决的唯一解释。它没有消除负收益。

本审阅核读的机器来源是 [fresh64 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_root_aware_fresh64_20261221_0b80/root_aware_fresh64/RESULT.json)、[同环境 RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/hepta-wsp-fixed241-same-epoch-replay-20261221-0b80-r1/RESULT.json)、[A/B RESULT](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_semantic_endpoint_rewire_20261221_0b80/RESULT.json)。未取回对应全套大工件，不能把这次静态阅读称作再次独立验证其全部轨迹或运行终态。

## 可以并入 NDU 方法的数学内容

1. **同占用的终点改标有清晰适用条件。** A 只在原策略本来已经终止时改变二元标签，才保留到达分布、停止时间与任务费用。若公开可得终点 posterior 区间在 1/2 的一侧，可给同支付结构下的毛收益下界。额外检查费仍发生于所有检查，包括没有改标签的调用；增加费用后原二点支付的随机占优不自动保留。B 会改变继续/终止，必须重新计算候选占用与 continuation。[数学契约](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_semantic_endpoint_rewire_20261221_0b80/MATHEMATICAL_CONTRACT.zh.md)

2. **恢复校准记录优于从小数形状猜测样本量。** 研究报告恢复 64 个 TRAIN decoder 包、每类 32 次零错误。固定 fit 的两类同时上界约 0.108881；覆盖五 fit×两类选择时用约 0.152592。覆盖条件仍是固定 decoder、独立同分布的相同包族与相同处理链；它不界定未知转移 law，也不覆盖自然模态新分布。elementwise 非负区间过滤能保留覆盖，但区间宽至 [0,1] 时必须拒绝改标。[允许信息与校准](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_allowed_information_robust_endpoint_20261221_0b80/README.zh.md)

3. **均值提升与尾部改善是不同目标。** 保存二元支付案例中，joint-C 失败概率降低而任务费从 0.05 增至 0.17，均值提高，CVaR95 损失却从 1.05 增至 1.17。一次全回合随机选策略形成分布混合；损失 CVaR 对这种混合为凹，不能借“混一点较差策略”自动恢复风险约束。这不同于 Merton 的同一情景下财富暴露线性组合，也不同于逐状态受控生成策略。[案例](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_risk_control_planning_20261221_0b80/Case_Report_ZH.md)

4. **风险递推必须先选清楚。** 文稿的 root CVaR 可在有限模型增加累计费用状态，对固定阈值做 DP，或在固定阈值下做占用 LP；这不等于一般递归 NDU。原仿射折扣 NDU、root CVaR 与递归风险 driver 不能互换。终点支付 PMF 的 CVaR 也不能由 posterior 条件均值的 CVaR 代替。[风险目标推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/wsp_risk_control_planning_20261221_0b80/CVaR_Mixture_and_Direct_Planning_ZH.md)

5. **固定特征可达秩是局部编辑能力的判据。** 对严格保护 Φ_C B=0，目标有效秩是 rank([Φ_C;Φ_T])−rank(Φ_C)。它可以解释一个冻结响应列为何无法同时严格保护与写入目标，却不能推出动作保护不可能，更不能替代真实策略价值和费用验收。本审阅仅核对该线性代数与项目映射，没有复核其引用的新外部论文全部实验。[固定响应研究](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f53bcaba29b65087c9fcf2f8fc4faba33a0ffd95/research/hepta-wsp-aspire-finite-rank-20261221-0b80-r1/ASPIRE_Hepta_Finite_Protection_and_Reachable_Rank_ZH.md)

## 仍未因本区间闭合的 blocker

| 项目目标 | 本增量实际帮助 | 尚需实物接口或证据 |
|---|---|---|
| encoder→受控生成初态 | 完成观测过滤、显式 bank 语义 | 真实文本/图像/声音/视频编码与多输出核；压缩状态充分性 |
| 联合 θ/φ 训练 | 固定状态模型与策略读出的区分 | 本任务真实生成器的完整梯度/优化、冻结外部评估；局部编辑不替代它 |
| 全局 NDU | 占用差异、校准边界、完整费用与风险反例 | 可用转移/Q误差集合、真实费用登记、一般递归误差/改进门 |
| HIA | 其他作者报告功能一致性与 ABI 研究 | 本增量没有生产 HIA 改动；对应其他仓资格需按实际固定原件接入，不能移植为质量提升 |
| 七 owner 生产闭环 | 既有 typed binding 可消费 | 生产 owner 的版本、权限、队列/资源、发布/回退仍需真实接线与 main gates |
| 多模态加载资源 | 没有相关生产变更 | 当前 Omni 零权重资格仍失败；metadata provider 状态仍 unknown，不能由新研究文档推断恢复 |

下一步可复用纯 allowed-input 的预测/规划定义做明示模型内的 continuation 对照；报告已指出旧 planning.load_context 间接读 truth NPZ，不能直接作为部署入口。完整模型、神经生成、外部样本和费用路径应延续各自固定协议。本增量的价值是更准确的语义接口、反例与可检验前提，尚无四模态训练/推理或生产全局最优的闭合结论。

## 交付身份

`AUDIT.json` 记录实际 Git 比较、顶层对象恒等、21 个已读文件身份和范围；`CHANGED_FILES.tsv` 完整列出 240 个新增路径；`READ_FILES.tsv` 给出已读文件 SHA256/Git blob/固定 URL。私有原件保留 Git 工具回包与逐字快照。原子级、状态级和独立样本数始终分开；本审阅没有运行科学程序或修改其他作者源。

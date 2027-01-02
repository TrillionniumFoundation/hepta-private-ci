# NDU 输出组合：实际方向、目录归约与接续（2027-01-02）

本次把已保存的生成输出接到原共同 NDU 的精确方向分析，并把已有四进程 Copy5 执行接到进一步的严格目录归约。结论依赖各自固定的数据、输出族、费用和信息合同。当前全模态模型的端到端训练、独立内容收益和生产采用仍在推进。

## 1. 当前已经取得的结果

| 子问题 | 实际结果 | 对下一步的影响 |
| --- | --- | --- |
| 原 rank8 全训练拟合方向 | 精确整数点积任务完成；主 image 支持 [-4,0] 上方向严格正；独立 45 项复核通过 | α=1 是原来已经验证拒绝的同一 fullfit 头；训练上升不能替代泛化验收 |
| 四个 speaker-OOF 保存输出 | 256 行、四方向，所有主支持方向严格负；独立 81 项聚合复核通过 | 在原非负 simplex 内，零输出是唯一全局最优；继续调该域的非负比例不能产生改善 |
| 原 Copy5 执行复用 | 独立 243 项原件审计确认已完成四进程、五路 native 求值、owner、正常前缀恢复和计费失败 | 停止另造增加一个 process 的重叠草稿；增量接在原实现上 |
| Copy5 可选前缀门 | 冻结 fba0ce7f 的 22 例通过；原经验 law 的四条严格 margin 成立 | 同一任务可由五条待求值前缀缩至 copy_video4；实际 native 工作量另测 |
| 原视频 V2 | 两颗 HCSN 种子均优于 copy；MLP 平均误差更低、训练更快 | 保留已有正结果与基线差距，不能将项目描述成只有执行框架或全部模型失败 |

[原 rank8 结果](speech_speakerfold_rank8_20270101/actual/ACTUAL_READOUT_ZH.md)、[新全训练方向实际包](content_conditional_control_20270101/frozen_head_direction_stdlib_20270102/actual_local_v2/)、[OOF 原结果](content_conditional_control_20270101/oof_output_portfolio_20270102/actual_v1/RESULT.json)、[Copy5 原执行复用审计](content_conditional_control_20270101/copy_catalog_20270101/existing_copy5_audit/REUSE_AND_DELTA_AUDIT_ZH.md)和[原视频 V2](natural_inputs/video_prediction_v2/README_ZH.md)分别保留来源。

## 2. 原 NDU 与输出族的精确关系

固定 64 个 speech atoms、64 个 image atoms，各质量 1/128；β、a_H、λ取原实际 binary64 字。共同目标为 F=μ−β(√(1+v)−1)，U由 H(U)=F 给出。a_H 是原 F64(1.02)，不能替换成精确实数 1+F64(.02)。原冻结 OOF 协议漏写常数 +β，已另附[勘误](content_conditional_control_20270101/oof_output_portfolio_20270102/actual_v1/OBJECTIVE_CONSTANT_ERRATUM_ZH.md)；固定 β 下的方向和曲率不变，绝对 F/U 及 β 的导数须使用正确原式。

对保存的 post-tanh 输出 r_k，令输出为 Σw_k r_k，w_k≥0、Σw_k≤1。每个 speech 得分是该输出的凹二次函数。原支持盒上的 F 对各得分坐标单调且凹，因此组合目标也是凹函数。四个零点方向的严格负上界给出 G(w)≤G(0)+g·w<G(0)，适用于每个固定且符合支持条件的 image law。这使用已有 WSP 凸性与盒域单调性，并将其接到本次真实保存输出；不宣称全网络凸性。

四个 ridge 的 F 方向显示区间为：

| ridge | 严格负区间的十进制显示 |
| --- | --- |
| 1e−6 | [−2.4899696087833621e−6, −1.9978744792323003e−6] |
| 1e−3 | [−2.0017467217935621e−6, −1.6060357060724818e−6] |
| 1 | [−4.8802389373008405e−7, −3.9133389299232544e−7] |
| 1000 | [−1.2322387617837289e−9, −9.8816025066537344e−10] |

严格比较使用原有理数，不使用表中舍入显示。完整证明与独审见[输出组合凹性](content_conditional_control_20270101/oof_output_portfolio_20270102/OUTPUT_PORTFOLIO_CONCAVITY_ZH.md)。OOF 曾用于选择 λ，上游 encoder 也在原训练 speakers 上训练；它不是全模型从未见过的确认集。

## 3. 从负结果推进有号输出族

speech 输出 [-1,1] 允许取反，因此可以另立 ||w||₁≤1 的有号输出族。原四个负方向反向后为正；这改变了可行动作集。沿 −r 的得分仍为保存系数 C、A、Q 的二次式，C/Q 不变而 A 变号。

接续任务预先固定二进制步长和验收下界，不读 validation/test 再调整。紧 Q 路线使用保存的精确平方矩；另一个保守路线仅用公共原件和 Qbar≤1/2，以 Lbar=(1+8β)/2 约束曲率。取 α≤min(1,g_lower/Lbar,2A_−) 可同时取得原共同目标和平均 speech MSE 的严格改善下界。

这些是待实际核算的新有限输出任务；原非负域结论保持不变。四条独立 ray 的结论不等于有号四维组合的全局最优；联合优化还需要六个交叉 Gram 项。输出组合也不等于一个可折回的实际 head。F64 执行、PCM 量化、可懂度及独立泛化都要单独检查，微小浮点 MSE 改善可能被交付量化消除。

## 4. Copy5 进一步归约的实际范围

原四进程任务已有一次 native 的 55,810 工作量、1,355,810 setup ticks、8 次神经前向、2,193,408 MAC、23 次正常 owner 操作与 52,288 逻辑输出字节。其旧正常退出后前缀恢复不改称新故障窗口的崩溃注入。

新门先完整重建旧十五到五覆盖、费用、预算、存储与来源，再检查逐 atom 的 video loss≤1/32。固定 delta_k=31(4−k)/256、d=(1+ρ+λ)⁻¹、K=(1+ρ−λ)⁻¹，使用
m_k=delta_k d⁸−Σ_t K^(t+1) max(fee_full,t−fee_k,t,0)/10¹⁰。
原经验 law 的四个下界约为 0.39418019、0.29621316、0.19749793、0.09876297。新四边与旧十边合成全部十四条严格支配边。

22 例实际完成 400 个阈值比较、400 个量化配对比较、98 条含重建的边、两次图编码，共 48 个动作记录。运行约 1.764 秒、外层约 2.082 秒，exit0、ECHILD，0模型/native/owner/逆解；新十源、原165源和原输入前后相同。另有根端独立四项 margin、32 个 fee 项及十四边读回。[完整实际范围与执行原件](content_conditional_control_20270101/copy_catalog_20270101/optional_prefix_gate_v1/ACTUAL_READOUT_ZH.md)已推入 main。

门失败时完整保留旧五条；来源或旧覆盖失配则拒绝。新图第四 BIND 含新证明身份，前三项及历史 scope 仍属旧任务。下一实际步骤先测 singleton native；新 owner 采用需要共同更新 objective、typed wire、当前来源和恢复合同。不能按五路工作量比例猜一条图的费用，也不能将未定价的 host 证明成本记为零。

## 5. 现有视频能力与原件恢复

原 V2 使用 21/7/6 个 capture、357/119/102 个重叠窗口。两颗 HCSN seed 的 test MSE 为 0.009725623137 和 0.009829453986；copy 为 0.010498451035。MLP 为 0.009559629193 和 0.009513757852。原 HCSN 在六个 capture 均优于 copy，但比 MLP 的训练梯度阶段慢约 8.8–10.1 倍。这些是固定小模型与原任务的实测，不能外推 foundation model 优势。

Task B 的[原FUTURE三文件恢复](content_conditional_control_20270101/video_future_recovery_20270102/ACTUAL_READOUT_ZH.md)已实际完成。固定34 captures的136个第4–7帧全部通过官方对象ETag/range、ZIP成员长度和CRC核对；三份RGB32输出共417,792字节，train/validation/test原SHA256逐件匹配。索引两次GET读取1,629,674字节；成员获取136次GET读取26,591,230字节，0重试；解码136帧，0模型/训练/质量评分。根级读回另核原中央目录、136个帧块和顺序；完整像素及原过程记录已私有保管，公开报告保留元数据。该输入缺口已闭合，新27路未来任务的输出、paired law和全费用资格继续推进。

## 6. 控制与 HIA 接线

最新[HCSN入口](../hcsn/CURRENT_AUDIT_20270102_ZH.md)已有连续单Cell V4、森林预算V5、因果belief和F2真实研究消费者的各自有限资格。最新[观察准入](../hcsn_fbsde_review_20261231/forest_budget_20270102/OBSERVATION_ADMISSION_ZH.md)说明，隐环境下混合条件解析核只能先证明预测；最优控制还须保持原参数先验/后验、可观察反馈和共同资源事件相关性。不能用混合配分函数改写未知环境的边际，再把数值下降当成可执行改善。

HIA 的具体价值在固定算术、状态 codec、动作与预算、原生 ABI、来源和恢复。生成器、条件 law/critic、全局策略和外部质量锚仍须共同训练/校准。当前工作优先把已证明的小算子接成同任务的真实闭环，再扩展规模和模态。

当前保留所有原负结果、UNKNOWN、复核程序失误与尚缺证据。OOF 独立读者的前两次错误是元数据断言：三项原参数比较被误写成零，以及沿用了旧 tanh ray 字段；[v3修正后81项通过](content_conditional_control_20270101/oof_output_portfolio_20270102/independent_readback/v3/INDEPENDENT_READBACK.json)，累计320个保存行聚合，不重跑原点积/模型。这些记录与科学结论分别保存。临时工作区曾离线后恢复，已完成任务不因连接变化自动重做。

## 7. 图像Colab环境的实际准备结果

[导入探针v2](image_law_reconstruction_20270102/import_probe_v2/README_ZH.md)在正常HeptaRuntime路由上执行一次、收集完成并释放。四原输入424,592字节前后相同；22个FP32→FP64参数张量、68,592个转换字与原绑定一致。实际Python 3.13.18 / Torch 2.14.1+cpu / NumPy 2.4.6与历史组合不同。本次0模型构造/前向/loss/逆根，仅闭合输入和导入资格；同一预测上的Torch/NumPy归约及历史producer误差桥分别待实测。探针保留原计划过期、准备失败和续计划记录，未隐去执行环境的UID/EUID0、无NPROC及aggregate cgroup限制。

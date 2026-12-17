# 递归 NDU、多输出生成与实际执行：当前状态

## 2026-12-17 03:03 纽约：本轮实际进展

本次状态整理对应 2026-12-17 08:03 UTC；每项实际观测的时间保留在原回执。本节更新 2026-12-16 夜间至本次观测的实际工作；后面的旧记录保留原始日期和实验口径。没有用等待、长时间挂计算或定时任务代替主动研究，也未宣称已完成 20 小时或关闭全部研究缺口。

### 结论与审计基线

encoder 将多模态输入转为受控生成过程的初值，再用递归 NDU 选择 refinement、停止和资源配置，是可以严格定义并逐层实现的研究方向。组合对象应当是联合输出质量的受控增量及算力动作；token、音频、像素和帧没有天然共同的加法单位。训练改变 encoder、transition、decoder 与策略参数；推理在当前参数下求控制，两者需要分别验证。

本轮完整清点所固定的主树为 `ce719c539b3b2e59be459aae7286c18f57cb0709`，完整清点 14,255 个树节点、12,586 个文件，随后审查相关 NDU、Stem、Neuron、反馈、Bellman 与训练实现。这个数字表示全树清点，不能解释为逐行审过所有文件或重现所有分支。主线快照中未找到 `.hia`/`.hepta` 文件；该结论不覆盖其他分支。最新实际 HIA runtime 配置和主线代码库存是两个不同证据对象。

另沿固定 main 和两条研究分支核查模态表示边界，并读取 54 个相关执行/桥接源文件：未发现 MP1/feedback 数组无映射地作为 rollout bitmask 传入的当前调用点。它们属于不同合同，未来连接须按名称映射；[完整范围与源码身份](continuation_20261216/modality_order_boundary_audit.json) 保留。

07:03:40 UTC 的真实 main 已推进到 `215ae819345d0211b512edcbfbe59a03176ee4b8`。从清点基线净增六个 `hepta-intelligence-eval` 文件、752 行；完整静审未发现对 NDU、Stem、reset、预算或五个 CI 修复文件的直接接口影响。新增 wrapper 将不可变 policy bytes 与评测身份绑定，哈希本身不证明推理已执行。[六文件原 patch 与审查](continuation_20261217/upstream_delta_215ae.json) 已保留；旧 head 的 CI 不覆盖这些新测试。

原主线的有限 Q32 递归、外部价值表驱动的反馈、共享 Stem/Q24 构造和预算/STOP 组件均存在；它们尚未组成经过真实自然媒体验证的全模态训练器。具体清点、源码边界和当前 HIA profile 见 [本轮仓库审计](continuation_20261216/repository_audit.md) 与 [HIA 接口](global_ndu_20261216/HIA_RUNTIME_ZH.md)。

### 本轮已经推送的推导与实现

| 内容 | 实际证据 | 已解决的问题及范围 |
| --- | --- | --- |
| 全局 NDU 接口、联合 score、嵌套偏差与控制约束 | [技术补遗](global_ndu_20261216/TECHNICAL_NOTE_ZH.md)，8 组 Fraction 精确例子 | 明确共享噪声只计一次、cross-fit 不能通用去偏、normalize 不是 QP、局部 QP 大步可能降低真实目标 |
| distinct-index 多项式矩核 | [实现和结果](global_ndu_20261216/polynomial_moments/README.md)，6 组实际检查 | 对固定系数多项式及正确 IID `(Y,G)` 构造无偏值与梯度；不替代一般递归条件 |
| 有限优化机制对照 | [完整 6 条轨迹](global_ndu_20261216/polynomial_moments/CONTROL_MECHANISM.md) | 3 方法 × 2 初值 × 200 更新；新方法收敛到该严格凹目标真最优，保留 same-batch/cross-fit 的真实偏差 |
| 一阶 cotangent 与 Torch 接线 | [源码与预检](global_ndu_20261216/polynomial_cotangent/README.md) | `O(Md)` 中间工作量，避免显式 `M×P` 样本梯度表；4 组 NumPy 与独立 28 案例通过；9 组实际 Torch 验收也已通过，见独立结果页 |
| bounded CE 多项式近似 | [证明、程序和 30 组实际结果](global_ndu_20261216/controlled_ce_approximation/README.md) | 将非线性 ratio 目标转为有显式截断界的多项式总体目标，再用 distinct-index 估计；单个随机实现不保证单调/非扩张 |
| 有限二阶矩方差定理 | [证明和 36 组实际结果](global_ndu_20261216/controlled_ce_variance/README.md) | `1/M` 方差加几何阶数截断误差；包含梯度无界但二阶矩有限的解析 oracle |
| 有限时域策略价值误差 | [完整推导和 7 组实际代数验收](global_ndu_20261216/recursive_policy_regret/README.md) | 将截断、抽样、critic、模型与动作求解误差接到同一执行策略的 regret；明确条件抽样与网格覆盖 |
| 固定采样误差的预算分配 | [推导、7 例双精度枚举与独立复核](global_ndu_20261216/ce_sampling_budget/README.md) | KKT 连续分配、可行整数取整及有限 DP；每精度 9,858 可行向量核对，保留两个不等成本贪心反例 |
| Controlled CE 完整神经接线 | [新 API 与预声明验证](global_ndu_20261216/polynomial_cotangent/CONTROLLED_CE_TORCH.md) | encoder→五物理参数 reset→四头→联合 CE，18 参数；源码已冻结，[5 组实际验收与完整制品](global_ndu_20261216/polynomial_cotangent/CONTROLLED_CE_ENGINEERING_RESULT_20261217.md) 已核对；18/18 梯度非零，0.3898 秒，未训练 |
| 加性 entropic 目标的完整轨迹展平 | [证明、6 组实际有限树验证](global_ndu_20261216/trajectory_ce_flattening/README.md) | 匹配折扣/风险日程后消去嵌套模拟树；同一根 CE 与仿射 partition 效用有相同总体最优，保留跨 prompt 目标反转的反例 |
| 直接 gap 与多步训练图 | [完整实际结果与制品](global_ndu_20261216/trajectory_partition/ENGINEERING_RESULT_20261217.md) | run `49996098646` 实际 success；5组/0.6142秒，三 reset、23参数/三种eta全部非零，重组最大差4.164e-17；完整77,713B ZIP、20成员、13原pin独立核验。新四动作/STOP候选另需验收 |
| 极小 eta 的明确均值近似预算 | [证明、API 与40项实际验收](global_ndu_20261216/tiny_eta_profile/RESULTS.md) | 保留正 eta，以精确有理值/梯度偏差分别核预算；1e-200的严格容差与已花满预算不被下溢掩盖 |
| CE 核扰动与近似 encoder 部署 | [独立复核的完整修正](global_ndu_20261216/CE_KERNEL_STATE_ABSTRACTION_ZH.md) | 区分固定law非扩张与law TV/W1敏感性，纳入可行动作映射/遗漏动作/编码扰动；未声称真实encoder已满足uniform条件 |
| Fisher 到神经梯度矩条件 | [新接合推导](global_ndu_20261216/controlled_ce_variance/FISHER_TO_K2_ZH.md) | 复用旧 compact 证明，显式保留神经 Jacobian、trajectory score 与 STOP 条件 |
| 初始 gap 与共享 barrier 的奇异项消去 | [推导、7 组实际代数验收和独立数学复核](global_ndu_20261216/gap_structure/README.md) | 真 Fisher 极点为 rank-one 的 1/g；共享 barrier 的后续 Jg=0，scaled-softplus 控制首步；可选 p3 STOP 单独改变策略 |
| 未截断负电压的 reset Fisher 与有限轨迹矩 | [新证明和 6 组精确代数结果](global_ndu_20261216/reset_fisher_moments/README.md) | 去掉电压负方向紧界；以四次状态包络及轨迹矩接合 K2，仍明确 active gap、完整 Jacobian 和 STOP 条件 |
| 直接初始 gap 的浮点参考核 | [完整源、40 项独立高精度/边界验收](renewal/initial_gap_20261217/README.md) | 精确比较已表示输入的 bridge crossing，终 gap 一次舍入；120/180 位独立反射密度对照，最大 scaled 差约 1.018e-15；保留首轮 timeout |
| frozen reset law 的一阶 Torch bridge | [实际 CPU 验收](continuation_20261216/torch_engineering_observed.json) | 8 组全通过，包含参数/广播梯度、极小 eta、拒绝非法域；不是完整神经训练已接通 |
| Merton 条件高斯特例与同矩反例 | [推导和完整高精度结果](global_ndu_20261216/merton_gaussian_ce/README.md)，05:19 UTC 实际 ROG oracle 两例通过 | 明确精确 QP 的条件，以及均值方差相同仍有不同最优组合的非高斯情形 |
| 原科学任务的结果回收验证 | [v3](neural/step_projection/transport_20261216/README_ZH.md)、[provider-cache](neural/step_projection/transport_20261216/provider_cache/README.md) | 15 与 19 组工程测试通过；明确区分数据完整性、router collection 与云资源释放 |
| 独立科学结果读取器 | [完整源码、22 项实际工程验收与独立复核](neural/step_projection/science_auditor_20261217/README.md) | 固定 18 格原选择协议，重算媒体、U、320 步轨迹和账本；尚未在未取回的真实数据上执行 |

有限优化例子的目标为 `J(theta)=.4 theta+.1 theta^3-theta^2`，其唯一真最优为 `0.20638949345104696`。same-batch 固定点约 `0.2319748181`，cross-fit 约 `0.2131000614`，两者真实目标损失分别约 `6.1240268e-4` 和 `4.2213281e-5`。每个更新实际调用新的有限矩核，所有轨迹都保留；这是有限机制验证，不能换算为自然媒体训练收益。

CE 误差定理要求固定奖励域、固定 eta、正确可微 law 及给定条件下的独立副本。令 `r=tanh(eta*(U-L)/2)<1`，则值截断误差不超过 `r^(d+1)/(eta*(d+1)*(1-r))`；完整梯度 MSE 不超过 `(K2^2/eta^2)*(2/(M*(1-r)^4)+r^(2d)/(1-r)^2)`。这些常数会随风险强度、奖励范围、网络 Jacobian 及二阶矩变差；有限性不是实用样本效率的证明。

原 compact Fisher 常数为 `136216256131/777924 ≈ 175102.2672`。原证明实际给 trace 上界，不再乘物理坐标数 5。新的神经/轨迹接合仍需要所有 active 条件状态处于声明域、完整 Jacobian 和 payoff 偏导二阶矩；Brownian 末端电压并不会自动留在该域。


新的 [半无界 reset Fisher 推导](global_ndu_20261216/reset_fisher_moments/README.md) 已将原紧状态域推广到电压负方向无界的情形。原 law 不做 clipping 或删尾；固定非退化物理参数和 active gap 下，`tr I(v) <= B(|v|)`，B 为非负系数四次多项式。reset 状态的 L4 范数至多按步数线性增长，完整 Jacobian 统一有界时 reset trajectory Fisher 得到 `O(H^5)` 上界；若只有随时域变化的 Jacobian 界，必须显式保留。6 组标准库 Fraction 验证实际通过，包括 1,200 条确定性路径代表；这些路径不是 Brownian 抽样。它解决负电压支持的一项理论缺口，active gap、完整 joint score、payoff 偏导矩和神经质量仍需各自验证。

新 controlled-CE 五组完整 CPU 图验收已实际通过，并下载/核对全部 20 个制品成员与 13 个源码身份。它证明固定输入的端到端一阶接线。另已记录极小 eta=1e-200 的浮点下溢反例，不能将该数值误差并入总体截断界；详见 [数值域记录](global_ndu_20261216/polynomial_cotangent/CE_NUMERICAL_DOMAIN_NOTE_ZH.md)。


[初始 gap 的结构推导](global_ndu_20261216/gap_structure/README.md) 进一步移除统一 gap margin：固定共同 gap 历史并跨步共享同一 barrier 时，后续 Jg 精确为零，实际奇异方向在神经 Jacobian 拉回时消失。首步 scaled-softplus 给有限上界。完整 Jacobian 加权矩、payoff 路径导数和具体 Core 接续语义仍需匹配。7 组标准库代数验收已经实际通过；新的直接 gap 浮点 reference 已完成 40 项独立验收；仍不将有限 fixtures 当成整个 F64 参数域的无误差证明。

### 科学运行已完成，19 个数据制品取回仍被认证阻塞

原科学请求 `ndu-generator-step-projection-20261215-v1` 的第一个 transport 通过正常流程确认从未提交 kernel 后退休。随后 `ndu-generator-step-projection-20261216-attempt2` 只执行了一次完全相同的冻结源码，SHA256 为 `6b09ad437608897f05be1b18be7b21bfbcdaf951285deea862603ee66cab7866`。

Colab T4 的实际科学阶段为 303.253993574 秒；provider 终态 `succeeded`、exit 0，科学进程组已停止。已核对的 444 字节 stdout 报告 scientific_complete/transport_complete。19 个数据制品包括 17 ZIP 与 2 JSON，总计 529,038,200 字节；这些数据字节尚未全部进入 ROG 缓存。完整 provider 清单加 stdout/stderr 为 21 文件、529,038,644 字节。

实际 provider-cache 校验读取了三个外部原始锚点后明确失败：仅 stdout/stderr 2 文件存在，19 个数据文件缺失。后续支持的非交互账号检查返回 `AUTH_KEYRING_LOCKED`，需在 ROG 本地桌面解锁现有登录钥匙串。先前三次下载只保留 `OSError` 类型，不能证明它们都由钥匙串锁定引起。

另外已定位当前存储阻塞：ROG `/tmp` 有当前用户硬配额，剩余仅 39,936 字节，虽然全文件系统仍有空闲。标准 `TMPDIR` 已改用本任务在 home/ext4 的专用临时目录进行预检；同一 SDK Python 实际写入、fsync、读取并校验 32 MiB 后只清除自己的探针，0.212773 秒通过。源码、CAS 位置、原 provision/job 身份和 512 MiB 合同不变。已保存 [原配额观测](neural/step_projection/transport_20261216/attempt2/storage/own_user_quota.raw.json) 与 [实际存储回执](neural/step_projection/transport_20261216/attempt2/storage/temporary_storage_preflight.raw.json)。05:38 UTC 非交互复查仍返回 `AUTH_KEYRING_LOCKED`，因此未启动回收；这项配额证据不能追溯证明旧 OSError 的具体原因。

- [原终态与已核对 stdout](neural/step_projection/transport_20261216/attempt2/cloud_terminal.public.json)
- [实际缓存缺失与认证观测](neural/step_projection/transport_20261216/attempt2/cache_and_auth_observation.json)
- [实际负向完整性校验](neural/step_projection/transport_20261216/attempt2/provider_cache_incomplete.json)
- [非交互认证原始回执](neural/step_projection/transport_20261216/attempt2/noninteractive_authorization.json)
- [同一任务的恢复步骤](neural/step_projection/transport_20261216/attempt2/RECOVERY_AFTER_KEYRING_UNLOCK.md)

原协议是在独立 selection split 选择 checkpoint、并在生成持出 IID/OOD 前冻结 18 项选择。因此主结果必须按原选择规则读取，不能悄悄改成 epoch 20；固定最终 epoch 若另做敏感性分析，必须独立标明。当前尚未读到实际 18 行训练比较，不能宣称投影提高质量，也不能把计划 5,760 次 AdamW 更新当成已审计计数。完整 `.pt` step-vector 重放还需受控 Torch 环境。

正常 router collection 与 owned runtime release 均未验证。科学进程已停并不表示 Colab VM 已释放。认证恢复后沿用同一 provision/job/request 取回原文件，逐字节校验，再正常收集和释放；不能另开第三次科学训练掩盖回收失败。

### 当前工程门与真实科学缺口

原 reset bridge CPU run [49971568312](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49971568312) 已成功：Python 3.12.16、NumPy 2.4.6、Torch 2.14.1+cpu，8 组、0.3211 秒。新增 cotangent 的独立 run [49978591303](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49978591303) 随后于 05:19 UTC 实际成功：9 组、2.1734 秒；同任务 controlled-CE 30 组也通过、0.3927 秒。已实际下载完整 91,177 字节 ZIP、核全部 20 成员与 10 源码身份；[完整结果](global_ndu_20261216/polynomial_cotangent/ENGINEERING_RESULT_20261217.md) 独立保存。该验收覆盖声明的一阶接口，不是完整神经训练。

另一原控制分支 #8583 已修两处实际 Rust 格式问题，并合入当时主线 `ce719c539`。其 `65e8125f14742f2a3685ec012a3c0c842cbc7a1e` 的 architecture 源码/合并树检查已通过，完整 required gates 仍未全部完成。scoped shard 0 的真实失败是 3,600 秒命令超时：全部 196 个工作区 package 落在 shard 0，约 39 分 40 秒用于准备/编译，20,872 tests/411 binaries 才开始运行。完整工作区四路 nextest 分片已在 `8c87ca2bb688ae98e62c6e4bdc77b698c5a0f7cc` 推送：保留所有包的 feature 图，按测试用例哈希分片。本地 Ruff 后的 53 项 Python 回归实际通过；这不是本地 `just fmt` 回执。新 head 的 GitHub scope 测试已通过（78 项），[完整日志](continuation_20261217/full_workspace_ci/scope_78_tests.log) 已保存。原 shard0 的 33 测试真实 nextest fixture 已通过，涵盖 feature 图、四片并集/互斥和空桶失败语义，[原步骤观测](continuation_20261217/full_workspace_ci/native_fixture_step_observation.json) 保留。07:03:40 UTC shard0/shard2 已进入全仓测试、shard3 启动、shard1 仍排队；四片终态与 required 汇总尚未获得。原 3,600 秒命令期限不变。

已推送的 [完整轨迹桥接](global_ndu_20261216/trajectory_ce_flattening/README.md) 给出一个可直接训练的明确子类：`eta_(k+1)=beta_k*eta_k` 时，加性净奖励递归精确等于完整折扣回报的一次根 CE。固定同一个根时 `J=E[-expm1(-eta*(T-c))/eta]` 保留总体最优策略，且完整轨迹提供无比值的一阶无偏梯度。平均逐 prompt 的条件 CE 与联合根 CE 必须分别声明；已保留共享参数策略类中选优反转的两 prompt 反例。6 组标准库验证实际通过，含 24 个有限策略/日程配置、12 个 joint-gradient 配置和 9 组各 64 个完整样本世界，没有训练。

自然资产已恢复到当前可核验状态：[CLIP完整原件](real_backbone/muni_natural_quality/audit/clip_recovery_20261217/canonical_clip_recovery_v4.json) 证明原v4文件仍在，932,768,134B/完整SHA匹配；旧v1 failed/exit4记录继续保留。本轮未重下CLIP。[原环境与MUNI恢复记录](real_backbone/muni_natural_quality/audit/clip_recovery_20261217/canonical_muni_environment_recovery.json) 定位了原CPU Python3.14.4、Torch2.14.1+cpu的安装身份，但不把metadata当作实际import。原MUNI指定缓存为空、实际FileNotFound，正在按[独立下载恢复合同](real_backbone/muni_natural_quality/audit/clip_recovery_20261217/RESTORE_MUNI_PROTOCOL.md)恢复同一固定SHA外部资产，复用既有成功inventory。自然v2源码早在12月15日已stage、无已观察admission/result；本轮尚未执行自然forward。八图feature重建的identity-copy目标可直接取得，仍是机制pilot。

下一步必须按依赖关闭：先取回与独立审计已有 18 轨迹结果；将已通过一阶 Torch 验收的明确联合 law、递归目标和新估计器接进 encoder–Core–decoder 的训练图；随后以匹配预算与强基线验证多模态共同正确、语义一致和独立 OOD。真实自然媒体、在线状态充分性、混合 reset/STOP 的完整可微合同、一般递归 NDU 的全局训练最优、浮点/GPU/HIA 实现误差都仍是科学或实现缺口。

现有历史神经结果保持：完整初始生成器三 seed IID 共同正确约 8%，加 factor 监督降至约 4.9%，持出 OOD 均为 0；raw MLP 的共同因素 IID 86.5885%、OOD 11.2305%。这些证据说明表示、目标与联合生成需要继续改进；方法正确或控制收益不能替代语义质量。

## 2026-12-14 至 15 历史记录

以下按原始时点保留，用于审计历史结论、实验和失败。与当前执行状态冲突时，以上本轮观测为准。

本页于 2026-12-15 05:48 UTC（纽约 2026-12-15 00:48）恢复接续更新，用于接续 [早期完整审计](AUDIT_ZH.md)，不覆盖或改写已冻结的旧实验。研究正在推进；本页不是“所有 blocker 已关闭”或“已运行20小时”的声明。没有创建每小时续研自动任务。源码、原始数组、失败收据、独立复算和实际推送分别保留。

## 2026-12-15 恢复接续：科学完成与交付范围

已直接读回远端第二十四批 7926896ab2d42d2070abda1d01a15ce7090387d6，较第二十三批严格前进1个提交，149个文件；原大包 push 的HTTP408失败不再代表当前远端未交付。18条真实生成器训练、112个原科学成员、21.85MB独立根状态重放和冻结count law五物理参数VJP均已在该提交内。旧失败收据和原数值保持。中断时间没有计作主动研究时长。

本次先提交已冻结并审阅的 [联合law八参数梯度](renewal/JOINT_LAW_VJP_ZH.md)、[实际结果](renewal/JOINT_VJP_RESULTS_ZH.md)、[运行收据](renewal/joint_vjp_runtime_receipt.json) 与 [Core桥接推导](renewal/CORE_LAW_BRIDGE_ZH.md)。原唯一科学作业已于上一轮成功；本次没有重跑。ROG读取暂时超时，故这次小文件提交尚不包含 `joint_vjp_results/analysis.json`、`summary.json`、`partial.json`、`artifact-manifest.json` 或 `joint_vjp_preflight.json` 的原始字节。它们的精确大小、hash及待交付范围见 [交付清单](renewal/joint_vjp_results/README.md)。原RESULTS文档的“完整数据保留”指已完成并保存在ROG的原数据，不等于此刻这些成员已进入Git ref。

已冻结源码Git blob及SHA256全核，两个Python文件通过静态语法解析；当前ROG不可达，因此本次尚未新增 `just fmt` 收据，恢复后继续执行并补原件。第二十四批的原 `just fmt` exit0收据不冒充本次检查。自然媒体质量、连续自适应Core、持出OOD与全局训练最优仍开放。

## 结论与当前最重要的缺口

encoder 初始化多模态生成状态，再以递归 NDU 控制 refinement、停止和计算分配，在明确状态、信息、效用和预算的有限问题中可以实现，也能证明相应最优值存在。当前已经有实际神经 forward、条件风险 Bellman、已收费的可执行控制器，以及真实树上的效用伴随。尚未得到可训练的通用全模态基础模型、Hepta 的普适优势或完整预算下的可部署全局最优策略。

现阶段最应优先解决的是生成的共同语义质量。在本轮12个小型冻结 residual 模型、21条路径的受控干预诊断中，四模态共同正确及共同一致均为0。这里严格限定到该小型合成模型；不能外推为整个 Hepta 项目或所有历史训练都为0。控制器提高合成代理净分，不会自动修复这个缺口。末层直接修复已经实际完成并独立复算：IID共同正确率从0升到约0.46%，OOD仍为0且净分下降。原始输入的解析结构基线约99%共同正确。随后42个因素探针已完成及独立复算：raw MLP的IID共同因素正确约86.59%，冻结z12约36.8%；raw在OOD也降到约11.23%。不能把瓶颈全部归给最后一层，更不能将有限探针失败解释为互信息为0。实际四输出头的三臂训练已在正常Colab T4完成并独立复算，完整初始生成器将IID共同正确提高到约8%，但OOD共同正确仍为0；见2.7节。

## 1. 仓库审计范围与项目既有进展

起始固定主树12,550个blob、5,803个heads快照及40个模块绑定已完整清点，但未逐行审阅所有文件，也未逐分支复现全部实验。2个production登记不能换算为“完成5%”。主线已有共享encoder/stem、NDU规格与有限递归、Hepta状态、MP1预算/反馈owner、Bellman表格原语及限定weight edit，不能说项目只有文档。

本轮持续复核先到 fcc0dc0884ac35ffb1685f84a2d038536606ffb8。最近 c88→fcc 的12个可达提交净改两个Planner文件49行，没有改变神经生成或NDU实现；该增量只做源码检查，没有冒称重跑Windows/Rust测试。见 [最新主线增量](neural/v2/runtime/MAIN_DELTA_FCC.md)。

此后已直接比较 fcc→816c5c27eaa994c0499932df0ee8d903637e74c7：10个可达提交净改两个compaction host/test文件228行，未改NDU或生成器。此项是源码增量审查，不是全Rust回归。PR元数据中的旧base_sha不是主线已回退的证据；本轮另行compare确认该旧值是816的祖先。

2026-12-15又固定主线b71d226f55a5ce627ee138d9e7294d5f001570e6，较816严格前进53个可达提交、净15文件798增70删。已审全部净diff和新增Stem模块：实际增加shared Stem/Q24→Neuron纯构造边界、完整encoder pipeline digest、兼容索引退休/容量计数及收据/测试fixture改进；没有新增真实encoder执行、NDU训练或媒体质量结果。当前边界宽度≤512，768维CLIP/MUNI特征须另行明确投影与量化，不能直接视为已接通。本次28个blob逐字节核SHA，未跑Rust；主线CI尚未取得完整通过结论。[精确主线增量](neural/v2/runtime/MAIN_DELTA_B71_ZH.md)

还直接审阅了 NDU 上游最新理论源及活跃训练分支，而不再只依赖旧摘要。UPA是有条件的价值逼近；当前NDU-RL稿已撤回超出一般RL的严格分离主张；真实Qwen LoRA更新已经存在，但单seed最终正确概率仍很低，强采用确认也没有证明主方法优于近oracle强基线。具体版本、读取范围、未重跑的实验数值与接合约束见 [上游审计](neural/v2/runtime/UPSTREAM_NDU_AUDIT_20261214_ZH.md)。

## 2. 已实际完成的新神经结果

所有下列数值来自小型合成任务，原base每个11,512参数，训练seed只有11/23/37三个；12个core×arm行不是12个独立训练seed。U=.55mean(exp(-loss))+.45prod(exp(-loss))不是人类质量或成功概率。

### 2.1 便宜控制器：IID改善成立，OOD回退仍未建立

新版控制器在冻结生成器上直接求解ridge，改变了昂贵critic的实际费用结构。新数据分离训练、选择、gate及持出test/OOD；旧gate失败后封存的810404/810505没有打开。

| 策略 | IID test相对重新选择的强fixed，12模型均值 | 正模型数 | IID平均MAC |
|---|---:|---:|---:|
| 旧critic | -0.00080172 | 0/12 | 见完整结果 |
| text_open | +0.00083179 | 12/12 | 14,115.02 |
| all_open | +0.00067773 | 12/12 | 15,705.13 |
| text_feedback | +0.00088457 | 12/12 | 14,064.25 |

这是真实执行并扣除查询MAC后的比较，不是事后退还critic费用。独立NumPy审计核对61个清单成员、294,912条策略请求及全部保留账本；浮点64重放argmax没有变化。36个能从原失败ZIP完整恢复的成员与正常transport replay逐字节相同；replay不是新独立trial。

OOD上，text_open和text_feedback相对直接STOP分别平均 -0.00269766、-0.00215597，均12/12为负。all_open/选择后部署的某些均值为正也主要集中于一个训练seed；不能声称可靠OOD回退。反馈与open同时改变特征、函数类及费用，差额不是纯粹的信息价值。见 [完整v2结果](neural/results/control_v2/)。

### 2.2 Critic精确折叠：真实省算，质量和动作保持

既有critic的重复输入块可代数合并。实测12,288条策略轨迹一致，质量及生成动作MAC差为0，独立核对35,596次score查询。IID平均查询MAC少约1,942.319，按固定κ对应净分增加约0.001059293。该结果减少执行矩阵工作，注册参数总数并未降低，也没有以MAC节省冒充墙钟提速。见 [specialization结果](neural/results/critic_specialization/)。

### 2.3 迭代交换与语义代理

同权重下切换latest/initial-only读取，9条不受影响路径严格相同，12条混合路径只允许第二次更新的模态变化。独立重建损失与效用通过；虽然检测到实际输出变化，24个主要组的同时Hoeffding区间均包含0，没有建立语义收益。

固定64模板的因素decoder由另一程序重新实现，4,032次argmin一致。随后固定一个不读输入的训练分布常数基线，OOD均值U约0.54284263，高于Hepta初始输出约0.52773476及ordinary约0.52652181。标签可见、无费用的21路径oracle在三seed平均上仍低于该常数基线，但不声称每个checkpoint/请求都被支配。这个基线是预先声明的后续诊断，不被混入原确认门。

代理U的数学边界、充分正确阈值及“更厌恶风险仍可偏好模糊平均”的反例已写出。共同一致也可能共同错误。见 [intervention结果与分析](neural/results/intervention/)。

### 2.4 末层直接解：IID代理改善，语义和OOD没有闭合

新CPU合同完整运行12组模型，源程序33.150895秒、GNU time墙钟35.50秒，54个产物完整收回。只改四路24→D末层affine共5,200参数，非affine张量哈希不变；拟合的是固定变换目标下λ=.001的残差ridge子问题。它没有直接求解原NDU全局最优参数。

| 新旧模型比较，均12行均值 | IID净效用差 | IID共同正确率（原→修复） | OOD净效用差 | OOD共同正确率 |
|---|---:|---:|---:|---:|
| 同为STOP | +0.04507799 | 0→0.455729% | -0.00418249 | 0 |
| 同一旧fixed路径 | +0.04591832 | 0→0.406901% | -0.02218627 | 0 |
| 双方各自从select重新选最强fixed | +0.04918968 | 0→0.439453% | -0.01455195 | 0 |

最后一行IID为12/12正，OOD为10/12负；不能据代理提升把末层修复写成语义或OOD成功。独立审计重新生成7,168个原数据请求，核对48个ridge解、1,548,288个portfolio、6,193,152次因素argmin、456个神经hook及48组CPU账。F64与原F32有13处近边界argmin差异，完整保存regret/数值比较容限，没有隐藏为零差异。最大U误差2.7315e-7、weight解差3.1131e-13。

审计器曾遇两处实现错误，原失败源码/JSON和无阈值变更的修复收据均保留；没有改科学runner或重训。[CPU原结果与审计](neural/results/decoder_affine_cpu/)

### 2.5 原始输入能恢复信息，尚不能证明encoder保留信息

预冻结的已知64因素字典与噪声模型，对512个IID/512个OOD输入分别识别507/505个正确共享因素，即99.0234%/98.6328%。固定64支持均匀先验用于两种split；没有偷用仅四个OOD标签的先验。60支持版本在OOD共同正确为0，说明支持限制本身影响结论。

这是已知合成结构的解析posterior诊断，不是训练得到的组合泛化，也不是免费基线。字典搜索、RSS、三档噪声积分和CPU/内存费用单列。Q256为事先固定主值；Q64/128/256的MAP全部相同，量化cell积分仍未实现。四输出来自同一因素使agreement=1是结构事实，正确率另核。

独立程序核对5个原清单成员、786,432个似然数值、6,144个posterior决定、4,096个portfolio和12,288个旧模型配对，0个argmax差异。该输入基线和新affine实验的数据seed不同，不能直接把两个百分比差当作因果效应。[原输入证据](neural/results/input_semantics/)

### 2.6 冻结表示探针完成：表示与OOD支持都有缺口

正常Colab Tesla T4实际完成42个线性/MLP探针、84个持出评价、101个原科学成员，科学用时59.012261269秒。三个探针初始化先在同一base seed内平均，训练重复单位仍是三个base seed。

| 表示与读出 | IID共同因素正确率 | OOD共同因素正确率 |
|---|---:|---:|
| raw208 + MLP | 86.58854167% | 11.23046875% |
| Hepta z12 + MLP，三base seed均值 | 36.79470486% | 1.55164931% |
| ordinary z12 + MLP，三base seed均值 | 36.87065972% | 0.70529514% |

raw线性读出IID约82.23%、OOD约8.17%。所有原STOP四输出的共同正确仍为0。known renderer的agreement为1是按同一个因素字典生成的结构事实，不是实际学习的多模态decoder成功。

独立程序核对101个清单成员、7,168个重新生成的输入、43,008个F64根状态、301,056次readout、903,168个因素argmin及全部计算账，argmax差异0。最大根状态差5.8351e-7、logit差3.5892e-6。没有独立重训整个AdamW轨迹；初始化、步数、样本顺序、候选选择因果性和最终数值单独核验。[原始结果与独立分析](neural/results/factor_probe/)

### 2.7 真实三臂训练完成：全初始参数有IID收益，因素辅助未带来更好输出

六个原base分别完成decoder_only、initial_full、initial_full_factor，共18条轨迹；全部候选按冻结规则select后才打开新持出数据。真实运行5,760次AdamW更新、40,176,156,672个dense Linear MAC，Tesla T4科学执行126.086074767秒。仍是三个配对base seed；18条轨迹不是18个独立重复。各臂相同步数而MAC不同。

| Core | decoder_only IID共同正确 | initial_full IID共同正确 | initial_full_factor IID共同正确 | 三臂OOD共同正确 |
|---|---:|---:|---:|---:|
| Hepta | 0.325521% | 8.203125% | 4.947917% | 全部0 |
| ordinary | 0.325521% | 8.072917% | 4.850260% | 全部0 |

initial_full相对decoder_only在三个base seed的IID共同正确均改善；加入因素分类辅助后Hepta三个seed均下降，ordinary两个下降、一个相同。辅助分类准确不能替代真实四输出准确。initial_full的OOD代理U相对decoder_only均值下降约0.02541696（Hepta）及0.02134697（ordinary），没有得到OOD成功或Hepta特异优势。

独立数据/参数重放核对112个原成员、90个候选checkpoint、7,168个重新生成请求、141,312个根状态及565,248次输出因素argmin，F64 argmin差异为0；未重新训练整条AdamW轨迹。原18组权重、训练/选择/持出数组、账本、原manifest及独立21.85MB重放都在第二十四批。[实际结果](neural/results/generator_repair/) · [独立精简汇总](neural/results/generator_repair/analysis/generator_repair_compact_v1.json)

### 2.8 下一干预：真实 AdamW 候选步的主任务保护（源码已冻结，训练未执行）

新三臂保持原初始生成图和20 epochs，比较native、factor和factor_projected；每臂都计算原生/混合的两个AdamW影子候选，momentum、clip、eps及decoupled decay均已进入实际参数步。半空间投影只给出原位置主任务梯度下的局部一阶不增证据，实际有限步loss、共同语义和OOD仍必须测量。两项精确有理数反例已保留：当前辅助梯度为0仍可有历史momentum干扰；负的一阶额外步仍可使有限native loss升高。[冻结协议](neural/step_projection/PROTOCOL.md) · [反例证书](neural/step_projection/OPTIMIZER_COUNTEREXAMPLES_ZH.md)

全部8角色源和独立CPU工程driver已核Git/SHA256/AST；专用无PR分支ca502f6f0f57000fb3dec05e8b4a36b010be0b80创建了一次目标Actions run49482031585。截至本次记录该唯一job152327614144为queued，不能当作Torch语义预检已通过。CPU工程仅检查小张量AdamW/None-zero/投影及两个四样本图，不打开科学checkpoint或12000101等新科学数据；完整训练仍优先正常HeptaRuntime Colab/Kaggle并要求T4同源预检。正式科学产物当前估计约450–500MB，尚需按实际provider合同核验输出和回收上限，不能把此估计当已观测大小。[CPU准备/资源合同](neural/step_projection/ci/WORKFLOW_PROPOSAL.json)

## 3. 递归 NDU 的实际闭合部分

### 3.1 真正的条件递归与同终时结算

实际73节点神经树使用一个请求内不变的60状态隐藏目标、已知posterior及独立生成coin。324个模型×噪声×风险×预算组的Bellman递归与完整可行策略枚举相符，最大差在浮点舍入量级。固定η的tower性质得到核验；变化η时不能拍平成一个终端CE。

原STOP会按停止深度结算隐藏风险，随后冻结固定T的诊断将STOP解释为输出不再变化、等待同一终时结算。这个版本不收新增等待延迟费，是估值诊断。修正引起的某些值变化约0.00135–0.00154，远大于这棵树中小的后续反馈收益，因此两者必须分开。

主要增益来自依输入选择一条预先承诺路径。相对于免费准确的条件open-loop oracle C，未来coin适配的D-C很小；sigma=.20下部分组的平均收益折算为额外查询MAC上限还不到1。该结论只限制超过C后的增量。真实廉价策略B可能低于C，D-B=(D-C)+(C-B)，不能用小D-C证明付费计算普遍无用。

完整原始与固定T结果分别见 [recursive](neural/results/recursive/) 和 [fixed settlement](neural/results/recursive_fixed_settlement/)。枚举器本身每输入297,216 MAC，超过部署预算；不冒充免费在线planner。

### 3.2 实际树上的固定策略伴随

已经对全部10,368个请求策略计算真实递归效用对终端U的导数。6,912个共同η实例的flat-tilt权重一致，最大差4.44e-16；权重非负、总质量1，324个预定方向的有限差分最大误差7.17e-11，物理费用账差0。变化η下，拍平到根η或终端η确实会改变权重。

这关闭的是固定策略、概率律、费用及状态下的dV/dU。[算子](recursive_ndu/recursive_adjoint.py) 和 [实际审计协议](recursive_ndu/NEURAL_ADJOINT_PROTOCOL.md)。

### 3.3 H2真实末层参数链已实际通过

同一固定T策略下，seed11的Hepta/ordinary×latest/initial_only、32请求、三个η profile，共12cells与384请求策略，已经把dV/dU链到真实5,200末层参数。独立NumPy/SciPy重建全部73节点，源Torch CPU核验state，且新逐模态loss与冻结double公式核对；原递归NPZ只有U，没有冒称重放了原loss数组。

预定10方向×2步长的7,680请求检查和240均值检查全保留，最大误差分别1.8631e-11/1.3043e-11。保存全部62,400个均值参数导数，科学程序3.926011秒。目标是32个请求各自条件NDU的算术平均，未再套一个跨请求CE。

这仍是固定policy/posterior/coins下的末层子空间，训练步数0、policy重优化0。这一早期末层子空间不能被写成全模型梯度或质量改进；下面3.4节给出后续完成的完整参数链及有限更新。[H2协议](recursive_ndu/H2_HEAD_VJP_PROTOCOL.md)

### 3.4 全参数VJP、有限真实更新与公开重放

已将固定策略递归目标接到实际16,792个注册参数、67个张量：覆盖encoder、fuse、Core、解析first-passage、原mean-reset、first heads、residual drive/delta和共享状态。12个固定profile保存201,504个均值偏导；69个方向、两个步长，52,992个请求及1,656个均值有限差分全部通过。原F64/独立NumPy的latent误差1.33e-15、U误差3.33e-16；最大有限差分误差分别约1.86e-10/1.16e-10。原初值包装器的no_grad保持；新训练包装器明确恢复该链，未改原历史语义。

在固定叶概率、策略、偏好及费用下，终端效用的真实有限变化d满足：grad J(U)·d−eta_max*osc(d)^2/8 <= J(U+d)−J(U) <= grad J(U)·d。这个界不需要额外乘时间深度，也不声称权重目标全局凹。实际36个独立theta+alpha*g候选保留全部alpha=.01/.05/.1，未选择最佳alpha；36个平均下界均正，实际平均DeltaJ为3.25225e-5至4.15357e-4。但1,152个请求—候选中仍有114个请求下降，不能称逐请求或持出改进。均为同一已打开32请求、固定history policy，没有新heldout或多步优化。

公开输入迁移也已实际重放：从d15 Git对象隔离核13个源、6个family、138个成员（80,640,404 B，其中117个数值成员74,038,970 B），重新执行全部12格。四个NPZ中的104个数组、7,876,892个数值连同容器SHA逐字节相同。旧源与其旧hash门未改；公开入口绑定新的manifest。迁移重放不计为新独立实验。相应新结果按原科学身份持续收仓。[递归算子与合同](recursive_ndu/)

## 4. 新的证明与方法论约束

| 已完成内容 | 具体结论 | 没有由此得到的结论 |
|---|---|---|
| [belief误差参考](recursive_ndu/BELIEF_ZH.md) | 有界效用下CE对TV误差的显式界、有限TV球最坏值与误差传播 | 真实learned belief已满足某个TV半径 |
| [信息与计算价值](recursive_ndu/INFORMATION_VALUE_ZH.md) | 固定η下VOI为零的共同最优动作判据，PI/TV/MI上界；变化η分解信息时序重定价；XOR说明零新增Shannon信息仍可有正计算价值 | 自产self-critic自动取得新的外部证据，或上界器免费 |
| [概率校准](recursive_ndu/RISK_CALIBRATION_ZH.md) | CE_eta(log q)在无限制有限分布上的最优q∝p^(1/(1+η))；明确改变reward可恢复proper性 | 原风险训练默认给出校准posterior，或该变换保留原风险目标 |
| [有限状态与预算](recursive_ndu/MODEL_WELLPOSEDNESS_ZH.md) | 用6个实际checkpoint给出全有限输入实数模型的状态界；有限Bellman值存在；最高预算允许eager4步165路径、deferred6步5461路径 | 两步实验已经全预算最优、机器浮点全域认证或无限时稳定 |
| [四路耦合可识别性](recursive_ndu/COUPLING_IDENTIFIABILITY_ZH.md) | Pε四比特族全部1–3阶边缘相同而四路组合最优动作相反；均值/协方差不足；精确有理数证书确认η8的风险排序反转 | 低阶配对数据可以自动恢复任意四路效用，或未知动态joint law已被识别 |

这些证明和有限数值见证是实际完成的研究工作，不能算成神经训练收益、更多独立seed或真实基础模型实验。风险参数变化时，费用、信息时序与概率训练的语义尤其不能在不同公式间混用。

### 4.1 从命中概率进一步到 reset 联合分布

独立冻结的一维参考已证明即时归零后继续演化的 E N=sum_n H(n*b-v)、E V=v+mu*T-b*E N、计数尾界及同均值不同下一段命中率反例。324格与9个Laplace恒等式均独立数值通过，80万条精确等待时间采样路径保留。另一次独立审阅发现旧Laplace表达在负mu、极小折现时分母消去；v2最小符号分支修复后57格90位验证全部通过，旧9次异常和12次超容差有限值保留，原324/9回归无warning。旧源与结果没有被覆盖。

实际6个Hepta checkpoint的168,192个标量状态随后做了局部诊断，观测前后整个forward逐字节相同。即时reset与原区间末reset电位均值的归一化平均绝对差为1.02%–2.10%，最大13.28%；单区间至少两次命中概率最高5.35%。新均值从未反馈到后续模型，不能把这个差异当作实际语义损失或修复收益。[实际状态诊断](renewal/checkpoint/RESULTS_ZH.md)

新的带符号计数与终值CE保留N,V依赖：C_eta^mu(rN+qV)=q(v+mu*T)−eta*q²*sigma²*T/2+C_eta^(mu−eta*q*sigma²)((r−q*b)N)。576个90位计数对照、48个原漂移最大值/终点双重积分全过，最大差分别4.99e-12/4.08e-12。非线性continuation在最细网格的一步/分步差3.68e-15，均值代入低0.01524。这是冻结系数/固定eta的精确风险特例，截断界没有向外舍入，半群积分只有声明网格的数值收敛证据。[推导](renewal/SIGNED_JOINT_NDU_ZH.md) · [实际结果](renewal/RISK_RESULTS_ZH.md)

law/eta的全导数也已独立90位检查。概率随参数变化必须加入概率律导数；把已学习belief或风险偏好也当作可自由提高分数的参数，会改变问题。固定law的终端效用凹性不意味着神经权重目标凹，也不保证一般混合控制能在多项式时间全局求解。[控制结构](recursive_ndu/CONTROL_LANDSCAPE_ZH.md) · [law梯度](recursive_ndu/LAW_GRADIENT_ZH.md)

### 4.2 固定 gap 的联合 law：一般下游训练接口已实际验证

新状态使用`(N,U=b−V)`的固定支持，并在重建电压时保留`D_b V=1`。这解决了原固定电压 barrier score 在阈值处的发散问题；对采样出的floor直接求导仍会漏掉概率律变化。源码、证明、两项数值极值修订在首科学前冻结，v1未执行，原身份和字节均保留。

v2在恢复后的本地一线程参考环境一次完成：600个90位score差分、48个线性效用八梯度格点、6个非线性效用格点、196,608个联合状态样本与9组Monte Carlo梯度检查全部通过；最大score、线性和非线性梯度误差分别5.46e−12、3.12e−12、2.87e−9。科学2.98756秒，RSS96,595,968B，实际512MiB地址空间和180/181秒CPU、200秒外层限制，warnings/failures为0。原6个科学文件13,314,913B及manifest、preflight和监督回执已按原SHA保存入本次Git提交，没有重新采样。

这是冻结系数随机算子的下游接口及有限数值/统计验证；不是媒体训练收益、严格积分/F64包围或全模型全局最优。早前八参数joint VJP的原件现也已按原SHA完整补交；二者仍是独立科学对象，不相互替代。[完整结果与边界](renewal/RESET_GAP_RESULTS_ZH.md) · [证明](renewal/RESET_GAP_TRAINING_ZH.md) · [原始数据](renewal/reset_gap_results/actual_v2/)

固定gap的原保存数组也完成独立long double重放（实际平台`nmant=63`）：6个manifest原件、8个源绑定、196,608个既有draw及9组梯度/协方差/SE/ESS全核；没有生产sampler/estimator导入或新抽样。独立score最大差8.2261e−15、梯度最大差3.9437e−15，原统计判据一致。这不增加Monte Carlo独立trial数，也不是严格概率界。[原独审源码与回执](renewal/reset_gap_results/audit/)

### 4.3 Fisher 扰动证书与有条件物理量化界

固定 gap 端点 law 已建立 Fisher/Hellinger/TV 路径扰动定理、时间尺度零方向，以及精确 drift 信息量 `I_mu,mu=t/sigma²`。原196,608条样本仅作一次描述性后处理，保存三组完整5×5经验矩阵、逐元素标准误及全部带符号特征值；没有把经验最大特征值当作统一上界，没有新增抽样或模型执行。

后续补充使用 Brownian 路径包络和精确 Fraction，在明确的紧凸物理域上得到 `B_K=136216256131/777924`。如果比较的两组五维物理参数及连线均在该域，每坐标误差至多 `2^-25`，则总变差有严格实数上界 `TV<=13942833/10^12=1.3942833e-5`。sqrt 上包络使用整数/有理数比较，未用浮点显示数冒充严格证书。

这关闭的是该紧域上的解析概率律敏感性上界。真实 encoder 的 feature 误差仍需经过参数 map 证明为五个物理坐标的误差；clipping、权重量化、F64/GPU/HIA 实现误差和语义 reward 范围尚无该合同，不能直接宣称端到端输出误差或质量保证。原主稿及未执行代数初稿也按原字节保留。[主推导与数据](neural/gap_law_fisher/) · [构造性统一包络](neural/gap_law_fisher/COMPACT_FISHER_ENVELOPE_ZH.md)

## 5. 当前继续推进的实验与真实模型接口

**实际四输出生成器修复（已完成）。** 六个base、三臂、18条实际轨迹已经完成，112个原科学成员正常COLLECTED并交付到Git，独立数值重放完成。实际train/select/IID/OOD为990101/990202/990303/990404，4096/1024/1024/1024请求；全部选择epoch20。标准请求 `ndu-generator-repair-20261214-v1` 沿原身份回收，未因传输失败重复科学执行。共同正确与OOD缺口见2.7节；下一方法改进不得事后更换本轮指标、阈值或选择规则。

**冻结reset law梯度（已完成，原件完整交付）。** 五物理参数count VJP的80格、800个90位差分已完整入仓。之后联合N,V风险的8参数VJP一次完成96个count reward/eta格、48个联合格、1,152个90位导数比较，最大误差7.644321094907586e-12；另有128个原漂移联合密度积分导数比较，最大误差2.0589945637361495e-8。真实CPU科学9.58684911893215秒，无新模型训练。四个raw文件及source preflight现已从原ROG路径完整只读取回，24块analysis绑定同一文件version，并核全部原SHA及Git对象后正常补交。没有重跑旧科学。[冻结协议](renewal/JOINT_VJP_PROTOCOL.md) · [当前交付范围](renewal/joint_vjp_results/README.md)

**最终才解码。** 原Kaggle lazy身份仍单独reconcile，未知身份不重复execute。代码/审计合同存在，仍不报GPU结果。[协议](neural/lazy_decoder/PROTOCOL.md)

**实际公开MUNI权重。** 原384个fixture游标测试与128次HIA准入仍作为历史基线。之后正常ROG下载公开固定revision的1,315,848,919字节checkpoint，完整SHA核对成功；两次有界下载失败及正常Range续传成功均保留，不把续传当新科学trial。CPU/mmap清点692个有限float32张量、328,901,888个元素；这里的文本adapter不等于完整Gemma基座。

实际预训练组件已执行四个冻结游标配置（三个encoder mean context下Euler25及image context下Heun7），251个选定张量、243,085,824参数全部严格绑定且前后不变；原上游与游标最终输出逐字节相同，各176次网络batch调用。164次HIA准入里82拒绝、82准入，拒绝前未执行对应网络。独立保存数组审计复核42个数组、82步轨迹和全部账本；首版审计对CFG无条件支路的context层重数写错，失败及依上游修正的成功均保留。

上述是真实预训练权重与数值执行，输入仍是合成feature，既没有自然媒体质量结论，也没有完整文本/音视频renderer或视频模块。下一步按官方精确CLIP ViT-L/14、原mean/std及自然图像输入设计最小feature reconstruction/retrieval合同；cache未确认时不推定存在或缺失，不以同宽encoder替代。新科学训练继续优先Colab/Kaggle。大checkpoint合同不支持时不改云32MiB限制。[真实backbone接口](real_backbone/)

**自然媒体独立审计准备（未执行质量重放）。** 2026-12-15接续时，独立NumPy指标与调用账本审计器已冻结，六组纯定义fixtures通过；没有读取自然输出或新增神经执行。既有CLIP续传作业1a2764ec7c9-10ced-1af13仍等待权威回执，MCP读取超时不能当作失败、缺失或已完成。候选runner的两项记录增强未应用；若旧作业已经执行，将保留其原结果并用独立证据核查，不为补flag重复forward。[恢复与审计合同](real_backbone/muni_natural_quality/audit/RECOVERY_CONTRACT.md)

**独立全产物审计driver（draft）。** 已冻结完整保存数组的非神经重放driver：先拒绝不完整manifest/result，再检查8图预处理、6组噪声及RNG终态、36plans、5baselines、120paired arrays、30summaries、执行账本和原权重hash。发布者独立核Git/SHA256并解析AST；尚缺权威`quality_metrics.py`字段映射、完整源身份及原科学回执，因此driver没有执行、没有宣称自然质量审计完成。候选runner v2仅保存在`audit/candidates/`，未替换ROG原runner。[准备状态](real_backbone/muni_natural_quality/audit/DRIVER_PREPARATION.md)

**可见目标的支配边界（数学结论）。** 在原始目标feature可直接作为合法输出、目标raw范数为正、实数质量分量单调且额外计算成本非负的条件下，identity return逐项支配自然feature自重建生成；正价格与正额外费用时严格占优。因此该pilot可检查预训练组件是否保留输入identity，不能证明正预算NDU生成最优。零范数按原协议记undefined/失败，F64近并列仍需独审；未用尚无的自然forward确认假设。[支配证明与任务设计边界](real_backbone/muni_natural_quality/audit/ACCESSIBLE_TARGET_DOMINANCE.md)

## 6. HIA 的实际位置

HIA已经在严格限定的整数/bool动作选择和查询预算核上完成直接机器码、真实native replay；其中四参数query guard取得限定Core/x86/ELF模型的全输入精化证明。该证明不自动升级另一个11参数signed selector，更不覆盖整个张量训练系统。

合理的近期接合是可复核状态/预算接口、合法动作筛选、固定点选择、未来经单独验证的CE/伴随/线性求解算子。当前发现接口能返回安装manifest，但本轮backend/language/validation详情读取超时；本次没有新增HIA编译或adoption。[本轮发现范围](neural/v2/runtime/hia_current_discovery_scope.json)

HIA是否能带来端到端优势仍须由相应tensor/GPU、内存、数值、反向及计时证据说明。语言不能补足丢失的语义信息，也不能将有条件有限最优解变成未知大模型的全局训练算法。

## 7. 距离原目标仍开放的验收

| Blocker | 当前状态 | 继续关闭所需证据 |
|---|---|---|
| 原始输入→充分任务状态 | 解析字典约99%；raw/z探针已实跑与独立复算，latent读出及OOD明显不足 | 真实输入的条件信息保留、概率校准与持出决策质量 |
| 多输出共同语义 | 三臂初始全参数训练后Hepta IID共同正确8.203125%、ordinary8.072917%；全部OOD仍0 | 共同正确、时序/实体一致性及独立真实媒体评价 |
| 递归价值计算 | 已闭合本有限H2参考及固定T修正 | 未知/学习转移下的误差与部署代价 |
| NDU→真实权重更新 | 全16,792参数VJP及36个有限端点更新通过；仍仅已开32请求 | 新数据上完整固定目标训练、持出语义与OOD改进 |
| 动态控制净收益 | v2 IID改善；OOD、普适优势开放 | 独立训练seed与任务，STOP及强fixed同报，完整费用 |
| 执行优化 | critic代数折叠已实测；lazy待结果 | 同输出/同轨迹、各策略共同优化、同步耗时/显存 |
| 全预算最优性 | 已清点完整动作范围；旧协议明确H2 | 更大范围的准确参照或可验证误差界，计入求解成本 |
| reset随机过程与均值状态 | 冻结count五物理VJP已入仓、联合八参数VJP已实算；固定gap联合score/采样/下游梯度已实际验证并完整入仓，Core桥给出条件 | 自适应/双障碍/相关噪声的完整分布与梯度，训练收益 |
| Hepta特异优势 | 未建立 | 强普通core、相同参数/资源与多任务消融 |
| HIA全模型训练/推理 | 原生核已接入真实MUNI预训练feature组件准入；tensor/完整媒体开放 | 对应真实算子与模型的编译、数值、反向和执行收益 |
| 云任务生命周期 | 大部分实际结果已收回；个别reconciliation/cleanup开放 | 原身份正常inspect/collect/release或权威retirement证据 |

原combined-v2的32MiB归档失败已保留，后续transport replay完整回收且身份不算新试验；原身份被权威inspect标记retired/remote-absent。recursive/specialization原身份在16:56:18 UTC经正常inspect取得assignment_count=0、RETIRED_REMOTE_ABSENT证据，历史输出保留，没有远端修改，也没有冒称此前release callback成功。Colab正常evaluate重新显示三个候选ready且assignment为0；Kaggle lazy未知身份仍单独保留，不得重放。

当前推进顺序由这些证据决定：先把语义生成、真实参数导数和可执行费用打通，再扩大任务/时域；不以长时间空跑、更多同分布噪声或不断换代理分数来宣称接近基础模型。


## 发布状态

恢复时独立读回的完整研究头为7926896ab2d42d2070abda1d01a15ce7090387d6（第二十四批），[PR 8570](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8570)保持draft。本次第二十五批以该提交为父，使用正常fast-forward及expected-head核验发布已冻结joint/Core小文件，原149个文件保持。第一轮大包push失败与后续成功入ref分别记账，不重写历史，不重跑科学。

第二十五批的确切文件范围和未交付原件见 [出版收据](neural/v2/runtime/receipts/batch25_partial_publication.json)。原始1.55MB联合逐格分析、summary、partial、manifest与preflight仍在ROG待恢复读取；本次不冒称已完整入仓。研究继续推进，没有改写主线或合并未经验证的结论。

随后第二十六批只追加自然媒体独立审计的准备源码、定义fixture收据与恢复合同；这不构成自然媒体科学完成。原joint五项交付缺口和本轮格式门仍按上述状态保留，待原ROG身份与原件恢复。

第二十七批补入固定主线b71增量审计、Actions短数学后备的只读调查、自然feature支配论证、未应用的runner候选v2及未执行的全产物审计driver草稿。没有创建或dispatch Actions工作流；本地执行面恢复后继续原短参考路线，投影CPU语义预检的短CI仍仅为准备选项。ROG host_health仍返回MCP timeout，原joint五项原件与格式门仍开放。

第二十八批完整保全固定gap v2原始结果、源码/证明/协议、监督/preflight及未执行v1源码lineage；本次通过Git API逐原件字节构造对象，原3个NPZ未重采样。此包与早前仍待ROG补交的joint八参数结果明确分开。

第二十九批追加固定gap保存draw的独审原件，并将已审定的投影干预源与CPU工程合同收回研究分支。可执行workflow只存在于明确的专用无PR分支；研究分支不新增该workflow。CPU目标run身份保持唯一，结果尚未取得，不以queued冒充执行。

第三十批保存 Fisher 主推导、全部描述性矩阵与精确有理数包络、源绑定及旧版 lineage。CPU 工程预检唯一 run `49482031585` 在 2026-12-15 07:07 UTC 仍为 queued，未观察到执行或结果，没有自动重试。H 同一只读原件读取操作的精确请求重试返回 MCP Internal error，未取得 operation_id；旧 ROG 科学和自然质量状态仍未知。本批没有新科学调度，原 joint 原件与当前 `just fmt` 门仍待恢复。Torch 接口尚在静态准备，未混入既有冻结 CPU workflow。

第三十一批闭合早前八参数 joint VJP 的五项原件交付缺口：1,553,572B analysis、summary、partial、manifest与原7源preflight均已按未修改字节入ref。恢复接续再次权威核验原job succeeded/exit0/durable；传输短断没有触发科学重跑。此前部分交付README保留原版，当前README逐件给出完整原hash。原 `just fmt` 门、投影T4资源准入、自然CLIP身份与其他云生命周期仍按各自实际证据推进。

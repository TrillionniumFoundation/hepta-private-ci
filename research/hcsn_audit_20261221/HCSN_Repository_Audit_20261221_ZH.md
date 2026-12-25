# hepta-private-ci 全仓清单与 HCSN 专项审计

审计提交：`95db28a351a65fe6b274d38c3eac8ad2213c71f8`。
树：`a40e2a5c6200c82e91ccd985dbeeac0b879f7eb4`。
日期：2026-12-21，America/New_York。

## 主要结论

仓库已有多条 HCSN、原金融模型、原生推理、训练导出及冻结特征权重编辑路径。当前主要缺口是：R22 金融价值通道排除阈值邻域；HCSNQ001 缺少落库的原生参数切线；R19 活动分支梯度未通过全部差分门；历史依赖清理使现行复现指令失败；HCSNQ001 与真正产品消费者仍分离。

本轮新增隔离入口，实际修复两类历史复现。原科学失败、源码冻结及阈值均保留。复现修复不等于模型质量、未知规律泛化、全域梯度或全模态训练目标闭合。

## 1. 完整结构覆盖

读取根树及全部 23 个根子树；每个子树均 `truncated=false`。完整 JSON 清单含每条路径、blob SHA、类型及长度。

| 项目 | 数量 |
|---|---:|
| tracked blobs | 13,870 |
| 文件字节总和 | 197,564,620 |
| Rust 文件 | 6,925 |
| Python 文件 | 792 |
| Markdown 文件 | 772 |
| JSON 文件 | 1,571 |
| HIA 文件 | 9 |
| Cargo workspace members | 190 |
| 有 Cargo.toml 的 hepta-* crate | 49 |
| Git 子模块 | 0 |

主要目录 blobs：codex-rs 10,417；research 1,241；qualification 689；tools 489；docs 244；scripts 191；.github 159；sdk 118；apps 93；experiments 37；qa 31。

这是完整清单与 HCSN 专项语义审查，**没有声称逐行审阅全部 13,870 个文件或执行全部 190-member Rust 测试**。语义审查覆盖模型接口、训练导出、数值核、梯度、编辑与复现依赖。密码算法攻击或数学难度研究不在范围内。

`docs/STATUS.md` 明确是静态 registry 基线，动态运行及发布事实依赖外部精确回执。因此 N0/L0 等静态标签不能用于否认后续已有源码或实验。

## 2. 两条模型不可混称

### HCSNQ001

`codex-rs/hepta-neuron/src/hcsn_qvi.rs` 是 166 参数、8 cells 的完整概率律模型。每 cell 有 40 active、8 refractory-age 及独立 escape 账。边界范围 [-0.45,-0.05]，MU=-0.5、SIGMA=0.25、R=0.5、RESET=0.2、TAU=0.1、DT=0.0125、RELAXATION=1.5。

所有 cells 读取旧边界，仅传边界跨层通信。Call/Risk 从完整 active+age 分布计算。Active 使用显式 Euler 漂移扩散和相对漂移 MU−velocity；释放质量沉积到**新边界坐标**下的 B3 核。FIFO、首达通量、重复事件期望、escape 保留不同含义。源码明确 research-only CPU inference。

它不是每条随机脉冲路径的闭式精确传播，也不是瞬时标量危险率模型。

### HCSNPD01 / PEN

`codex-rs/hepta-neuron/src/hcsn_pen_phase.rs` 为 24 cells、8 个原始 PenDigits 坐标点、双查表通道及十分类读出。当 `free >= 0.5` 时解析求击中时刻，再推进 reset 后剩余时间。源码仍含阈值分支；连续输出不能自动证明全参数方向光滑。

`codex-rs/hepta-agentd/src/hcsn_pen_model.rs` 有 PEN 的实际 owner/artifact/Replay 消费者。对 Agentd/Automation/Learning Artifact 的定向检索没有发现 HCSNQ001 消费者；QVI fixtures README 也明确不包括独立 Agentd consumer、Memory Replay grants 或 worker binding。不能把 PEN 的产品集成资格转借给 QVI。

## 3. 训练与导出证据

`codex-rs/hepta-neuron/fixtures/hcsn_qvi/README.md`、`TRAINED_EXPORT.json` 及 `tests/hcsn_qvi_trained_predictions.rs` 保存实际 Colab 训练 checkpoint 的导出身份。

| 项目 | 保留结果 |
|---|---:|
| raw 开发准确数 | 1135/1495，75.91973244% |
| anchored-folded 开发准确数 | 1357/1495，90.76923077% |
| 每模型参数 | 166 |
| folding 代数最大差 | 7.105427357601002e-15 |
| official_test_used | false |

这是 development 数据。导出元数据的 `training_executed=false` 指导出程序未训练，不能误读为历史未训练。原生测试保存 FP32 Torch 对 FP64 Rust 的允差与 argmax 检查；本专项没有再次执行 Rust 测试，也不把测试源码等同运行回执。

## 4. 原金融模型已实现到哪里

R20 的 `tools/hcsn/native_financial_r20_20261101` 从 sigma/liquidity/maturity 构造 H-X 静态边界及 40 状态有限核。历史记录的 8 角点、64 参数样本、129 CDF 点及 7 负例通过；对独立 80 位边界参照最大差 2.8422e-14。此处引用保留报告，本轮没有重跑该 R20 实验。

R22 的 `tools/hcsn/full_parameters_r22_20261102/financial.rs` 已进一步实现九参数 forward dual，微分声明的 quadrature 及分段 reset map，并拒绝 reset interpolation knots。不能依据 R20 旧报告声称“目前只有三参数”。

`tools/hcsn/native_value_channels_r22_20261102/channels.rs` 返回 boundary、equity、F、G、debt，具备九金融参数加 log-distance 的十坐标 dual。积分消去部分可去奇点，CDF 采用 Linux/libm erfc profile。**输入 x=log(V/b) 仅接受 [0.005,0.6]，关键阈值邻域未覆盖。**

补近边界能力需要稳定重表达与独立误差核验；简单解除下界会暴露高阶小量相消。理论代理由同一 log-space ODE 及 E(0)=E′(0)=0 推导 expm1 Green 积分；实现必须仍对原金融来源核验，不能替换成普通 Black–Scholes 期权再声称复现原文。

## 5. 梯度的下一步

现存 HCSNQ001 落库模块只做前向推理。对同一离散律，p_next=P(v)p+a₀D(b_new) 的切线为 P dp+(∂P/∂v p)dv+da₀D+a₀D′db_new。必须同时包含相对漂移 MU−v 与 reset 新坐标的导数。B3 deposition 整体 C²，不能因为内部 floor 就把整体导数当零。固定 refractory 网格的 FIFO 可传播切线；学习 τ 或移动网格需要额外分析。这一路径由 root 实现，本报告不代替测试结论。

旧连续任务 `tools/hcsn/continuous_task_r19_20261101/tangent_solver.py` 仅给活动分支切线。原正式 156 条记录有 12 条动作切换失败；后续减小步长仍 155/156 未全过。需要方向导数或半光滑导数合同，不能改变阈值或删除失败来制造全域光滑结论。

## 6. 复现断裂与本轮真实修复

对当前 checkout 实际执行两个只读 import，continuous_task_r19.audit 缺少 continuous_task_r18，unknown_generator_r19.audit_reference 缺少 unknown_generator_r18。相关 63 个 Python 文件的 AST 审查发现 18 个缺失本仓绝对导入点，包含历史源码快照；不是 18 个独立现行产品 bug。native_kernel_r19.verify 另缺 addressed_decision_r15.law，并硬编码旧 /tmp rustc 路径。

对应 INPUT_IDENTITIES / DEPENDENCY_IDENTITIES / BASELINE_INPUTS 保留固定基线 `b25601c9bae257ffb651c8f9354fc380d8333f38` 及精确 blob。本轮新增 `tools/hcsn/reproduce_r19_20261221.py`、`REPRODUCE_R19_20261221.md`、`REPLAY_RESULTS_20261221.json`。从固定源 95db28a 及固定依赖 b25601c9 恢复到新外部目录，校验 blob/size/SHA 和 SOURCE_FREEZE；不移动分支、不修改旧文件、不覆盖既有结果。

| 本轮实际重放 | 真实结果 | 子命令 CPU | 子命令墙钟 |
|---|---|---:|---:|
| Continuous 正式差分 | 156 记录、1,919,112 标量；144 稳定、12 失败；最大差 0.010100183806748136；原 exit 1 | 94.625919s | 96.429977926s |
| Unknown transport 恢复 | 175 文件 | 2.586101s | 2.927154323s |
| Unknown 独立标量审计 | 22,528 owner 预测、656 边际、192 动作；最大差 3.3306690738754696e-16 | 5.325518s | 5.640134755s |
| Unknown 统计审计 | 16,384 校准预测、6,144 确认预测、136 统计 | 12.286145s | 12.694680739s |

Continuous runner 总墙钟 96.617648882s，setup 0.176848452s。Unknown 子命令 CPU 合计 20.197764s，runner 总墙钟 23.116689071s，setup 1.826087568s。使用 POSIX wait4 逐子进程统计，包含对应解释器启动。没有把旧 campaign 的 CPU 再相加，没有能源或 GPU 结论。

Continuous 的 `replay_completed=true` 与 `scientific_gate_passed=false` 同时成立；unknown 三个归档审计 exit0，但原 `unseen_family_gate=false` 保留。它们是确定性重放，新增训练和独立样本均为 false。完整原始回执及日志位于仓外 audit/r19_continuous_replay/output 和 audit/r19_unknown_replay/output。检查旧两个 component 的 git status 均为空。

## 7. 权重编辑与 HIA

`codex-rs/hepta-neuron/src/weight_edit.rs` 已有冻结特征 affine head 编辑：两次重正交 row-QR、最小 Frobenius 范数候选、decoder 语义匹配、冲突约束拒绝、rank/residual/trust-region 校验。只保持指定行；不证明域外行为，不学习任意 encoder，也不解决全网络信用分配。

当前 main 的 9 个 HIA 文件位于 2026-12-21 WSP research 子目录，涉及 word transform、有限算术和 selector。不能由文件数推出 HCSN 已整体 HIA 原生化；其他 HIA 分支与外部 runtime 必须独立核对。

## 8. 整理建议与证据入口

对 >1KB blob 按精确身份统计，HCSN 范围有 18 组重复内容，包含 .rs/.rs.txt、历史执行源、协议和发布快照。重复可能是证据保存，不应直接删除。先建立当前执行库、冻结研究及依赖、可重建 transport 和报告索引，再整理；本轮已观察到依赖删除破坏复现闭包。

全部审计源码绑定：https://github.com/TrillionniumFoundation/hepta-private-ci/tree/95db28a351a65fe6b274d38c3eac8ad2213c71f8 。关键路径均在前文逐项给出。动态更新后的 root 实现、提交和验证须另加新提交身份，不能归入本基准的既有能力。

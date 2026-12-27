# Hepta 全模态 NDU 输出组合：当前主干与研究链路审计

审计日期：2026-12-26。读取基线为
[`26eb2d635916be55600fdd1c47cc4d07d24e2805`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/26eb2d635916be55600fdd1c47cc4d07d24e2805)。
本文件记录该基线事实；本轮新增实现、执行与提交分别记录，不能倒写为基线已有的能力。

## 1. 结论与研究定位

把多模态输入编码成生成初态，再由全局 NDU 控制生成过程，与 Hepta 现有架构相容，值得继续实现。控制对象应是同一任务的多模态生成进度、计算分配、条件信息、合法停止及其联合质量。Merton 提供动态控制的组织方式；最优控制必须由实际生成动力学、递归效用和物理预算共同决定。

仓库已有多模态投影、共享 encoder owner、Neuron 状态机制、预算 owner、联合经验转移律、固定风险 entropic backup、完整候选表及小任务训练/推理结果。关键缺口集中在原语之间的实际生成接线、自然四模态 decoder、全模型训练和完整成本下的有效性。重复四原子机制实验或枚举固定 Q 表，不能独自关闭这些缺口。

已有研究已明确完整状态、HJB 条件、Merton 类比范围、联合律、root 效用聚合、参数梯度和有限样本误差。本轮应在这些结果之上增加可运行机制。来源：[现有理论](../../experiments/multimodal_output_portfolio/native_joint_20261223/THEORY_ZH.md)、[接线设计](../../experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

## 2. 全仓盘点范围

固定 HEAD 的 `git ls-tree -r --name-only` 覆盖全部 Git leaf paths，数量不依赖 sparse checkout。完整统计与被深读的源码身份见 [audit_inventory.json](audit_inventory.json)。

| 盘点项 | 当前数量 |
| --- | ---: |
| Git leaf paths | 20,586 |
| Cargo.toml | 239 |
| Rust 源文件 | 6,970 |
| Python 源文件 | 2,445 |
| `.hia` 文件 | 30 |
| `codex-rs/hepta-*` 顶层 crate | 49 |

| 根目录 | leaf paths |
| --- | ---: |
| `codex-rs` | 10,423 |
| `research` | 7,203 |
| `tools` | 1,193 |
| `qualification` | 683 |
| `docs` | 244 |
| `scripts` | 191 |
| `.github` | 159 |
| `sdk` | 118 |
| `apps` | 93 |
| `experiments` | 89 |
| 其余目录及根文件 | 190 |

所有路径均已盘点，语义深读集中于研究、encoder、Neuron、NDU、Bellman、生成预算与 Agentd 装配链。没有声称逐行证明全部文件、审完全部历史分支或执行整个 workspace。12/23 的 18,322 路径数属于另一提交。

`MODULES.json` 的 40 个逻辑模块均标记 `source_root_present=true`；`objective.compiler`、`cognitive.store` 两项标记 `production_implementation=true`，其余 38 项为 false。这是仓库注册状态，本次没有独立生产验收这些模块。生成的 `docs/STATUS.md` 保留 NDU D0、Neuron N0 等静态基线，开发指南明确 live facts 由当前证据决定。不能据此说“完全没有 NDU/Neuron 代码”，也不能因源码存在便称全模态模型完成。来源：[模块表](../../docs/modules/MODULES.json)、[静态状态](../../docs/STATUS.md)、[开发指南](../../docs/DEVELOPMENT.md)。

## 3. 相关实现与实际能力

下列源码均在 `codex-rs/`；blob 身份与固定 URL 见 inventory。

| 环节 | 已读来源 | 基线能力 | 对原目标的剩余距离 |
| --- | --- | --- | --- |
| 模态输入 | `hepta-neuron/src/multimodal_stem.rs` | Q24 affine projector、模态 ID、缺失槽及 mask、参数/数值边界 | 输入已是特征；需实际自然媒体 encoder adapter 和状态充分性检查 |
| 共享 encoder | `hepta-neuron/src/shared_encoder.rs` | 一次 driver forward 向多个 cell 共享不可变特征 | concrete driver 由调用方提供，接口不等于生产模型装配 |
| 神经机制 | `hepta-neuron/src/sparse.rs`、`population_v2.rs`、`EXECUTION.md` | 有界时序递推、top-k、侧向抑制、homeostasis、局部 eligibility | eligibility 不是一般参数梯度；需任务学习、校准和长期效果 |
| 连续时间 | `hepta-neuron/src/continuous_time.rs`、`hcsn_qvi.rs`、`hcsn_pen_phase.rs` | 时间单位、interval 与状态提交接口，另有研究数值核 | `continuous_time.rs` 是 interval planning；reset/first-passage 还需控制边界与事件梯度 |
| NDU | `hepta-ndu/src/lib.rs`、`recursive.rs`、`covariance.rs` | 确定性偏好/递归效用、可行性、协方差回归及 shadow profile | 一般随机递归偏好和自然四模态联合训练未自动解决 |
| 联合动力学 | `hepta-bellman-operator/src/joint_world_model.rs` | outcome/后继联合配对、计数与来源；未知 state/action 拒绝 | 无连续状态泛化，不自动推断 duration/innovation/reset；经验支持不是总体支持 |
| 风险 backup | `hepta-bellman-operator/src/joint_entropic.rs` | 固定正 eta、冻结 continuation、稳定 F64、tilted weights、缺值/数值失败拒绝 | 限定 entropic profile，不是一般 NDU 求解器或总体最优性证明 |
| 全动作表 | `hepta-bellman-operator/src/joint_action_table.rs` | 1..64 唯一动作，整表结构工作量预检，失败无部分表 | work units 不是全部 CPU/latency/MAC，多次调用不自动累计 |
| 生成反馈 | `hepta-ndu/src/feedback_generation.rs`、`modality_portfolio.rs` | 外部 Q 表、物理预算扣费、等待实际 refinement/输出确认 | 不求 Bellman 值，不执行 decoder；基线 MP1 private module 与联合估值未接线 |
| 产品入口 | `hepta-agentd/src/config.rs`、`main.rs` | runner/provider 接口和 ObjectiveStart 源码路由 | 普通 config provider=None，main 仅装可选 runner；持久恢复与真实产品 E2E 仍有缺口 |

### 3.1 NDU 与生成状态

规范的 forward `P` 是偏好状态，backward `U` 是递归效用，`Y_T` 是独立终端 outcome。新生成状态应组成 `S=(X,H,P,B,cache,prefix,progress,...)`，不能只将生成 latent 改名为 P。规范明确 `Z Sigma = B`；仅在条件增量协方差为 `dt I` 时才是 `Z=B/dt`。Z 是噪声敏感度，参数梯度需另行推导。来源：[NDU 实施规范](../../docs/learning/NDU_FBSDE_SPEC.md)。

### 3.2 MP1 的预算与接线

基线 MP1 总预算351232 MAC，初始化3584，四路 decoder 合计330240，每次 refinement 8704，最多两次，满足 `3584+330240+2*8704=351232`。每次 refinement 前保留四路 decoder 的预算；选定后进入 pending，实际执行确认后才能继续。

完整表为 Emit 加 text/audio/image/video 四种 Refine。不合法项的零是协议占位，“合法但模型缺支持”不能填零。`q_digest` 存在于配置，基线 CHOOSE 没有自动核对 Q 表与 joint model、冻结 target、objective 和完整状态的语义对应。joint latent digest 仅覆盖四个 latent，完整控制状态还含预算、counts、phase 与模型/目标版本。

接线顺序应为：当前完整 snapshot → 验证模型/目标/状态映射 → 枚举 owner 的合法动作 → 同一联合模型和 target 估值全部合法 Refine → 核实 Emit 终端来源 → 整轮预算/取消检查 → 一次 choose → 实际执行 → 回填实际 successor。验证失败必须在扣费前；预测后继不能充当执行确认。来源：[MP1](../../codex-rs/hepta-ndu/src/modality_portfolio.rs)、[接线约束](../../experiments/multimodal_output_portfolio/native_joint_20261223/INTEGRATION_ZH.md)。

模态顺序须按名称转换：E64 为 text/image/audio/video，MP1 为 text/audio/image/video，generation rollout 位掩码为 text=1、image=2、audio=4、video=8。以第二槽代替名称会将 image/audio 接反。

### 3.3 Agentd 产品入口

基线 `config.rs` 初始化 runner/provider 都为 None，提供分别安装的方法；`main.rs` 安装可选 runner 后没有安装 provider。实施图还列出 Decision/Outcome 追加恢复、真实 App Server lost-ack/重启/撤销竞争等 E2E 缺口。来源：[固定 main.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/main.rs)、[固定 config.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/26eb2d635916be55600fdd1c47cc4d07d24e2805/codex-rs/hepta-agentd/src/config.rs)、[实施图](../../docs/modules/intelligence.control/IMPLEMENTATION_MAP.json)。研究 executable 成功只支持其实际覆盖的路径。

## 4. 已有实验应继续复用

研究快照为 [`7d005e3801343c6b154477c6ffb9909d0a495109`](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223)。下列数值来自本轮读取的公开实验记录，本审计没有重新执行这些训练或重新检查全部原归档。

| 既有实验 | 已发布观察 | 支持范围 |
| --- | --- | --- |
| joint-digit continuation | 3个冻结模型、3823未用官方图像、22938实际路径；期望净效用差+0.007130631457，图像行配对95%区间[0.006478274156,0.007825992985] | 同一小任务、固定模型和费用下的反馈控制收益 |
| 实际抽样 | 旧360图像 sampled 差−0.0005070371；新确认均值差+0.003511636，部分 seed/指标仍为负 | 期望改善不等于每次生成改善 |
| 初值/phase/双头训练 | 可训练 phase 联合质量0.561040633，固定 phase 0.559345059，直接 MLP 0.562329516 | encoder/状态/两头可联合更新；平均仍低于直接 MLP |
| 匹配性能 | prepared NumPy 0.266878 ms/路径、HIA 0.289448、静态 T 0.249592；HIA choice 比 NumPy 慢8.4572% | 控制核能执行；量化/调用开销使整体加速尚不成立 |
| 自然 E64 | 16 context、64实际 encoder forward、16×4×768 bank 的公开汇总 | 四模态 encoder 研究进展；该项未完成训练或证明 NDU 收益 |

来源：[continuation README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/README.md)、[结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/7d005e3801343c6b154477c6ffb9909d0a495109/research/ndu_continuation_20261223/RESULTS_ZH.md)、[主干 E64 范围](../../experiments/multimodal_output_portfolio/native_joint_20261223/SCOPE.json)。

自然输入目录较早 README 仍称 P16/E64 未执行，后续汇总已记录完成，应按具体执行回执及身份读取进度。公开汇总也不能代替本轮尚未取得的私有原媒体/bank。主干另有335872个训练计数数据集、57098240个采样 transition，均来自同一四原子合成问题，不能视为自然多模态训练量。来源：[机制实验](../../experiments/multimodal_output_portfolio/native_joint_20261223/README_ZH.md)。

## 5. 剩余 blocker 与可验收出口

以下是固定基线缺口，新增工作只关闭实际验证过的子项。

| 优先级 | blocker | 可验收出口 |
| --- | --- | --- |
| P0 | 联合估值到生成 owner | 同状态/目标/模型的完整合法表；成本单次扣费；实际 successor；缺支持/错绑定/取消不改变 session；真实轨迹测试 |
| P0 | 状态表示与模型支持 | mask/progress/prefix/预算/版本的明确编码；独立检查遗漏历史的预测能力；支持不足时保留不确定性 |
| P0 | Emit 与预算的真实语义 | decoder终端值来源、必需输出集合、可执行reserve；完整controller/encoder/decoder/传输/失败成本 |
| P1 | 自然 bank 到初值 | 核验E64原件；可训练adapter；held-out实际输出、缺失/退化输入实验 |
| P1 | 自然四模态 decoder | 同任务四路可交付输出、语义一致性、最低质量、diversity与成本；类别head不能代替媒体生成 |
| P1 | 递归估值总体可靠性 | 联合律校准、尾部敏感度、多步误差；自适应采样/停止的同时覆盖方法 |
| P1 | 全模型NDU训练 | encoder/动力学/decoder梯度、改变转移律的项、停止/reset估计、冻结运行版本、独立验证 |
| P1 | 强基线下有效性 | validation选定最强固定schedule、risk-neutral、direct MLP、固定/可训练phase、同类生成模型；等总预算、保留负结果 |
| P2 | HIA全模型后端 | 当前target实际浮点/tensor/device/autodiff与整体计时；控制核与全模型分别验收 |
| P2 | Agentd生产装配 | provider/评价/state owner、持久恢复、物理App Server E2E、未来独立窗口、canary/回滚 |

实施顺序应先闭合实际生成 feedback loop，再接自然四模态和联合训练：先复用 owner/Bellman，随后复用已训练小生成器，继而接已有自然 bank 和 decoder，最后做全模型 NDU 学习与跨任务/产品验证。每阶段需要独立结果出口，运行时长不能代替它们。

## 6. 更新规则

本文件与 inventory 固定基线事实和已注明的历史证据，不修改能力 ladder、旧实验数值、原 checkpoint 或生产配置。后续工作应记录实现、实际命令、通过/失败结果及未完成出口；新增接线进展单独说明，避免将历史原语重复计数。

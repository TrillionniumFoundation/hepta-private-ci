# Hepta Cell 系统与 RSI：源码审计、研究与实现

## 当前阅读入口

[七族研究与实际交付总报告](SEVEN_FAMILY_RESEARCH_AND_DELIVERY_ZH.md) 回答三个问题：
Cell 架构支持递归改进的条件、干细胞与七个功能族如何划分，以及现有 framework
需要保留和重构的边界。报告逐族关联固定源码、实际执行、原始论文与下一项验收。

当前工程结论是：保留已有类型、所有权、持久事实、状态与代际基础，补齐真实
学习和后继采用的连接。共同 stem 应是生命周期和更新契约，数值 profile 可以
异构。七族是工程职责分工；当前实现尚未建立一般 RSI 或全面超越现有 agent。

## 生产实现与实际验证

| 增量 | 已完成的行为 | 固定证据入口 |
| --- | --- | --- |
| Objective 材料交接 | 认证并持久读回的原件传给 provider；原 profile/context/envelope 在调用前严格对应 | [production_objective_handoff](production_objective_handoff/)；指定 Agentd 279/279 |
| 指定模型代际消费 | PredictBound 比较实际 resident 的完整 pin；身份不符后旧句柄不能重新使用 | [production_cell_identity](production_cell_identity/)；280/280，另一次同 case 定向观察 |
| 不可变 head 参数候选 | typed 坐标、精确 Q32→Q24、基摘要/下一代/范围检查，实际 evaluate 消费 | [cell_head_materializer](cell_head_materializer/MATERIALIZER_REVIEW_ZH.md)；两 crate 503/503 |
| canonical head 解码 | 严格外部摘要与 wire 边界，回到原构造器；解码结果实际 evaluate，旧代 batch 被拒绝 | [cell_head_codec](cell_head_codec/)；修正轮 510/510，207 个结构畸形输入零分配探针 |
| 两代 head 数值分析 | 保留真实双方身份，返回全盒精确行端点、参数差界与输出范围合取；实际解码候选被分析 | [cell_head_numeric_analysis_v1](cell_head_numeric_analysis_v1/HEAD_NUMERIC_REVIEW_ZH.md)；两 crate 517/517 |
| 统计驱动坐标候选 | 原始有序行→精确 Gram/RHS→整数最优步→物化/解码；真实 evaluate 保留损失上升与不变结果 | [cell_head_coordinate_learning_v1](cell_head_coordinate_learning_v1/HEAD_COORDINATE_REVIEW_ZH.md)；两 crate 524/524 |
| 无候选训练流程 | 保留原模型仍经过独立评价、选择和下一次使用；冻结规则与预算在实时/恢复时检查 | [retained_training_v1](retained_training_v1/README_ZH.md)；195 通过、2 个原 worker 跳过，其父测试通过 |
| 归档读取快照 | 对外部摘要验证过的同一份 bytes 做 ZIP 校验和提取；确定性路径替换回归从失败到通过 | [archive_snapshot_v1](archive_snapshot_v1/README_ZH.md)；修复后4/4，原失败完整保留 |
| 精确拼写证据边界 | 固定原件逐字校验后才排除；普通新正文继续扫描，12 个边界测试通过 | [codespell_evidence_boundary_v1](codespell_evidence_boundary_v1/README_ZH.md)；全树与至 5bf 增量检查通过 |
| 格式识别 | JSON 证据不再送入 Starlark formatter；错误 Starlark 继续失败 | [format_json_evidence_v1](format_json_evidence_v1/README_ZH.md) |
| Windows checkout | 在 checkout 前启用 Git 长路径，并显式使用 runner.temp 工作目录 | [windows_checkout_longpaths](windows_checkout_longpaths/) |

这些 Rust 计数来自不同固定阶段，不相加为最终树的独有覆盖数。实际测试源码、
原日志、首次失败及规定 fix/fmt 后的差异分别保存。单 head 升到 g+1 仍拒绝 g
代共享特征批次；完整 bundle 采用和普通请求接线是后续的真实集成边界。

## HIA 与数值研究

| 对象 | 实际结果及适用范围 | 入口 |
| --- | --- | --- |
| 有界原生图 | 本地/Colab 各 32 图，跨环境轨迹逐字一致；同轨迹幅度界有完整前提 | [native_graph_integration](native_graph_integration/README.md) |
| 持久 phase 与 session | 检查点、恢复、分叉、受管卸载和并发关闭；v2 的新本地进程结果单列 | [native_stem_lifecycle_v2](native_stem_lifecycle_v2/) |
| 投影编辑及切换 | 原生投影、生命周期与真实不收缩反例；共同幅度界不冒充闭环增量收缩 | [native_plasticity_integration](native_plasticity_integration/)、[projected_switching_integration](projected_switching_integration/) |
| b/ready 商见证 | 四项限定 HIA claims、两次 Colab 资格和最终受管 session；官方制品大小指标仍 unchanged | [native_bready_integration](native_bready_integration/README_ZH.md) |
| 多层扰动 | 从实际 ODE 到不同输入下的完整 residual/head 条件误差界；独立审阅和一次精确有理检查 | [multilayer_perturbation_v1](multilayer_perturbation_v1/README_ZH.md) |
| 新有限轨迹与局部区间 | 新 Colab 保存 200 个参数、128 次 native 调用；独立向外区间验证通过 48 项包络及 8 项严格分类间隔 | [原轨迹](native_multilayer_trace_v1/README_ZH.md)、[数值合同与图](numerical_contract_v1/README_ZH.md) |
| head 参数差解析界 | 完整 signed Q24 输入盒的精确行端点及差界；实际输出还须两代 head 全域成功与身份/语义前提 | [cell_head_uniform_bounds_v1](cell_head_uniform_bounds_v1/THEOREM_ZH.md) |
| HCSN Pen Phase | 一状态基底严格归约；完整相位有零初态八步阈值敏感性反例，已独立数学审阅 | [基底与相位](hcsn_pen_phase_reduction_v1/THEOREM_ZH.md)、[掠过阈值](hcsn_pen_phase_reduction_v1/GRAZING_STABILITY_ZH.md) |
| 配对风险 | 恢复原方法，新有限整数枚举与稀有转移解析收紧；覆盖通过与正收益分开 | [paired v2](paired_encoder_risk_bridge_v1/independent_finite_verification_v2/README_ZH.md)、[paired rare](paired_rare_transition_verification_v1/README_ZH.md) |

host 系数、量化、商提议、张量编排与学习并未因局部 HIA 核通过而全部成为原生。
数值执行、形式推导、有限概率检查、任务改进和采用权分别有自己的证据。

## 并发主线研究的当前结论

[0994 增量审阅](NDU_CALLS4_IMPLICIT_AND_COMPUTE_INCREMENT_ZH.md) 已核对新 Calls4 的
TAIL 提交后恢复、隐式 NDU 的一阶梯度参考及计算成本推导。
[27 基线审阅](NDU_RARE_TRANSITION_AND_BASELINE_SETUP_INCREMENT_ZH.md) 保留完整 setup
计价后的负结果：NDU 对 26 个对照赢 23、输 3。条件性 416,211 工作单位门是
明确的优化目标，尚非已实现节省。新 Calls4 的 TAIL 覆盖不改写旧 H36 的状态。

[32d2a1fe 增量审阅](upstream_run_cpu_review_32d2a1fe/REVIEW_ZH.md) 已整合 CPU
异常路径的原始日志、结果及 SUMMARY 保留修复。17 项原故障夹具通过；这次整合
核对 26 个文件与 12 个输入 tree，没有重新运行科学入口。

[036e737c 增量审阅](upstream_main_036e_review/REVIEW_ZH.md) 已整合真实图像/语音内容图的隐式 NDU 梯度资格及两份条件配置理论。175 个新增文件逐项核对字节与 Git 身份；原科学执行为 28 次 forward、0 次参数更新，没有因本次整合重跑。

## 审计范围与历史记录

[当前源码矩阵](CURRENT_SOURCE_AUDIT_ZH.md) 说明固定来源与实际精读范围。
全仓路径/对象清点和全文检索不等于每个历史文件或全部分支均已逐行审阅。
本目录保留原始阶段身份；历史测试不改标为当前新执行。

先前长版 README 已由此索引替换，原完整文字仍可在
[固定历史版本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b9a30f3dc038aefcd845c997dde8fd1054387/research/cell_system_review_20261229/README.md)
读取。原源码、数据、失败记录和执行证据均保留。
全局研发计划继续归 `docs/DEVELOPMENT.md`；本审计目录不另建 runtime owner
或第二套采用账本。

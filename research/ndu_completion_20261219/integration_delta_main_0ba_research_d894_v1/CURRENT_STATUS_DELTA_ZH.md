## 固定 main 0ba77fe / research d894c038 集成差量

比较固定为 main `0ba77fe1205dcee1074c200341fbf7996fa9bb68` 与 research `d894c038cc23d6c2f4d846d7ba745d019aafa8fd`，不是移动分支“最新状态”的持续断言。详见本批 `INTEGRATION_DELTA_ZH.md`、`FILE_COVERAGE.json` 与 `TREE_DELTA.json`。

- **主链已有与未合流分开。** 两树完整 Neuron/Intuition/learning-artifacts/runtime crate 库存逐项相等；main 已有共享 encoder、Cell bridge、两动作反馈 owner、四模态 MP1。research 另有完整有限 generation DP / execution、shared-encoder completion、Cell generation adapter、Native 每步 numeric provider 与完整 continuation opt-in，main 缺这些正常路径。main 则新增 joint_world_model / joint_entropic / joint_action_table，research 缺这些；合流须保留两边已有代码。
- **三个旧修复仍是 main 集成差量。** research 已将私有原 NDU evaluated/rejected receipt 一次消费绑定到 intuition 选择，已在 singleton/only-abstain 前验证 scalarization，已将其他驻留模型计入 worker peak/RAM 门。不要再写成 research 当前漏洞，也不要重造同一补丁。
- **真实 caller 仍有具体缺边。** research CLI 调默认 `run_generation` / exact 入口；库 `with_provider` / `with_continuation` 尚未由默认 CLI 构造真实 producer。完整 g/c 必须首动作前同 scope 提供，当前单步 head/JSON mask 不能替代完整未来模型。main 的 native_joint/INTEGRATION 文档也明确联合估值→原 MP1 的 state/action/Emit/成本适配尚未实现。
- **40 项实际已分三 H 覆盖 6+1+33。** v16 六 profile + 单独 C01 hostdeps probe + remaining33（audio23/memory3/negative-borrow3/runtime4）；原 v16 失败保留，`single_run40_passed=false`。remaining33 全部通过、7 owner closed、0 Cargo/C01 重放/模型 decoder。Native35 与 GoldenRust2 在该固定时点仍 pending。Golden14 实际 `47243e67fead546d4c6d45d42969f2fe485a8807` 与 worker40 是不同范围。
- **音频资格不等于正常分支集成。** 两个正常 codex-rs 树均没有隔离 overlay 名下的 `audio_owner_*` / `audio_text_completion*` 模块；audio23 实际通过只能归于原固定隔离构建。不能据此宣称正常 main/research 四模态部署完成。
- **目标不混同。** 生产 NDU 是已给贡献/资源的 Q32 评价、feasibility/Pareto/可选 scalarization；确定性 recursive、有限图 entropic DP、main 一步 joint CE 与 digits eta=5/320leaf 训练各有独立合同。保存表/LP 或 HIA primitive 结果不等于生产通用递归学习/整模型 HIA/真实媒体完成。
- **本批覆盖边界。** 57 blob / 1,161,538 B 首末完整核同；39 件全文语义阅读 + 3 Root review JSON 全读，其他指定函数/章节/差分或仅取回另列。五相关递归子树库存非截断，不声称全仓语义读完。零 H、host、Cargo、训练、模型、ref 操作。共享前缀九候选包继续冻结且未由本批执行。

原实际证据的固定正常路径为 `research/ndu_completion_20261219/generation_worker_observed_path_20261222/` 下 `revision_16/actual_v1/ROOT_REVIEW.json`、`borrow_hostdeps_probe_v1/actual_v1/ROOT_REVIEW.json`、`remaining33_v1/actual_v1/ROOT_REVIEW.json`。本批全文阅读这些 Root 记录，未重取其全部大原件；不把汇总阅读称为重新执行或独立完整回放。

下一最小动作是按当前父精准合流已有三修复及 generation/Native 的必要依赖，再把一个真实 Cell/encoder/完整 continuation producer 装配到原 opt-in；联合 Bellman 的 MP1 适配另按原文档实施。所有实际编译/推理和正常 ref 发布仍由 Root 完成。

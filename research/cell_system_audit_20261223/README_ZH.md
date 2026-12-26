# Cell 系统全仓审计与持续实现：2026-12-23

综合结论、七谱系进展、条件性推导、负结果和逐阶段证据见 [AUDIT_ZH.md](AUDIT_ZH.md)。本次第七版前研究证据已推至2c6c4172，产品候选到d4ea41d2；main最近核对为8ff72549。代码和证据分别位于[PR #8792](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8792)与[PR #8781](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8781)，不把候选写成main默认启用。

全仓结构清单覆盖初始主线18,174路径，深入审阅七谱系/HIA/owner/学习采用等关键链，不能据此宣称逐行读完5,878个历史heads。原始版本关系见[SOURCE_PUBLICATION.json](SOURCE_PUBLICATION.json)。

## 架构判断

采用共同执行stem、四种内核家族、七个功能谱系和动态实例数量。stem统一身份、参数/状态ABI、消息、预算、因果读集与恢复；语义小头、时序状态、持久记忆和确定性服务保留各自计算语义。PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN是功能责任，不要求七个大模型或七个进程。

保留已有owner、journal、readback和App Server主干，针对异构状态、真实消费和下一代采用改造。[CELL_STEM_AND_LOCALITY_ZH.md](CELL_STEM_AND_LOCALITY_ZH.md)给出局部传播轮数、异步事件依赖及共享参数读集条件。生物命名、执行时长和测试数量不能替代独立任务收益。

## 最新完成切片

| 入口 | 已实际验证 | 当前范围 |
|---|---|---|
| [composite_readset_v1](composite_readset_v1/)、[composite_currentness_v1](composite_currentness_v1/) | Sparse/MEM原提交、完整读集、评分前后当前性；真实native与冷恢复 | 同一CJ04 owner连续macro-step正在单独验证 |
| [moment_horizon_hia_consumer_v1](moment_horizon_hia_consumer_v1/) | 53 f0/40 VM，公开slot/acquire/invoke/release与过期边界 | 默认生产部署另验 |
| [cj05_split_install_v3](cj05_split_install_v3/) | 状态宽度10的parent安装两个宽度5的children；13定向、386全套 | 定向为子集；默认Agentd采用和结构收益未完成 |
| [r1_parameter_reader_v5](r1_parameter_reader_v5/) | CURRENT三manifest、完整head和原owner核对；386与310两片全套 | 原失败与最终格式差分保留 |
| [learn_a1_reader555b_v1](learn_a1_reader555b_v1/) | 106 native：38接受/68零写拒绝；52实际Reader；完整1,285成员 | bias机制改善label1、恶化label0，未运行正式数据 |
| [learn_baselines_v2](learn_baselines_v2/) | 34项人工资格 | 原AD/BVLS/双侧等公式与冻结强基线 |
| [learn_cost_ledger_v1](learn_cost_ledger_v1/)、[learn_chain_ledger_v1](learn_chain_ledger_v1/) | 成本31、采用链38各自通过 | 完整outer producer与56单元协调仍待A4 |
| [learn_har_official_preparation_v2](learn_har_official_preparation_v2/) | 官方ZIP61,005,872B；原curator一次成功；1,243去重窗口 | 原ZIP和prepared21文件留ROG；元数据完整发布；0模型评价 |
| [windows_writer_handle_v7](windows_writer_handle_v7/) | 47定向；另792全套/3跳过；10 test-only文件 | 保留原OS33与观察器失败，0fmt后重测 |
| [v8_default_sandbox_v1](v8_default_sandbox_v1/) | 默认sandbox修复d4ea41d2；6原测试+scoped fix+fmt通过 | 原404与旧CI断言失败完整保留，新head CI独立观察 |

A2 V7实际编译成功，但资格在已核32次Reader后因单窗原10秒预算不符停止，另有1次未知上界；V8修复子截止贯穿请求/授权/原件核对，正在执行新版本。CJ04 V5在保留两次准备失败后，实际补齐Git对象并核11,137文件/36候选/95保护输入，普通资格正在执行。以上进行中阶段不借用旧通过数。

## 正式学习协议

七方法×八seed×两代，固定49参数head的24个Q/K，更新25个VL/bias。T1/T2/G2/V1/V2/E为256/256/256/135/151/445，G2重用训练窗口；1,243是去重数量，受试者相关性仍须处理。归一化只用T1，E已由curator准备，尚未被学习器评价。

每代一个候选，按严格Brier改善与BA约束决定采用；第二代从实际采用物加载。56单元共112个代际闭合后唯一开放E，实际评价初始与两代采用物。未知调用保留，完整活动工作含装配、检查、日志、失败和最终输出；共享科学成本固定按1/56分摊，工程准备单列。A4完整执行器尚在补齐，没有正式HAR收益或RSI结果。

## 理论、原生资格与原始负结果

- [learning_credit](learning_credit/)：完整/对角eligibility、Q24 native、有限编辑、缓存和固定离散邻域；保留零trace盲点。
- [asynchronous_stability](asynchronous_stability/)：共同度量、异步延迟与切换驻留的条件性界，不能从单cell稳定推出整图稳定。
- [matched_training_v1](matched_training_v1/)、[scale_mixture_v1](scale_mixture_v1/)：同训练信息下早期优势反转；更复杂belief没有普遍改善控制。
- [finite_future_v1](finite_future_v1/)、[moment_future_v1](moment_future_v1/)、[unnormalized_moment_v1](unnormalized_moment_v1/)：可见历史策略、每标签矩和非归一化质量递推的限定精确结果。
- [model_error_bounds_v1](model_error_bounds_v1/)、[discounted_tail_v1](discounted_tail_v1/)、[hold_policy_tail_v1](hold_policy_tail_v1/)、[hold_residual_budget_v1](hold_residual_budget_v1/)：误差/尾界与预算准入；高折扣未决、预算拒绝和非最优epsilon例保留。
- [pred_causal_stability_v1](pred_causal_stability_v1/)：cutoff/horizon/可用时间定义，Sparse confidence不等于未来预测。
- [validation](validation/)、[main_delta_8ff_v1](main_delta_8ff_v1/)、[current_head_cli_797_v2](current_head_cli_797_v2/)：各自固定基线的产品、主线增量和CLI资格。
- [ci_native_b862_shard2_v1](ci_native_b862_shard2_v1/)、[ci_head_b862_v1](ci_head_b862_v1/)：旧head完整CI失败原件，不能拿来代表新head结果。

真正RSI的下一层比较是改进器I_g是否在相同target/数据/完整预算下，比冻结I_0、标准再训练与强archive/search更能产生改进。外部审计者本次编写补丁不能登记成Hepta自主递归自改进。

# Vertical 有效配置修复与拒绝回归
状态：未编译/测试的单 Rust 候选；ROOT 唯一应用与工程触发。

## 已观察的失败
- 原 run50466428852/job155717516002/event67e13bb020d20175f796afa5e7bdf8af41a12e16，产品source e096905059ce961ff6c96b56d84f7b17aefd5a56。
- 原ZIP 5,783,903 B，SHA256 0afa38d9ddaf3801f3e26c5190de63cfdebfc7fec994a71fb11af2331707aa66；1436成员/24,031,522展开B。
- CLI build exit0，1304.8412346839905s；whole test exit100，1350.7713186740875s，不是timeout。fix/fmt为not_started。
- JUnit687例：685成功、2失败、XML skipped0；nextest另报7 skipped，不称其已执行。
- 两失败均 vertical_tests.rs:68:23 Ndu(IncompleteScalarization)：vertical_facade_selects_only_a_legal_objective_action_without_authority 与 vertical_receipt_is_stable_under_canonical_input_reordering。两例原nextest各重试一次仍失败。
- 原gate仍失败；本候选和数据接收不改变旧结果。

## 根因与边界
- 当前vertical.rs eb89f2f5324d861b7bab680c4c99b03a370402e6逐项原值传递Objective soft weight，没有自动归一。
- Objective admission 427e6c01db0629c2b1609509bfca972ec6470f4c约束单项[0,ONE]及来源区间，并原值保留baseline。单阶段合法不自动满足NDU组合约束。
- scoring.rs 0d7be0b8a5731013cbe8bc0265889e652e35f2fd要求完整唯一轴集、各权重[0,ONE]、Q32精确和=ONE；evaluator12cb16fb406350fc9a91024855d170af7dcd690e在任意frontier分支前校验。
- 原成功fixture只有quality.ratio一轴，权重却为1/2。生产拒绝正确；不能因唯一Pareto赢家跳过配置校验。

## 唯一修改
- 路径codex-rs/hepta-intelligence/src/vertical_tests.rs；fresh04fd2c68972da9cec219cc1550e74120877c0f91前像1bc3d8b8bb9dedde1ab1fbc3af5d29cd70c9c1b9，与实际ZIP原像同。
- 一行baseline_weight改FixedQ32::ONE。原七个测试的正文/断言保留。
- 新叶vertical_rejects_incomplete_scalarization_before_unique_pareto_recommendation。
- 新叶通过真实public facade验证有效配置的UniqueParetoRecommendation；再对ZERO和1/2分别重算profile digest/ObjectiveAdmissionContext、真实admit_and_compile，并更新context的objective digest。
- 两负例必须精确返回ReadOnlyVerticalError::Ndu(NduError::IncompleteScalarization)，不允许被旧digest错误遮蔽。
- +31/−1，仅测试；无生产逻辑/Cargo/限额变更，无自动归一、默认权重或删除scalarization。新源531行，未formatter/AST/执行。

## 后续工程与另一个精确映射
- 原helper/RUN要求classname=native_terminal_capture_durable_history，实际XML为codex-hepta-agentd::native_terminal_capture_durable_history；唯一cold_history_preserves_outcome_ack_without_claiming_relation_admission已成功。
- 实际exit100先于retain_junit，映射缺口不是本次失败原因，但下一门必须使用完整精确classname，不能后缀放宽。
- ROOT给真实修复后source/tree/base，再固定whole四crate门；保全旧required语义，另列两失败叶、新拒绝叶和SharedFeature三新叶。新whole数量未知。
- 保原CLI/短独占TMPDIR、90/79分钟、4500s共用命令窗及原命令/采集边界；不重放旧事件。
- 原7 skipped与未来跳过量分别保留；postprocessed_content_tested=false。
- 本包没有H、tree/commit/ref，编译与回归是否通过只能由新正常工程回执判断。

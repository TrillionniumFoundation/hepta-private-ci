# Vertical 单轴权重 fixture：独立窄审

结论：候选 d5dd7470e3689bf252775fcb36abf93d73ae3e9e（531 行 / 21,270 B；SHA256 5462a9788a69cb17f6dcd290a560ea4d1466fe22034a32f6dabec5b605edfa91）未发现本范围静态阻断。它修正有效 fixture，并保留生产对无效 scalarization 的拒绝；没有编译/运行结论。

## 固定原件与阅读范围

- 完整包 bb6379429d9fdfd0f1d4ef2f283023da549c4696；合同5d8efa8aa804d16dedf0bfb0f243ea9b94bc6425；精确差分4605eb60d26d131669538501173378d88631a0b3；patch f74247a38f04751cb33d4f5511dd085203c4b69a。
- 本轮正常 fetch_file 从04fd2c68972da9cec219cc1550e74120877c0f91重新取得前像1bc3d8b8bb9dedde1ab1fbc3af5d29cd70c9c1b9，全字与原e096读取同。完整531行新测试、合同和两个差分载体已读。
- 实读vertical eb89f2f的对应消费段；完整170行scoring0d7be0b8a5731013cbe8bc0265889e652e35f2fd；evaluator12cb16fb入口84–95。
- Objective admission427e6c01的权重映射/范围/profile摘要段及正常取得compiler24c56904504effc64cc7964149a3a845ec83217c的241–249/400–424，核零权重也能通过单阶段合法范围并进入NDU。没有冒称其全部1657/468行全文语义重审。

## 因果与回归

1. public vertical 先要求compiled soft维度及方向与UtilityProfile一致，随后原值传递preference.weight。NDU校验覆盖完整唯一轴集、每项[ZERO,ONE]和精确总和ONE，而且在唯一Pareto/abstain等分支前运行。
2. 原唯一quality轴的baseline为1/2；这是配置不完整，生产拒绝正确。候选只把成功fixture该值改ONE，不新增归一、默认权重或绕过门。
3. 新叶先经真实public facade确认有效配置为UniqueParetoRecommendation，再分别设ZERO及1/2。这两数都在Objective单项允许域，且source允许区间[0,ONE]未变。
4. 每个负例重新计算ObjectiveAdmissionContext.selected_profile_digest，实际admit_and_compile，再更新context.objective_digest；因此精确Ndu(IncompleteScalarization)断言不会被陈旧profile/semantic digest错误冒充。
5. 新叶保留相同snapshot/read evidence/合法candidate和authority路径。没有模型、外部工具或新依赖；只是已有fixture的真实端到端消费回归。
6. 一处替换加一个append正向等于后像、反向恢复前像。原七个测试的完整正文均原字保留；新增一叶，+31/-1，仅一个测试文件，生产源码零变化。

## 验收边界

作者报告原CI687=685通过/2失败、另7skip；本轮没有重新收取或解析该ZIP，不把作者历史数字称为本次独立运行。旧gate失败、fix/fmt未启的历史不由此候选改写。
新工程门应固定ROOT实际应用后的source，保原两失败叶并新增拒绝叶；原historical integration classname的精确映射修复属于工程门另审范围。

独立12项纯文本/身份检查相符，所有输出Git原字回读。0 AST/import/编译/测试/H/ref；实际是否通过只由后续正常工程回执决定。

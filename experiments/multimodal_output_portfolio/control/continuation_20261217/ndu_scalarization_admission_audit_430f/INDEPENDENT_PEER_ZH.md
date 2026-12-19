# Scalarization 配置提前准入：独立静态复核

状态：PASS_STATIC_IN_REVIEWED_SCOPE；没有 AST、编译、测试、运行、H、tree/commit/ref 操作。
本审查限定无效配置被漏检这一实现缺口，不重审全部 NDU evaluator，也不证明新效用或收益。

## 1. 精确对象与实际阅读

固定候选：
- scoring.rs：0d7be0b8a5731013cbe8bc0265889e652e35f2fd。
- evaluator.rs：12cb16fb406350fc9a91024855d170af7dcd690e。
- owner.rs：1796ecb3ab677f69d9e1cfaa2917b290fd24a7aa。
- evaluator_tests.rs：192a5947d33ec4d3eb618aa3471a2a72120df3c9。
- owner_tests.rs：8d676c8f96d9b90c271b0aa3a5fdf5742f32ce72。
- 完整五文件差分：cf9b1219cda3d3f0cf09c1ef046eeec516251c96。

独立从 Git 取五候选全文与原 scoring f47a251bdfc46bf2294bc18049c73b322f47808c。
实际审读：完整差分 215 行、候选 scoring 170 行；evaluator 的入口/三个分支/两种 profile digest/维度与重复轴校验；
owner 的 open/production_policy_digest/错误转换；新增两测试全部及所用已有类型、helper、fixture 入口。
其余大型文件仅取得原文，不把取得全文等同于逐行数学/权限全审。

## 2. 因果与兼容性

原候选选择存在 abstain-only、唯一 Pareto、多候选 scalarized 三条分支。
新入口在 profile 已验证后，对每个 Some(scalarization) 调用同一 validated_scalarization_weights，
因此不再由是否需要 scalarized 比较决定配置是否有效；None 仍保留原语义。
该 helper 克隆并规范排序 weights，拒绝 duplicate、维数/轴集合缺失、越出 [0,1] 和精确和非 ONE；
checked_add 失败仍为原 Arithmetic。有效配置的 Q32 运算、方向、tie 和候选排序不变。
score_frontier 继续调用同一 helper，保持独立调用时原检查，不借新入口绕过检查。

production_policy_digest 先对 utility/evaluation 进行既有规范校验，再检查给定 scalarization。
owner::open 的 store open 位于该 digest 之后，因此错误配置不创建新的 projection store。
有效 profile 的摘要 framing、字段顺序和 canonical scalarization digest 算法未改。
canonical_scalarization_digest 仍只排序和拒绝 duplicate，无法单独证明 utility 轴、范围、和一；
修订注释准确说明这一区别，不把 digest 当注册或授权。

这种调整有意加强无效输入拒绝，并改变“同时有坏 scalarization 与坏 envelope”时错误优先级。
它不保证全部既有无效输入得到旧错误，也不新增 FinalUseAuthority、选择权或生产 adoption。

## 3. 测试与尚未观测部分

新增 evaluator 测试给八类错误，分别通过 abstain-only、唯一支配、真实 tradeoff 三种输入；
预期 duplicate/InvalidWeight/IncompleteScalarization 对应实际检查次序，共 24 次调用。
新增 owner 测试调用真实 NduAuthenticatedOwnerV1::open，要求 empty weights 返回原 NduError，
并检查新临时目录仍为空；它不是 caller 自报的 owner 验证。
静态 Rust 可见性为 pub(crate)，相互模块引用沿已有 normalize_axis_values 关系，未见类型或所有权阻断。
没有在本审查中运行上述测试、rustfmt 或全 workspace；编译/实际失败原件仍须由 ROOT 的正常工程门给出。

结论：在上述精确范围内未发现需阻断的源码问题。保留旧有效输入的数值/摘要/authority 语义，
把错误配置验证从结果分支提前到配置准入；不将该修复表述为 canonical NDU 理论改变或新科学收益。

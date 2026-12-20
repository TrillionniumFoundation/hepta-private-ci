# F25-01：四类组件的 SharedImmutable 契约补全（静态候选）

## 结论与范围

本提案在既有 `CellBundleInheritanceV1::validate` 中增加两次现有 `validate_shared_mode` 调用：分别检查 cell adapter 与 head 的兄弟组件 digest。原实现已对 base 与 organ adapter 做同样检查，却没有将另外两个同类型模式字段接入这条规则。这里修复普通类型契约的一致性；没有运行项目、测试或任何远端操作，没有改动固定快照、生产副本或 Git ref。

固定基准为 `9b849ab60cb26677831b3fcac409317093e9585e`。源码身份和完整候选身份见 PREIMAGE_POSTIMAGE.json。Batch25 已经 ROOT 独立接收：固定树 1243 条、dd25 显式同 blob 覆盖 1245 条；本提案不增加全仓阅读计数。原 Batch25 交付及其历史措辞保持原字节。

## 精确依据

原 `codex-rs/hepta-types/src/cell_split.rs` 第 23–39 行定义同一四值 `CellBundleModeV1`；第 174–192 行把它用于四类组件。公开 `CellSplitV1::validate_plan` 第 431 行进入 inheritance 校验；最终 `validate` 第 446 行先调用 validate_plan。第 637–669 行已经验证 child 集合、顺序和非零 digest；第 670–681 行只检查 base 与 organ adapter；第 686–700 行现有 helper 对 SharedImmutable 检查全体 digest 相同，对另三种模式直接成功。

原测试 fixture 的 base/organ 两类均相同，cell/head 两类按 child index 不同，且后两类模式为 CloneMutable（`cell_split_tests.rs` 第 54–64、89–95 行）。原 shared-components 测试第 238–251 行只覆盖 base 不同的校验和数据分区唯一性。新增测试采用这些正常类型配置验证契约，不涉及网络、攻击或漏洞复现。

## 最小改动

生产文件仅增加 12 行，以相同 iterator/helper 分别传入 `cell_adapter_mode` / `cell_adapter_digest` / `"cell adapter"` 和 `head_mode` / `head_digest` / `"head"`。原顺序和其他校验不改，未重构 helper。候选共 866 行；原文件 854 行。

测试文件增加 5 个测试、89 行：

1. 四类全部选择 SharedImmutable 且各自兄弟 digest 相同，公开 plan 和完整 validate 均应成功。
2. cell adapter 选择 SharedImmutable 时，fixture 中不同兄弟 digest 应返回对应组件的既有错误。
3. head 的相同契约检查。
4. organ adapter 的既有规则回归，补足原 fixture 对这一组件的独立拒绝断言。
5. CloneMutable、Reset、Distill 保留 cell/head 不同 digest，plan 和完整 validate 均应成功。

已有 base 校验、child 集合、代际、路由、receipt 与 state mapping 测试全部保持。新增测试均走公开 validate_plan 和 validate 入口，未仅复刻 helper 内部布尔逻辑。所有测试为待运行源码，没有测试成功回执。

## 兼容前提与边界

这项选择把同一 SharedImmutable 枚举在四个组件上的含义保持一致。它只证明同一 split 内对应兄弟 digest 相等；没有父组件独立 digest 输入，因此没有声称证明与父参数相同，也没有证明 tensor 文件存在、数值内容正确、已经安装到模型，或任何训练更新实际发生。

如果产品明确禁止 cell/head 使用 SharedImmutable，应另做显式模式拒绝并给出兼容决策；当前类型接口没有该限制，复用现有规则是较小且一致的补全。旧版本可能已经持久化此前会接受、而新校验会拒绝的不一致共享记录。ROOT 合并前应评估已持久化契约的正常兼容路径；不能重写旧证据、自动替换 digest 或放宽历史/当前 owner 边界来消除失败。这里没有添加自动迁移。

有效已有记录的编码、枚举 tag、字段、digest 算法和内容构造没有变化。依赖、Cargo.toml、Cargo.lock、MODULE.bazel.lock 的预期 delta 全为空；若整合时额外变动依赖，必须另遵守 AGENTS 的 just bazel-lock-update 要求。本候选未包含任何依赖变动。

## 验证与交接

PATCH.diff 由原 UTF-8 文本与 proposed 下两个完整文件生成；静态元数据检查只确认字节、差分范围和新增测试数量，不执行 Rust 或解析 AST。ROOT 是唯一生产整合、实际 gate 和 ref writer。候选在当前分支使用前必须校验两个 preimage，不能假定其他分支与 9b849 相同。精确待运行 gate 和验收条件见 VALIDATION_PLAN_ZH.md。

本结论不补足数值 head 的实际加载或共享模型训练闭环；它只使 typed split 的声明和校验规则一致。

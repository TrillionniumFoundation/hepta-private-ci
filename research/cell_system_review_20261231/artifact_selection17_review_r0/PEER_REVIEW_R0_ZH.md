# Artifact-bound selection R0：独立源码审阅

## 结论与范围

已完整读取四个候选源、两份完整父像、19,078 字节补丁和范围说明。候选胶囊 108,949 字节，SHA256 `15f62b0864ee474c1fc7f39daa2e37aa639a2f2b156ea2d5ef4b9f863c924a7b`，基线 `dcf5832b31b24b0d8463a5d5b29901f5515d0f44`。

在私有 artifact plan 与原不透明 selection 的绑定范围，未发现必须先改的生产语义问题。独立核对四个候选的完整长度和 SHA256、两份父像的 Git 全文读回；去除新增 module/reexport 后，两份既有生产父文件逐字回到原内容。没有改变通用 prepare/admit 行为。

本次 Rust、fmt、Clippy、五项测试、模型、native、真实评估、业务采用均为 0；没有修改候选或 ref。

## 完整绑定链

ProductArtifactEvaluationPlanV1 的 product/candidate/baseline 字段私有，公开读取只给不可变引用或 Copy identity。原构造器从有界完整 payload 计算 digest 和 encoded_size，按固定 candidate/baseline 角色顺序把 payload digest、长度、generation、runtime、adapter semantics 放入 policy-artifact estimand。该摘要继续进入原 product estimand、cross-fold v2 plan，再由 v3 metric-role digest 包装保留。因此新 bridge 的 frozen-plan digest 相等检查确实覆盖 runtime、adapter、长度和双模型顺序。

新 bridge 同时对齐 SystemLongitudinal、frozen-plan/objective/dataset、candidate/predecessor/no-change baseline 角色、两个 generation 和三个 payload digest。返回值保留两个完整 ProductArtifactIdentityV1，原 receipt/selection digest 不重写。

新类型字段私有，无 Deserialize 或公开任意字段构造。它要求原 VerifiedSelfEvolutionSelectionV1 和私有 product artifact plan；公开 receipt/摘要不能代替。该值可 Clone，准确性质是可重核的绑定结果，不是单次 effect capability，也不凭自身完成持久采用。

## 原 trust 与时间

入口首先调用原 selection.revalidate_current；输出保留显式重核方法。原实现比对 supplied verifier 的完整 trust digest，拒绝 now 早于原 admitted_at，并对 retained selector 与 generator/evaluator/observer 做原角色分离。原 helper 核证据的签发/到期、撤销时间、principal 和 controller 独立性。

SelfEvolutionSelectionClockV1 是同一 host Unix 样本的单位投影，不是新 issuer。它不证明样本新鲜，也不强制所有 getter 自动重核；实际消费者必须使用原 live trust 和新 host sample。它只继承原 admitted_at 下界，不是持久单调 Cell 时钟域，不能提供 Gaussian 冷重启的观察间隔或替代 clock-domain/source-fence 证明。

原 artifact registry/current-use/load/task-owner 仍是后继路径；本片不创建它们，也不把成功解释成模型执行或效果许可。

## 五项 authored 测试

测试通过真实 private artifact-plan 构造器建立双 payload 计划，四个 fixture keys 走原 verifier，selector 对完整选择 payload 签名，再走原 admit。五项覆盖精确绑定保留、已签名但不同内容/代数/角色拒绝、runtime/adapter/顺序变更拒绝、原有效期和 admitted_at 下界，以及 Qualification 不能提升为 SystemLongitudinal。

PreparedSelfEvolutionSelectionV1 在测试模块内合成，含空 snapshot_ids/windows。没有调用原 longitudinal prepare、消耗真实 holdout、验证真实 dataset ledger 或执行政策；独立 fixture keys 也不代表独立机构。范围文档已如实说明。五项仍未执行。

## 模块与后继门

artifact_binding 是 selection 的私有子模块，tests 位于其 cfg(test) 子模块；原 helper 的 pub(super) 位于共同 selection 祖先，未见私有访问越界。原 Cargo 已含 ed25519-dalek 与 pretty_assertions dev-dependency，无新增锁变化。

仍须仓内 fmt、scoped fix/Clippy、库编译和新五项及原 selector 回归。未来 Gaussian changed/fresh-task 消费者须明确要求本类型，并完成自己的 current-use、真实时间、实际 payload 和 committed checkpoint 核验。原 generic entrypoint 保留是兼容性边界，不能称所有旧调用自动获得新 join。

## 固定源码索引

- 新生产模块：`7636957c18baeaf622b696f119bbd4f97bd7bba3`，4,360 字节；新测试：`ff86c8f94504a1c44bd8132bb34f5752574ba28d`，12,472 字节。
- 候选 lib：`10f89321b0c8bb88829c4ca3f4c80799422ea73e`；候选 selection：`7be93a3991ea3ac2a89e0e2b587086862643b1c0`。
- 完整父像 lib：`fea17ead84b9445f1289de31f3e7e471065ca2e7`；selection：`3f1d0bc8b50fb18a39f09a55db303a3c2b56e45b`。
- 原 artifact_product_runner：`6dc9fe64b5d76c262cc7d56299238f7d7e1b4406`；product_runner：`dcdf44b10897ae0f35a77ba8e7185f1c896d13d8`。
- 原 closure：`b36246205a833f33ac3dc8a2276d210391a78438`；metric_roles：`06eaddfeee7e46dd4e983a0d37cbf469e43c76b5`。
- 原 clock：`97fe48f0e2246f0ed94df28ffc7d49b647b37c58`；selection tests：`6ad39ab03729be2066811ea999e4940430305e68`。
- 原 Learning Ledger signed_evidence：`a21e4dee1cba0f47fd9394a9c13aba75b76353be`。
- 原 crate Cargo：`c9096b1f1c77b27b7b94d7be86e4679212960295`；workspace Cargo：`6c995a6197032575551e2941ae4427999cdb6240`；Clippy config：`f16a05180ad8d17b97f449f0a9d204071f951bfe`。

Must-fix 清单：所审 join 范围为空。保留实际 Rust 资格、真实 longitudinal/holdout 执行来源、未来加载/current-use/task-owner，以及 Gaussian 权威/clock/native 采用链等未闭合项。

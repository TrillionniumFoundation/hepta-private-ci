# Dataset currentness：独立源码与恢复路径审阅

结论：PASS_STATIC_WITH_ENGINEERING_EXECUTION_PENDING。
在原 LedgerWriter 单 owner 与既有 durable/witness 合同下，本补丁未发现剩余静态阻断。
它补的是当前 dataset 使用前的独立确认门；没有执行测试、故障注入或恢复实验。

## 本次绑定与实读范围

- production.rs：d3e1c333a252a995b65872be90696882e92a6dd0，前像 9b45e099134fb06df367fd13eac87f06f26f4980。
- 私有 currentness：e1bbff7d2fa60751dfe32ae3f13d928dd5168778，全文 23 行。
- production_tests.rs：db28d50203f71b04f0a4c7e9e6fcbdad8c59a175，前像 db99394dce5e97d1e229b0824374ecc9e083a407。
- 新恢复测试：50278ad12ddfa5b403e54b344ea6e36acbdb8cc4，全文 201 行。
- 合同：82a7cd491d3d09c4b476875190773cddf6824539，全文 60 行。
- 清单：078afaf5eb3da96bfe36691f5cf53c71b24b2c24；完整差分：7557be543dc80a7fca2fe0ce2f8adae39f2154ee。

独立读取旧生产源码的模块/字段、构造器、freeze/revalidate/materialize、commit 与 validate_witness_state 全控制流。
独立读取原测试的实际 Fixture、durable 创建、sign、activated_trust、decision、outcome 与相关调用签名。
未把上述相关范围说成这次重新全文审完 1,258 行生产文件或整个仓库。
另从固定研究前像 d790c921820f2159f2a92381e8def1abbab408ef 实取 Cargo.toml：
ffa6b061fda885aabe867895814c98ff1b3f4092，原 dev-dependency 已含 pretty_assertions，没有新增依赖。

## 逐字与准入控制流

四份 Rust 实际字节、SHA256、行数与清单一致；新增合计 234 行，删除 0 行。
独立删除生产文件的模块声明、三行说明和两处门调用，逐字恢复原 9b45 前像；
删除测试文件的三行模块接线，逐字恢复原 db993 前像。
这也确认 constructor、commit、原公开接口与原错误枚举未被旁改。

新子模块可见性为私有，关联方法 pub(super) 仅供原 production 父模块调用；
它合法访问父 LedgerWriter 的私有 backend/witness，并复用原 validate_witness_state。
原检查保留 sequence、chain、segment、sealed 一致性，返回 backend/witness 原错误。
新增条件是 lag 必须等于 0；支持恢复的 lag 1 仅在这两个当前 dataset 入口被拒绝。
不写 witness、不追加、截断或自动确认，也不创设新的 public capability。

freeze 首先检查确认状态，然后仍执行原实际 Evaluator 签名验证与从 owner snapshot 推导 dataset。
revalidate 首先检查确认状态，然后仍验证 receipt 和当前 active-record projection。
materialize 保留原 4,096 记录上界，再经 revalidate，因此获得同一门；其上界拒绝仍可先返回。
未确认 frontier 的错误优先于后续 receipt/signature 错误是明确且已写入合同的行为变化。

## 恢复可达性与测试实质

原 constructor 接受恰一条合法尾差，为原 authenticated append 精确重试保留入口；
它没有调用新 dataset 门，因此本补丁没有阻断这条恢复路径。
原 commit 对 lag 1 要求完全相同最后事件、幂等 disposition 与精确 predecessor；
随后原 witness.advance 才使确认到达 ledger 当前 frontier，失败继续保留 IndeterminateAfterLedgerCommit。
snapshot/records 诊断路径未加新门，恢复时可读取历史实际状态。

两个新测试用原 Generator/Observer/Evaluator 的 Ed25519 签名 fixture 和实际 durable 构造器。
恢复器复制成功源的实际事件字节，仅将独立 witness 留在末事件之前；没有编造成功 receipt。
第一项同时检查三入口拒绝、ledger/witness 未改变、精确认证重试的完整幂等回执、
无重复追加、witness 与成功源相等、重建 dataset 与原件相等以及 materialized records。
第二项加入真实 signed correction，确认等待解除后，旧 dataset 仍被原 active-source 检查拒绝。
这是对新门与旧恢复语义的针对性回归候选，不是仅比较两个写死常量。
字段移动、借用和父子模块访问在所读源码中相容；实际编译与正常全 crate 测试仍未执行。

## 结论边界

本门不将历史 receipt 改写，不把当前 revalidate 升级为原 freeze Evaluator 签名重新认证。
它也不声称防御独立外部写者并发篡改文件，或提供跨调用不可变存储 lease；
这些仍取决于原 owner/durable 合同，不能由一次 frontier 检查替代。
当前 frontier 存在任意未确认尾事件时，较早 dataset 也被拒绝，这是候选明示的较强准入语义。
两测试通过尚未被观察；正常工程门还需记录实际源码、完整测试与 fix/fmt 前后身份。

本次仅 Git 原文读取、字符串逆差、hash 与本文保全。
没有 AST/import/编译、测试、H、科学运行或 Git tree/commit/ref 操作。

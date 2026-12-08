# L3c：完整新语义来源与封闭研究 Generator（PRETEST）

本阶段新增独立的 `learned-software-research-semantic-source.v1` 二进制域。它完整保存预冻计划、真实签名前特征入点原件、完整 features、实际 ModelUse/原 source session 正文、原 numerical report 和唯一原 selection；每个名字及正文都有独立长度前缀，明确上限1MiB，超出即拒绝，不截断为 hash 替代原件。

Decision 私有构造直接使用实际 selection 的 action/μ，保存 `[left,right,abstain]` 完整集合和 `.75/.25/0` 质量。支持摘要绑定完整新 semantic source 与规则。原生 `decision_signing_payload_v2` 自身正规化 candidate 顺序；新代码复用该规则，不重现此前将原顺序与 sorted ledger 顺序直接比较的问题。

独立 `FileReadoutResearchGeneratorV1` 使用实际 namespace Generator custody，并固定完整 expected Decision。调用者不能给它另一份 payload、selected action 或概率。签名返回后所有归档/当前错误仍带原签名返回，不自动重签。新增实际 key/ledger 机制测试源码验证 create-only 归档冲突后原签名可由实际 verifier 核验、零 ledger append，以及更改 action/μ 被拒绝；人工身份只用于机制测试。

当前签名 API 明确叫 `capture_unadmitted`：它只证明实际 Generator 对精确内容的原签名，尚未执行完整 live-source 准入或 native append。下一阶段必须在真实 source/ModelUse/cut 门下准入并保留原 append/ACK，然后另立 FinalUse。它不复用旧 fixed-left、旧 `.5/.5/0` producer、旧 qualified SelectedPolicy，不能把这个未准入签名当已闭合 A。

PRETEST：尚未编译、测试、格式化；0 真实任务、0 抽样、0 模型或梯度调用。原固定 profile 与任何旧结果不变。

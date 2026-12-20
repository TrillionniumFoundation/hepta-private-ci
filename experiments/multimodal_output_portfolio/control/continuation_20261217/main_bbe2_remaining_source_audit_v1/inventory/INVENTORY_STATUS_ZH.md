# 固定 bbe2 全树元数据及剩余语义范围

固定仓库 TrillionniumFoundation/hepta-private-ci，commit `bbe2f802c42748a3fbc53ad04937058f0dc459d9`，tree `620a80deab45f92a0787461bcfd299b4ef337e26`。本包是接续审阅开始时的清点快照，不把后续读过的源倒填到旧94件账。

## 已闭合的目录清点

正常 Git shallow root 加23个完整 recursive 顶层子树恢复了14,275条entry：12,604个文件、1,671个目录、0 gitlink。每个子树响应均为 truncated=false。独立纯元数据程序按 Git tree 排序和编码重算根及全部子树，共1,672个SHA1全同；原94件覆盖账的 path/blob/bytes 也全部匹配。SHA这里只用于原字身份检查，不是密码分析。

旧94件仍是明确的全文语义范围。其外12,510个文件仅是“未在这份账认领全文”；不表示无人读过，也不表示其中全是自研实现。全树另分2,373 vendor/external、27路径明标generated、1,027数据/fixture/保存输出、42归档源/引用副本，其余文档/config/未分类逐文件列在INVENTORY。inline tests、自动生成但路径未标记的内容可能仍需正文校正，因此4,261 implementation_candidate不是已认证的作者数。

49个Hepta crate共有1,785个文件，账内尚未全文认领818个实现候选、590个测试源码及24个示例。与当前NDU—Neuron—训练/推理主线最接近的16个目录如下，合323个实现、279个测试、9个示例。

| 目录 | 待全文实现 | 待全文测试 | 待全文示例 |
|---|---:|---:|---:|
| codex-rs/hepta-ndu | 0 | 0 | 0 |
| codex-rs/hepta-neuron | 37 | 51 | 4 |
| codex-rs/hepta-agentd | 78 | 81 | 1 |
| codex-rs/hepta-intelligence | 19 | 19 | 1 |
| codex-rs/hepta-infer-core | 15 | 10 | 0 |
| codex-rs/hepta-infer-worker-host | 23 | 15 | 0 |
| codex-rs/hepta-inferd | 1 | 2 | 0 |
| codex-rs/hepta-plasticity | 18 | 5 | 0 |
| codex-rs/hepta-bellman-operator | 10 | 7 | 0 |
| codex-rs/hepta-learning-artifacts | 37 | 26 | 0 |
| codex-rs/hepta-learning-ledger | 25 | 18 | 1 |
| codex-rs/hepta-context-compiler | 8 | 6 | 0 |
| codex-rs/hepta-intuition | 8 | 4 | 1 |
| codex-rs/hepta-compiled-use | 2 | 1 | 1 |
| codex-rs/hepta-operator-acceptance | 20 | 9 | 0 |
| codex-rs/hepta-shadow-qualification | 22 | 25 | 0 |

## CI、研究实现与HIA边界

.github/workflows目录76个文件，其中73个YAML workflow，旧账已读9个，剩64个；另有README等3件。整个.github还余32个实现helper、16个测试源码。scripts余91个实现、80个测试。tools/hepta-engineering-control另有36个实现、32个测试；tools/hcsn另有132个实现候选、15个测试，38个归档源/参考副本明确排除。这些是目录范围，不把其历史结果文件当当前源或运行证明。

固定全树没有文件路径名称包含HIA。此事实不能推出Rust正文不存在HIA消费，也不能代表独立HIA服务/其他仓库已审。正常代码search返回的发现索引是e833fb而非固定bbe2，后续只把它用于寻找候选路径，再取bbe2原文；不能用其无命中证明固定commit没有consumer。

## 接续阅读与安全边界

先沿未读的Neuron prepared/bound/binding/output、真实inference-control适配、Cell批处理/owner/update，再追固定caller和学习实现。已读94件不重新宣称增量全文；按需引用其旧记录。若其他agent无精确固定原字全文账，按本次完整正文再计，不凭口头“已看shared stem”继承。

所有新源码发现先区分export、test caller、production caller；只有确认实际调用及原合同后才判断缺口。研究分支已有OriginalIncrement窄投影拒绝，旧23c1 admission候选保持撤回，不重复修复。当前研究HEAD由ROOT管理，不改ref。

本包只执行自写元数据/JSON/hash reader，未导入或执行仓库源码、测试、AST、模型、solver、H/HIA或科学流程。全树单次大响应Transport closed及本地stdout截断/缓存额外LF纠正原史均保留；不更换通道或隐去失败。

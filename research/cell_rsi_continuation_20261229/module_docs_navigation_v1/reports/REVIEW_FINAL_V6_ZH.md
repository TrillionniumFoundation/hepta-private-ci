# 默认模块文档门：已关闭的导航当前性缺口

## 最终实际结果

原命令 `python scripts/hepta-module-docs.py verify` 已在正常提交 `3cb5e2098221eb322155f185717aa64657df05fa` 上真实通过，exit 0，耗时 5.826651541006868 秒。该提交的父提交为 `04421a85d1a1045b829c0ad9943725492f6b7922`，tree 为 `56359064e0f9ea2349be39cd35252760eb2b2d36`。

实际 stdout 报告 `PASS_HEPTA_MODULE_DOCS_CLOSED_WORLD`，40 个 modules、40 个 sourceBindings、40 个 technicalDocuments，qualification profile。其 validationScope 是 registry_ownership_paths_and_document_navigation；`authorityGranted=false`、`productExecutionProved=false`。`historicalEvidenceRevalidated=true` 是该源码导航合同的结果，不能扩展解释为新的生产执行、独立验收、激活或发布资格。

本代理只读回执并独立核对提交，没有重新运行默认门或 Rust 测试。实际提交恰好包含候选的 27 份 IMPLEMENTATION_MAP；每份提交后的字节均匹配候选 new SHA，旧 sourceBase 均完整保留。codex-rs、.github、scripts 三个 Git tree ID 与父提交完全一致，生产源码及门禁实现未改变。

| 原件 | 字节数 | SHA256 |
|---|---:|---|
| v6 stdout.log | 323 | db8def5c9333745c8aa3af8688d7d9e2b67b9041e6b005a45d15db8eecbf3e10 |
| v6 stderr.log | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| v6 RECEIPT.json | 572 | a23ebbdd18f167e435d81d5d6369608b4b9432c1e402cb0de5aef9ab023aea65 |
| FINAL_V6_READBACK.json | 11209 | 6ff0f51cb2941a8b85ebcb8f7f89c6ed39d06542e6c6be50d8281b977db0db7f |

## 失败记录与实际首因

此前默认门的失败分属不同层级，全部原件保留：v2 缺历史 commit 对象；正常补历史后的 v3 缺历史 tree；正常物化历史树后的 v4 报告 7 项源码变化及 20 项历史缺件诊断。对 v4 逐条禁用 lazy fetch 核查，20 个路径全部存在于历史 tree，只是对应 blob 不在本地缓存。

进一步只读检查现有 40 图的全部历史直接依赖，共 5 个锚点、586 个 anchor:path，找到 45 个缺缓存路径，对应 41 个唯一 blob，真实不存在路径 0。主代理通过一次正常 Git fetch 物化这 41 个对象，下载 1,270,153 字节，离线核验对象类型及身份，未改变 HEAD 或 refs。

原默认门 v5 随后仍 exit 1，耗时 5.865598150005098 秒，34,185 字节 stderr 的 SHA256 为 `ed51601fdb5dd7db974d2622d72d13a985c27017bfd05133e1eb776728ed5516`。此时 27 项全部是 mapped-source drift，没有历史缺件诊断。导航候选基于这一完整、环境已准备好的真实失败集合生成；没有用元数据重绑掩盖对象缓存问题。

## 修复内容与不变项

仓库现有 validator 已支持 exact_blob 模式：旧 sourceBase 保留为历史来源，当前性由每个 operation 的真实 blob、完整 sourceObjects，以及 observedAtHead 的完整路径集合独立校验。此次仅把 27 个过期导航图切换到这一现有模式和更强的 candidate_or_exact_observation_v1 合同，并绑定固定候选、完整声明根和证据路径，以及 Rust 的 Cargo.toml/Cargo.lock。

全部 27 图的 sourceBase、状态、claimBoundary、completion、测试引用、委托关系和未闭合项保持不变。全体 40 图的正向执行声明仍为零。没有把 sourceBase 直接重指 HEAD，没有修改 validator，没有降低门禁。

唯一非身份字段修正是 kernel.operations 的 automation_operation_consumer：将已不存在的 `AutomationStore::dispatch_authorized_effect` 导航名称改为当前源码中的 `AutomationStore::execute_authorized_taskflow_effect`。sourcePath、测试、状态和 authority 声明均保留原值。

候选生成前，独立离线重核全部 586 个历史直接路径可用。冻结生成器 SHA256 为 `62f6ee01da389a319c8145a404d727b4b69cda34044a38c1c187e145886acd56`，实际执行 exit 0，耗时 6.577960698996321 秒，stderr 为空。现有逐图身份检查全部通过，learning.plasticity 的派生状态 JSON 与状态正文投影逐字不变。

生成后的独立复核检查 733 条源码身份声明、388 个唯一固定 Git 对象和 428 个唯一观察路径；所有非导航字段都保持原值。从旧、新原件重新生成的 unified diff 与交付 patch 逐字相同。主代理另行逐字段复核，正常应用和提交后才执行原默认门 v6。

| 候选证据 | 字节数 | SHA256 |
|---|---:|---|
| navigation.patch | 171218 | d8e7f8b594c832daa1f80d3820f17b1975453dd798b449d4878bf6594d32c6c5 |
| PATCH_MANIFEST.json | 185272 | d921fa89001daf170381320781a6878aa7c53b5c108e6505a7d2f9b52372d373 |
| GENERATED_CANDIDATE_REVIEW_V1.json | 15065 | 250a3bd5940a80c95efe92e812221fc3a2dcd7dadf32059de0b5699602edb96f |

PATCH_MANIFEST 逐图保留旧、新文件 SHA256 与 Git blob、原 sourceBase、旧观察、新观察、具体修复理由及完整 operation/路径绑定。固定 Git 历史与 patch 足以复核变更；发布证据包不复制生产源码树或重复整套 original/candidate 文档。

## 仍保持的证据边界

默认 qualification profile 和 CI 工作流的 development profile 是不同命令合同。这里闭合的是这一固定提交的默认源码导航门，不代表全部 GitHub CI 已绿，也不代表 RSI 全部阻塞已关闭。

既有运行证据仍按原范围解释：Agentd v4 的 342 项通过、6 项既有 skip；Neuron/Worker v2 的 585 项运行中 584 项通过、1 项需要 CLI 前置条件，该唯一失败项补齐前置条件后独立通过。测试后 fix/fmt 改变了 11 个 Rust 文件字节，最终格式化清单与发布源码匹配；遵照仓库工作流没有在格式化后重跑 Rust 测试，因此不能将先前运行静默标为最终字节身份运行。

本次导航候选生成、独立核验及 v6 只读回读新增 Rust 测试、科学实验、训练与模型调用均为 0。阶段报告中保留的 pending 或失败措辞属于对应历史观察；以本报告和原始 v6 回执说明此次默认门的最终结果。

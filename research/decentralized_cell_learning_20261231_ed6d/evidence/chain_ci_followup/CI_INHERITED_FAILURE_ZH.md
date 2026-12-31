# C28 远端 CI 继承失败：只读附录

## 结论与当前状态

本次公开可见的失败是 **C27 已存在的版本化源码 pin 与命名测试清单漂移**。同一 workflow 在基线 789696240ca79e80c703f76a939fa8a83385c29a 与已发布 C28 metadata ee99419a7c773f9d1ca1d940faf5bd7b0031915a 上报出相同两类错误。相关输入、collector、runner、workflow 与测试文件的 Git blob / SHA256 没有随 C28 改变。

这两项错误不要求回滚本次 checkpoint 边界或 RAII 修复；该 workflow 的 current lane 仍是 **未闭合 CI blocker**，不能把 PR 或仓库描述为整体 CI 全绿。此次没有运行测试、重试 Actions、修改文件门槛、更新 pin 或改变 C28 冻结包。

## 可核对的远端运行

| 身份 | Run / job | 结果 |
|---|---|---|
| C27 exact head 78969624… | [run 52938106882 / job 163897222760](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52938106882/job/163897222760) | current V2 head failure；日志于 09:48 UTC 报同型拒绝 |
| C28 exact head ee99419a… | [run 52952929124 / job 163946758973](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52952929124/job/163946758973) | current V2 head failure；日志于 11:15 UTC 报同型拒绝 |
| C28 prospective merge 5729be3f… | [run 52952929124 / job 163946758640](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/52952929124/job/163946758640) | 同两类拒绝 |

两个 run 的 historical V1 lane 都成功。当前 head 和 prospective-merge 的 checkout、执行前/后完整 source identity、project boundary 步骤均成功；失败在 named-controls、current mapping、supplemental mapping 和要求所有阶段成功的汇总门。supplemental report-scope 阶段被跳过，不能当作通过。

## 第一项：命名测试清单少了三个既有来源控制

原 roster 为 config/pon/w1-qrom-current-required-tests-v1.json，精确 SHA256：

88a96c11d81b5a5ea7f4d587564b09db0973b95a771068ec02ace8d6c51df363

它要求 77 个测试，其中 test_w1_qrom_current_implementation_audit 模块要求 16 个。但该模块在 C27 与 C28 中均静态定义 19 个直接 test_* 方法；其余四个模块的静态定义数与 roster 一致。整体静态定义因此是 80，而非 77。额外三个方法为：

- CurrentImplementationTests.test_preceding_current_contract_bytes_and_inventory_remain_exact，源码第 212 行。
- CurrentImplementationTests.test_preceding_current_contract_tamper_refuses，第 229 行。
- CurrentImplementationTests.test_each_current_continuation_source_refuses_omission_and_mutation，第 236 行。

scripts/ci/w1_qrom_current_ci.py 的 execute_named 在第 208 行比较完整注册集合与冻结 roster 的 Counter，日志明确给出 current complete module registry differs。这是完整测试注册约束的拒绝；不能通过跳过新增用例或只跑旧列表来消除。

此次比对使用 Git 原字节与 Python AST，没有 import 或执行这些测试；实际 CI 的 registry 拒绝由原始日志独立佐证。

## 第二项：Cargo.lock 的旧精确长度/hash pin

collector 的当前合同是：

config/pon/w1-qrom-implementation-current-v2-source-continuation-20261226.json

该合同仍绑定 source_base_commit：

5c04c60e463462d9df8884786e0d5bb32af08a64

合同 SHA256：

904a499f0e0a2a020dfdd1c021ab9d59b29c2a578b9fb6f5d4819c50198d471a

其 local_path_closure.files[24] 对 trillionnium/Cargo.lock 的记录与两个实际提交如下：

| 项目 | 合同 pin | C27 与 C28 的实际相同文件 |
|---|---:|---:|
| bytes | 41,856 | 41,908 |
| SHA256 | b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc | 6827df52a5e8fe2e3ec721f603ec8dbca97ea29310bc9ededb09908688f2adde |
| Git mode / blob | 以合同 pin 为准 | 100644 / 5b381844124da0d4b4337a30bc7113606488860a |

实际长度比 pin 多 52 bytes。scripts/w1_qrom_current_implementation_audit.py 的 pinned() 第 95 行将 row['bytes'] 传给 read_regular()；第 74 行要求 regular file 且实际长度不大于该 limit。因此这里的拒绝界限是 **41,856 bytes**，不是该文件默认 MAX_BYTES 的 2 MiB。

两个提交中的 Cargo.lock 都是相同的 regular Git blob。旧长度已经足以确定触发 nonregular or oversized current source: trillionnium/Cargo.lock；该合并错误文本不应解释成已发现文件系统损坏。随后第 96 行还要求长度与 SHA256 精确相等，单独抬高读取上限也不会变成合法的来源匹配。

此错误同时使 test_w1_qrom_current_ci.CurrentCiTests.setUpClass 在建立 mapping 时失败，日志保留 Ran 0 tests，而不是把这套测试记为执行通过。workflow 的直接 mapping 命令同样以 exit 2 拒绝。

## 原设计范围与有限独立后续修复

workflow 包含两种不同来源范围：

- historical V1 明确检出固定历史来源 0c830e0be8939ce80c8443c9ad68021b87343a00，使用其原输入/清单。
- current V2 检出当前 head 或 prospective merge，但读取一份有限、版本化、逐文件精确绑定的 source continuation 合同。它不会自动把后续所有源码变更视作已经审阅。

两条 lane 的代码明确不授予密码学、工作安全、生产或共识资格。历史 lane 成功不能转换为 current/main 的资格；current lane 即使未来功能门全部通过也不能提升这些标志。

有范围明确、无需放松现有门的后续维护方式：单独审阅当前文件/依赖闭包和完整命名测试集合，新增明确版本的 source continuation 与 roster 绑定，保留旧版本原字节、完整 ID 一致性、精确长度/hash、来源负控及全部 false 资格。应先审阅整个受约束输入集合，不能只修改遇到的第一个 Cargo.lock 数字并假定后续全部匹配。

这属于另一个 CI 来源与测试清单维护事项。本次仅诊断，没有实施该维护，没有重构 C29，也未分析或运行任何新的密码学、攻击或困难性工作。

## 包内证据与观察边界

三份 GitHub connector 返回的完整 decoded job logs 均以 UTF-8 原字节保留，LOG_IDENTITIES.json 给出每份 bytes / SHA256。current_jobs.json、baseline_jobs.json 保留阶段结论；SOURCE_BINDING_DIAGNOSIS.json 保存两提交的逐文件身份、实际 Cargo.lock、旧 pin 与完整静态测试集合差异；source snapshots 保留涉及的 CI 读取与注册逻辑。

更广的额外静态 closure hash 遍历没有完成，已停止，不据此声称穷尽全部过期 pin。上述两项确定结论来自已经完成的来源对照和两次真实 CI 原始日志，不依赖该额外遍历。完整 C28 修复证据包与紧凑包均未改动。

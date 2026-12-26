# Module status 语义修正与固定主线既有 CI 读回

## 结论

`objective.compiler` 与 `cognitive.store` 的 registry 三份投影均为 true、implementation map 及其 claim boundary 均为 false。这是两条不同生成链的值差异。已有字段定义和生成关系不足以将五个值视为同一个 readiness 谓词，不能仅凭布尔值不同判定生产实现矛盾；也不能凭空假定它们是不同注册模块。当前两个 map 仍指向相同注册 module/roots，必须同时报告各自的 scope、source identity 和证据范围。

本次完成最小修正：inventory 将已定义同义的 registry 投影一致性与 map 自己的投影一致性分开，保留所有原 flags/differences 为观察；只修正 `cognitive.store` 旧 interpretation 文本，没有改变任何 production 布尔值。逐项读回比较覆盖三个 registry 和四十个 map，**43 个文件中的 212 个 production 布尔字段全部与固定主线相同**。

固定主线 `7f467abbd6d64bf4c939010d2f0863499f3fd09c` 的四个 Hepta scoped native shard 有成功的既有 CI receipt，**blocking-ci 与 postmerge-ci 的全局结论仍然都是 failure**。四个 scoped shard 为绿不能推出全局 CI 为绿；未逐项诊断的失败、取消不能预先归为无关基础设施问题。此次仅查询已有 GitHub 元数据和日志，没有 dispatch、rerun、执行新 Rust 编译测试或新增学习实验。

完整 API check-run 元数据、查询范围、四个 shard 的原始最终 scoped receipt、关键原日志行、验证记录和逐文件状态保留结果见 [STATUS_AND_CI_REVIEW.json](STATUS_AND_CI_REVIEW.json)。其写入时间不是新的 CI 执行时间。

## 1. 两条字段生成链

### Registry 的 source/callsite/test fact

`docs/readiness/STATUS_MODEL.json` 的 `moduleFacts.production_implementation` 定义为：命名的 product caller 通过注册边界调用模块，并有 executable product tests 覆盖该路径。它不推出 independent acceptance、future-window efficacy 或 production release。

以下字段是一条明确的生成链：

| 来源或投影 | 字段 |
| --- | --- |
| `docs/modules/MODULES.json` | `modules[id=<module>].production_implementation` |
| `docs/modules/SOURCE_BINDINGS.json` | `bindings[module=<module>].production_implementation` |
| `docs/modules/MODULE_DOCS.json` | `modules[module=<module>].production_implementation` |

`scripts/hepta_module_views.py:2–8` 明确 MODULES 是这些 machine facts 的唯一手工来源，其 `generated_facts()` 和 `project()` 直接复制相同值。`hepta_module_doc_metadata.py:35–40`、`hepta-module-docs.py:210–230` 也只从 MODULES 投影该值。既有 validator 与 `test_hepta_module_status_facts.py` 验证这三个投影一致。

两个模块在该链上均为 true，**不存在三份 canonical registry 投影彼此 drift**；三份相同值也不是三份独立生产证据。

### Map 的 execution claim

另一个生成链位于每个 `IMPLEMENTATION_MAP.json`：

```text
productionImplementation
    → claimBoundary.productionImplementation
```

`scripts/hepta-implementation-maps.py:521–574` 对新 map 初始化 false；`577–589` 将该字段列入 `EXECUTION_CLAIMS`；`719–721` 保留原 map 自己的 reviewed value，并不读取 MODULES 的 snake_case 字段；`739–750` 再把它投影到 map 自己的 claim boundary。注释明确 migration 不能制造 execution claim。

`objective.compiler` 同时声明 source product composition 存在、`productExecutionProved=false`、exact-head qualification required，且标记 sourceBase 为历史 mapping baseline，不是当前精确候选的执行 receipt。`cognitive.store` 同时声明 normal-runtime capability composition 的 source 已存在，但 current candidate qualification 和 external bootstrap 仍待满足。

这些事实支持分别报告 registry source/callsite/test coverage 与 map 的候选/宿主相关 execution claim。它们不支持将 registry true 自动升级为 deployment activation，也不支持把 map false 解读为完全没有 product caller 源码。

## 2. 实际最小修正

### Inventory 不再把跨链值差异当作已确立的 readiness 等价关系

保留原 `production_flags` 和 `production_flag_differences`，不改原观察值。每个 module 新增 `production_status_checks`：

```json
{
  "registry_projection_consistent": true,
  "implementation_map_projection_consistent": true,
  "cross_chain_scope_and_provenance_equivalence": "not_established"
}
```

顶层记录两条生成链的 source/definition/generator。只把各自链内非布尔或不一致值写入 `production_status_projection_failures` 并作为失败；跨链 scalar differences 仍仅是观察，不自动变成 readiness failure。

`INVENTORY.json` 使用新审计逻辑重新读取固定 `7f467ab…` Git tree，**没有将当前工作树混入该历史基线**。旧 inventory 的全部原有字段、计数、module rows、flags 和 differences 均保留；只增加解释和链内检查结果。四十个 module 的两组投影检查全部通过，projection failure 为零，两个既有 cross-chain differences 仍在。

### 只修正保留 interpretation 文本

旧 `SOURCE_BINDINGS.json` 中 `cognitive.store` 同一条记录的机器字段为 true，但 interpretation 直接说 `production_implementation_remains_false`，属于可确认的陈旧文案。

新文本说明：registry 值记录 named product source callsite 和 executable test coverage；implementation map 的 exact-candidate execution、external-bootstrap 和 activation claims 保持独立；normal Agentd runtime 仍只接受 sealed、exact-cut recovered mutation capability。

该字段是合法保留的 module-local navigation metadata：`hepta-module-docs.py:192–207` 从已有 row 保留解释，`hepta_module_views.py:54–62` 的 generated fields 清单不含 interpretation。因而无需改动 MODULES、map 或其他生成来源；`refresh-derived --check` 已确认该文案修改不造成生成投影漂移。SOURCE_BINDINGS 的结构化 diff 只有这一处 interpretation 字符串。

## 3. 固定主线的既有 GitHub CI

审查针对精确 commit：

`7f467abbd6d64bf4c939010d2f0863499f3fd09c`

[check-runs API 请求](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/commits/7f467abbd6d64bf4c939010d2f0863499f3fd09c/check-runs?per_page=100) 返回 total_count 95，单页完整读取 95 条；每条 head SHA 均为该固定 commit，均已完成。

| Conclusion | 数量 |
| --- | ---: |
| success | 46 |
| failure | 24 |
| cancelled | 19 |
| skipped | 6 |
| 合计 | 95 |

这些记录包含 aggregate result 和 platform result，不是九十五个互相独立的测试实验。JSON 保留了实际 API response，而不仅是以上统计。

按该 SHA 查询 push workflows，返回：

- [blocking-ci，run 49427742336](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336)：**failure**。
- [postmerge-ci，run 49427742505](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742505)：**failure**。

同 SHA 的 pull_request event 查询为空，只能说明这一精确 SHA/event 查询没有返回 run，不能推出父 PR 没有自己的 CI。legacy combined-status 查询也为空；Actions check-runs 已实际存在，所以不能把 legacy 空数组当作没有 CI 或绿色 CI。

已记录失败涉及 cargo-deny、完整 Rust 测试/构建中的若干平台/分片、Windows argument-comment lint、Bazel Windows test 以及 aggregate gates。本次没有逐项诊断全部根因，未将其归类为基础设施噪声或无关失败。

### 四个 scoped native shard

四份 GitHub 原日志的最终 scoped receipt 均将 `source_sha` 和 `tested_sha` 绑定到上述固定 commit，记录 command exit code 0、status passed：

| Shard | Passed | Skipped | 历史 job |
| --- | ---: | ---: | --- |
| 0 | 6,939 | 12 | [152144809363](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144809363) |
| 1 | 5,965 | 14 | [152144809255](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144809255) |
| 2 | 4,027 | 15 | [152144809209](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144809209) |
| 3 | 2,595 | 19 | [152144809651](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/49427742336/job/152144809651) |
| 合计 | 19,526 | 60 | 既有 affected-package 测试集合 |

集合同时包含 Hepta 及影响范围内的其他 packages；19,526 不能改称为独立的 Hepta cell 能力实验数。Skipped 数量保留，不隐藏为 passed。

JSON 保存四份完整最终 scoped receipt、nextest summary 原行和如下相关 PASS 原行：

- shard 1：25 条 `codex-hepta-cognitive-store` PASS。
- shard 2：`codex-hepta-agentd::cognitive_store_product_writer` 中 `agentd_product_host_recovers_exact_cut_into_fenced_writer_generation` 的实际 PASS。
- shard 2：按 objective_runtime/objective_run/run_start 名称筛选到 21 条 Agentd/intelligence/learning-ledger 相关 product-path PASS 原行。

在四份 scoped 日志中没有匹配到 `codex-hepta-objective` 独立 package 的 PASS 行，因此不能由它们宣称 objective 模块全部专用 qualification 已完成。已有 Agentd objective product-path 测试与该限制同时成立。

原始完整 job logs 通过只读 API 取得；仓库记录保留关键原行和完整最终 receipt，并链接原 job，不额外复制数 MB 的全部日志。Receipt 内的 `log_sha256` 是 CI 所记录的 native command log digest，不是本次重新计算的完整 GitHub job log digest。

## 4. 本次验证与证据边界

| 本次操作 | 结果 | 含义 |
| --- | --- | --- |
| 新 inventory 重新读取固定 `7f467ab…` | 通过 | 四十个 module；零 projection failures；原全部字段与观察值保留 |
| `hepta-module-docs.py refresh-derived --check` | 通过 | `updatedDerived=[]`；保留 interpretation 修改没有产生生成字段漂移 |
| 既有 `test_hepta_module_status_facts.py` | 通过 | 原有 2 个测试；没有新增镜像实现测试 |
| `hepta-module-docs.py verify --profile development` | 通过 | 四十个 source bindings / technical documents；`productExecutionProved=false` |
| `hepta-docs.py verify --profile development` 首次 | 失败并保留 | 新 coupled-credit compiler recovery manifest 的四个外部 workflow 名称被识别为陈旧的本仓库路径 |
| 同一全局 docs 命令，展开重复件移除后 | 通过 | `PASS_HEPTA_DEVELOPMENT_DOCS_V8`；历史失败继续保留 |
| `just fmt` | exit 0；无待格式化文件 | 没有执行 Rust 编译或测试 |

首次全局 docs 失败涉及 `qualification/cell-hia-coupled-credit/COMPILER_RECOVERY_MANIFEST.json` 第 16、22、28、34 行，workflow basenames 为 `hia-author-tools.yml`、`hia-core.yml`、`hia-formal.yml`、`hia-ndu-feedback.yml`。问题已交给该包 owner 处理，本次未修改越出本任务范围的文件，未改写原始 compiler evidence，未放宽 docs validator。JSON 以 UTF-8 hex 保留该次原始 subprocess output，明确它是历史检查输出而非新增的 repository navigation link。

随后观察到该外部 manifest 的展开重复件已不在工作树，按根代理指示重新执行同一全局 docs 命令，获得 `PASS_HEPTA_DEVELOPMENT_DOCS_V8`。JSON 另外保存这次 exit 0 与完整结构化输出，没有覆盖首次失败。本次审查没有改写 compiler 原始证据，也没有放宽验证器。根代理确认外部 compiler 来源 index 就绪后，再次运行同一命令仍为 exit 0，结构化输出相同；JSON 保存该次 index SHA-256。全局 CI 历史与本次本地 docs 检查不能混为同一结果。

本次没有运行 Rust 编译测试，没有新增 native/learning 实验，没有触发 GitHub workflow。固定主线的历史成功 job 不能自动移植成后续 `616e2c…`、`74f5aa…` 或新的 native forward consumer 接线的精确候选资格；这些资格仍需其自己的 source identity 和执行记录。

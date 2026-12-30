# 默认模块文档门：截至 v4 的独立边界复核

## 结论与范围

固定候选为 `04421a85d1a1045b829c0ad9943725492f6b7922`，tree 为 `4fdffdd3edc2b100aa45f954492cd6b2d3afd6e2`。默认命令 `python scripts/hepta-module-docs.py verify` 尚未通过。v4 的 27 项诊断包含 7 项源码变化及 20 项历史对象缓存不足；逐项检查证明这 20 个路径均存在于历史 Git tree，不能称为历史源码不存在，更不能称为 27 项生产执行资格失效。

现有 40 个 IMPLEMENTATION_MAP 的正向执行声明合计为 **0**。本次导航修复候选保留全部执行、验收、激活、发布声明，不为任何模块授予生产资格。完整检查发生在已观察的固定提交，不追逐后续 main，也未运行 Rust 测试、科学实验或新的模型调用。

## 原始默认门的三层失败

| 执行 | HEAD | 实际结果 | 应解释为 |
|---|---|---|---|
| default v2 | 04421a85 | exit 1；40 个 sourceBase commit 对象不可用 | 历史提交未物化 |
| default v3 | 04421a85 | exit 1；5 个锚点已存在并为祖先，但 40 个历史 tree 读取失败 | 历史树未物化 |
| default v4 | 04421a85 | exit 1；7 个 drift、20 个 reported absent | 7 项真实变化；20 项缺缓存 blob，尚不是缺路径 |

v4 原始 stderr 为 4,904 字节，SHA256 `ad489e44dc71434f8b77cfc49bcfa414e2371421594b19a087e82399afbf24ee`；执行耗时 5.319790075998753 秒。完整诊断分类原件 `V4_DIAGNOSTIC_CLASSIFICATION.json` 为 21,783 字节，SHA256 `7f31e03fc10e598813a5e3d61ec5274528e0ae3156f7402c39018b5c2d4dc37e`。

v4 的 20 个 reported absent 以 `GIT_NO_LAZY_FETCH=1` 逐条运行 `git ls-tree -r --full-tree <anchor> -- <path>`，均得到明确 blob 条目；同一身份的 `git cat-file -t <anchor>:<path>` 因对象不可用而失败。按对象去重有 18 个 blob。`V4_MISSING_BLOBS.json` 保留每个模块、锚点、路径、预期 blob 身份及去重分组，12,926 字节，SHA256 `4f73ef4e89461859ac9b7b7330200c3d0bdd24d3b6cedfe3704513ab1aa730ea`。

为避免默认门每模块只报告首个缺件而反复追补，又只读检查了固定 inventory 的全部历史直接路径：5 个锚点共 586 个 anchor:path，发现 45 个缺缓存路径、41 个唯一 blob，真实不存在路径 0、异常树对象 0。该检查没有下载目录全部后代，也没有修改缓存或 Git refs。`ALL_HISTORICAL_PATH_AVAILABILITY.json` 为 30,543 字节，SHA256 `76a845ca8971fc42a0004adb7a06f6fc3d5b9abb83a5251ee3f3f69a402d7284`。主代理按此清单正常物化后，才适合再次执行原始默认门并确定最终需要修复的集合。

## 现有合同允许怎样修复

`scripts/hepta-implementation-maps.py` 已明确支持 `mappingSourceIdentityMode = exact_blob`。该模式保留旧 `sourceBase` 作为历史来源，通过每个 operation 的当前 blob、完整 `sourceObjects` 以及 `observedAtHead` 的完整路径集合独立证明当前源码导航身份。它仍校验旧 sourceBase 的 commit/tree 和祖先关系。更强的 `candidate_or_exact_observation_v1` 合同还要求 Rust 根的 Cargo.toml 和 Cargo.lock 输入。

因此，最小正确动作是先消除缓存问题，再只针对原默认门实际判为变化的模块生成导航候选：保留整个 sourceBase、状态、claimBoundary、completion、测试声明和未闭合项；增加或更新真实当前 blob 与完整观察根；保留原图原件和旧 SHA。普通 `migrate` 对 path_only 漂移可能重指 sourceBase，不能用于此次保留历史来源的目标。

候选生成器 `prepare_navigation_candidate.py` 已冻结为 13,462 字节，SHA256 `62f6ee01da389a319c8145a404d727b4b69cda34044a38c1c187e145886acd56`，并获得独立静态复核。它会拒绝当前 v4 中这种“树有条目但 blob 不可用”的 reported absent，因此截至本阶段尚未生成、应用候选，更没有将 row preflight 称为完整默认门通过。

源码导航复核还发现一个独立的陈旧符号：kernel.operations 的 automation_operation_consumer 指向 `AutomationStore::dispatch_authorized_effect`；当前相同 sourcePath 中实际入口为 `AutomationStore::execute_authorized_taskflow_effect`，并由该方法消费 OperationIntentV1。候选仅修正这一导航名称，不改变 sourcePath、测试引用、状态或 authority 声明。

## 与已有 Rust 证据的关系

现有原始回执显示：Agentd v4 作用域执行 342 个测试全部通过、6 个既有 skip；Neuron + Worker v2 运行 585 个测试，584 通过、1 项需要 CLI 前置条件；该唯一失败项在前置条件补齐后的独立命令中通过。已有 focused-v1 失败记录仍保留。它们是具体作用域的运行证据，不能扩张为另外 37 个模块的整体运行资格。

测试后 fix/fmt 改变了 11 个 Rust 文件的字节。最后的 post-format 源清单覆盖三个 crate 的 384 个文件，与当前 publication 字节全部匹配；pre-format 清单有这 11 处差异。遵照仓库工作流没有在 fix/fmt 后重跑 Rust 测试，因此不将前一字节身份的运行静默标为最终身份运行。独立回读文件为 `EXISTING_RUST_SCOPE.json`，9,429 字节，SHA256 `cbb3febd86987b7fd1b5457186552e06427bdec0ea1bb8d903814fcba2e225ca`。

## 默认门与 CI profile 的区别

这里观察的是默认 qualification profile。固定工作流中的 blocking-ci 另调用 development profile；二者合同不同，不能把 development 成功代替默认门，也不能仅凭本次默认命令失败断言所有 PR required CI 已失败。默认命令本身的当前失败事实和历史对象准备问题均须保留。候选应用并提交后，应由主代理运行未改动的原默认命令，记录新 HEAD、tree、日志与回执。

## 证据位置与下一步

ROG 专有证据目录：`/home/qian-qi/hepta-cell-rsi-0cac303a-20261229/continuation_tests/independent_module_docs_review_v1/`。本地目录是其本轮复核材料的对应副本，部分较大原件仅在 ROG。当前发布树、refs/index、validator、Rust 源码及所有执行主张均未被本审阅修改。

下一步依次为：正常物化已核实缺件；运行原默认门；按实际失败集合生成 create-only 候选与逐图理由；主代理审阅后应用并提交；在已提交的干净候选树执行原默认门。没有足够证据时停止修复该项，不直接把旧 sourceBase 改到 HEAD。

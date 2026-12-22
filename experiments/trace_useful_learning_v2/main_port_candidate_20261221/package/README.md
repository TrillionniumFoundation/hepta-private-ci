# 固定 main 的 Ridge 源码移植候选：仅源码资格

**当前结论：可审阅候选已完整封存；新的 124 项 owner 门槛实际执行了 0 项，未通过。** 这不是部署完成、生产可用性证明或旧 C75 门槛的成功补记。唯一新构建在依赖编译阶段被正常运行时取消，精确 target 随后被明确退役。候选源未改，未重建、换路径恢复或复用该 target。

## 1. 本次具体交付

本包以固定 main commit `87cd498314ee649c5f29b88f6414aecad939e541` 为源，而不是把研究分支整树覆盖到 main。审阅全部 21 个同路径差异与 99 个缺失路径的模块、use 和公共 API 依赖后，保留 138 个必要路径：121 个新增、17 个修改。138 份完整 after、17 份原始 before、唯一补丁及逐文件 SHA256/Git blob 均在 [candidate/FREEZE.json](candidate/FREEZE.json) 与 [candidate/MAIN_PORT_CANDIDATE.patch](candidate/MAIN_PORT_CANDIDATE.patch)。

136/138 份候选文件与原冻结 C75+bridge 候选逐字相等，包括全部 121 个新增路径。新适配仅两处：

1. `codex-rs/Cargo.lock`：为 Agentd 的已声明测试依赖添加原锁内 `tracing-subscriber` 边。1525 个 package 的身份键、版本、source、checksum 均保持固定 main；其他 package 记录逐字语义一致。它不是整体研究分支锁文件替换。
2. `codex-rs/hepta-neuron/src/lib.rs`：加入本 Ridge 依赖闭包所需模块与显式导出；排除无关 context_filter 模块及五个导出。

两个最小适配 hunk 位于 [adaptation/NEW_ADAPTATION_Cargo.lock.diff](adaptation/NEW_ADAPTATION_Cargo.lock.diff) 和 [adaptation/NEW_ADAPTATION_lib.rs.diff](adaptation/NEW_ADAPTATION_lib.rs.diff)。完整逐文件复用归类在 [adaptation/EXACT_REUSE_AND_ADAPTATION.json](adaptation/EXACT_REUSE_AND_ADAPTATION.json)。旧原件的“zero Cargo runs”等字段是生成时状态，保持不改；本报告与事件原件记录其后唯一真实构建。

本候选保留 main 的 inverted-bounds 拒绝和两项既有测试，不从旧研究树回退该行为。workspace Cargo.toml、gix 0.83.0 及主锁的版本闭包、EVIDENCE_ADMISSION 和无关主线行为保留。被排除的 context_filter 与示例并非“退休”判断，只是此 owner 门槛无依赖且不应混入本移植。

## 2. 源码身份与“完整”的范围

| 对象 | 固定身份 |
|---|---|
| fixed main root | c0caa3c8e69863fd07a7a773ba7b1040a2a9fe9c |
| fixed main codex | d4e233afa39108ad5d1eda775af9a4526e718ab6 |
| 候选 codex | 39f0429c4a4d630cc5ae7ed99b8725ee638d4987 |
| 按完整 main 清单计算的候选 root | a9011dbff2edebe2866be063923230df76f92f05 |
| 实际执行物理 root | 0557677a9e8316062b4730a47a41d51101951d0f |

完整 codex 的 10,538 个叶路径都已材料化。实际执行源码有 13,291 路径、187,208,871 B；整个 main 的 4,163 个非执行研究/工具路径尚未材料化，其中 research 4,007、tools 156。因此不把 conceptual whole tree 与 physical execution tree 混用，也不称完整 main 工作区已闭合。

完整执行源码原 archive 与控制 archive 的绝对路径/长度/SHA 在 [FULL_SOURCE_ARCHIVE_REFERENCES.json](FULL_SOURCE_ARCHIVE_REFERENCES.json)。源码 archive 本身为 81,260,736 B，SHA256 `05632ae7a0e9c94da84f6c944b38b1d067231f740f54d6a892276d83cfcabe66`；保留在 main，不在本小包重复嵌入。它包含所有实际 13,291 路径。包内 [control/EXECUTION_SOURCE_MANIFEST.json](control/EXECUTION_SOURCE_MANIFEST.json) 是完整执行源码清单。取消后及退役 marker 出现后均重验实际源码和 control，身份未变。

## 3. 不依赖本机目录的源码复核入口

发布包保留全部138份 after、17份 before、唯一 patch，以及固定 main 与候选完整 Git 叶清单。先取得仓库已经发布的固定 [main commit 87cd4983](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/87cd498314ee649c5f29b88f6414aecad939e541) 的干净源码，再在普通副本中检查/应用包内补丁，即可重建候选源码；不需要访问本文列出的 main/ROG 绝对路径。应逐路径对照完整 manifest，而不是仅检查codex子树或修改generation标签。

包内 `check_source_overlay_identity.py` 只读包内155份源字节与完整树元数据，重算固定base、候选、codex和执行物理树身份；不下载、不构建、不修改Git或运行target。它核的是完整元数据+overlay字节，不声称已读到所有未变base文件的实际字节。本地81MB archive是额外的已核执行源码快照，不是唯一复现入口，也不是执行许可。

## 4. 已完成的源码依赖审阅

[closure-linux/RESULT.json](closure-linux/RESULT.json) 与原字 MODULE_GRAPH/SOURCE_READ_PINS/OWNER_TEST_ROSTER 留存文本级模块校验：

- 402 份完整源、605 个模块边、614 个模块实例；
- 136 个变动 Rust 文件全部可达；
- 无缺模块、未知 cfg、宏模块通知或被排除符号引用；
- 124 个 active 名称和 6 个 ignored helper 名称唯一；
- 53 份 owner 测试源与原候选逐字相等。

这里的解析器是 Rust 文本词法/module/cfg/test-attribute 解析，不是 rustc AST、类型、借用或宏展开验证。无缺失文本边不能代替编译成功。文件级分类为 73 生产、52 owner 测试、11 companion 测试、2 构建依赖文件；其中 neuron_runtime 的可见性改动只在 cfg(test)，不可冒称生产权限开放。

八个底层三方文件还经过独立只读复核，原报告与全部 pins 在 [independent-bottom8/BOTTOM8_MINIMAL_PORT_REVIEW_20261221_ZH.md](independent-bottom8/BOTTOM8_MINIMAL_PORT_REVIEW_20261221_ZH.md)。它认可保留 main bounds、排除 context_filter、保留实际 payload/snapshot、Ledger owner getter 和 learned-abstain 依赖；报告没有运行 Rust。

## 5. 一次真实正常门槛及取消

唯一事件 `1a29ede8b76-d253-be97` 在新 ROG 事件目录使用完整冻结源码和新空 target/CARGO_HOME；没有迁移任何退役 target。原命令为正常仓库入口：

```text
just test -p codex-hepta-agentd --test decision_replay_binding --locked --offline --test-threads 1
```

实际任务限制为 CPU affinity 1..4、CPUQuota 200%、MemoryMax 16 GiB、nice19、Cargo jobs1、单测试线程、7200 秒外层上限；仓库 local nextest retry/watchdog 保持原样。全原 argv、环境与实际准入读数在 [control/EXECUTION_PLAN.json](control/EXECUTION_PLAN.json) 和 [cancelled-gate/gate/START.json](cancelled-gate/gate/START.json)。

H 权威记录为 cancelled=true、exit=-15、timed_out=false。started→exit 为 541.764 秒。完整 [gate.log](cancelled-gate/gate/gate.log) 有 904 条 Compiling，无 Finished profile、Nextest start、实际 case；终行是 just recipe signal15。**904 条依赖编译输出不能算候选源码编译通过，更不能算 124 项通过。**

原 cancel-request 只包含时间、job_id 与 nonce，未记录主体/理由。后续 [精确 target 退役 marker](cancelled-gate/markers/GENERATED_CARGO_TARGET_RETIRED_795c_912.json) 明确声明用户直接清理退役；原请求无主体字段与后续 marker 声明分别保留。没有读取 marker 指向的任务边界外 proof，也没有读取被退役 target 内容。监督/child PID 均已退出，target 已不存在，三份 native wire 未产生。

取消前最后观测 CPU usage 为 471.432874 秒，内存 peak 为 10,458,267,648 B，OOM 计数为0；这些只是采样值，不是终态总 CPU/最终峰值。不能把取消归因 OOM 或时限。runner 被终止，未写自己的 RESULT.json；本包不补造它。[取消包原 manifest](cancelled-gate/PACKAGE_MANIFEST.json) 和两阶段诊断保留全部原件。

旧 C75+bridge 仍是 65 PASS、1 TERM、58 未跑的旧事件；本次 main 移植为 0/124，二者不能拼接成完整门槛。

## 6. 构建输入闭包已证实的部分

固定 lock 的 1305 个 registry archive 与 sparse index checksum、6 个 Git package（5 个 Git DB）都已在显式允许的 ordinary keeper 中核对。新 CARGO_HOME 私有复制元数据与普通 Git DB，仅 archive 使用既有输入的文件链接；并不声称内核沙箱意义的完全只读。原普通缓存不作为新可写 CARGO_HOME。

最初 Inflector mixed-case sparse index 路径扫描少计一项，已按 Cargo 小写索引规则修正；两份结果和修正记录都保留，没有更改依赖内容。相关原件在 dependency-inputs/ 和 [control/CACHE_INPUTS.json](control/CACHE_INPUTS.json)。

PATH 没有全局 protoc，但实际 code-mode-protocol/build.rs 显式选择锁内 protoc-bin-vendored 3.2.0；读取其完整 crate 源与 Linux x86_64 ELF 条目已证明该路径不要求外部 protoc。原 source 与 archive pins 在 preflight/，没有通过安装新全局工具改变门槛。

## 7. 未闭合项与下一步边界

完整 124 owner 门槛、真实三 wire 的 Chain 互操作和候选编译资格都未闭合。本次没有运行 post-gate fix/fmt。Bazel 的 MODULE.bazel.lock 保持固定 main 原字；新增 direct dev edge 的 Bazel graph 更新/资格仍待处理，不能用 Cargo 部分编译代替 Bazel 通过。其他改动 crate 的新增主线组合资格也不从旧事件继承。

root 已指定本包作为 experiments/trace_useful_learning_v2/main_port_candidate_20261221/package/ 下的完整 source-only overlay 与证据交付。当前研究分支的 codex586a6dc 子树保持不动，不开未经门槛的生产分支、更不合入 main。[独立发布计划](INDEPENDENT_CANDIDATE_PUBLICATION_PLAN.md) 只描述该证据目录交付，不触发 GitHub、CI、资源分配或任何 Rust 构建。

尤其不能把 C73→本候选的 exact codex patch 当作纯 Ridge 增量：它会同时把 C73 的 gix0.90 系列恢复成 fixed main 的 gix0.83 系列。该53路径对照单独成包，不混入本138路径 main 补丁。后续若选择不同基线，需显式重新审查依赖/语义，不能通过换目录复活本次被退役门槛。

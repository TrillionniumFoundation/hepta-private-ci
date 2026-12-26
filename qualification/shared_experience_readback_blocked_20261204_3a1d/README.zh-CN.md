# SharedExperience 历史读回候选：原生验证未完成

## 状态与来源

本目录保存一个 **源码已审、原生门禁未完成** 的独立候选。原始基线为 `7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4`，基线 tree 为 `8055cd69ec177f91fd59db3125b43a9e3996e8ca`。只有四个 Rust 文件的候选 tree 为 `73a8a10b1372b98b2799fbb732991c108b820641`；该 tree 不含本 qualification。逐文件 Git blob 和 SHA-256 见 `SOURCE_IDENTITIES.json`。

拟保存在 `review/shared-experience-readback-20261204-3a1d` 独立 review 分支。本记录不是 PR、合并、部署或通过资格的证明；不能合并解释为已验证的 Neuron PR #8014 已完成 Memory 接入。该候选没有启动新的模型训练或压力实验。

## 实际改动

`codex-rs/hepta-memory/src/shared_experience_readback.rs` 新增最多 512 字节、明确 v1、拒绝未知/重复字段的历史观察 pin。公开 pin 不支持转换成 `SharedExperienceUseV1` 或 ModelUpdate token；它不保存 Memory 正文、consumer handle 或权限。

`SharedExperienceUseV1::readback` 对完整 receipt 做独立域的 SHA-256 承诺，包含 policy/revision、owner、consumer agent/workspace、exact purpose、expiry 和完整 `MemoryRevisionRecord`。它没有把 `source_support_digest` 改成 bundle/context 或授权摘要。

`CognitiveStore::read_shared_experience_pinned` 要求 caller 独立提供 consumer 与 purpose，调用原 owner 的 SQLite read，重新检查当前 policy 和 Memory head，再比对历史观察；解码后的 pin 自己不能产生授权。可信 host 仍负责认证 consumer；公开 `FederationConsumerAccess` 构造器本身没有远程认证能力。

既有 `revalidate_shared_experience` 调用新方法，并保留原最终完整 receipt equality。已有 `AgentdStoredObjectiveInputV1::admit_replay` / `AgentdObjectiveReplayInputV1::read_observation` 调用该 revalidate，因此新方法已进入原生产库的调用链；这里不宣称它已在真实训练 runtime 中安装运行。

第四个文件是独立测试模块，`lib.rs` 只增加公开导出。没有 migration、依赖、workspace、workflow 或原授权门槛变更。

## 验证边界

root 与独立 chain_audit 已完成源码复核；独立报告在 `review/REVIEW.zh-CN.md`，保留它当时的 snapshot diff 身份，不能当成当前最终 diff 的哈希。当前本地 `git diff --cached --check` 通过。

以下三组原 SQLite owner 测试已写入，**均未执行**：

- `pinned_readback_reopens_original_owner_and_preserves_exact_receipt`：实际关闭/reopen DB 后原 owner 重读、完整相等、严格有界解析。
- `pinned_readback_refuses_context_changes_and_stale_authority`：owner/consumer/workspace/purpose 绑定，Recall 不能改标 Replay，policy renewal/revoke 后重开。
- `pinned_readback_binds_full_memory_and_refuses_memory_successor`：源支持摘要不包含的完整 Memory 字段仍受 pin 绑定，原 Memory successor 的拒绝语义保持。

最终 `just fix -p codex-hepta-memory` 和 `just fmt` **未完成**。没有将源码审阅、计划命令或测试夹具记作原生运行成功或真实用户授权。

较早 desktop 作业 `1a241b4c578-e37d-a439` 通过了原 `scripts/format.py` 的 scoped Rust formatter，耗时约 0.975 秒，exit 0。该记录对应更早快照；之后增加 host 认证说明、修正 Memory successor 用语及 Vec-to-array fixture。`format/format_receipt.json` 保存其确切哈希，不能证明当前四文件已完成最终 `just fmt`，也不是编译/测试。云端缺少 `just` 的原 exit 127 记录同样保留。

## 原生准备与恢复失败原记录

唯一准备作业为 desktop `1a241c0c8aa-e37d-a59c`，原 key 为 `hepta-owner-readback-7b43-3a1d-prepare-v1`。650135 字节 packet 和 10275 字节 runner 已以 create-only 方式上传并核 SHA；本目录只保存身份和回执，不重复打入基线已有 33 个文件、packet 或 cache。

该请求的 `prepare` 分支只归档原干净 HEAD、构造并核验精确 7b43 全树、覆盖本次四文件、运行 scoped formatter、写源码 manifest。**它不会调用 test/build，也不会自行转入 test/fix。** 准备限单 CPU、4 GiB、120 秒；拟测试另限单 CPU、4 GiB、2 workers、600 秒。

原 launch 返回 `launch_unknown`。同 key 查询返回 `reused=true` 和同一 job；status/read/wait 报私有 job 目录不存在。官方 service status 对精确 runtime/prepare unit 的 system/user scope 都报告 not-found；精确 prepare/source-freeze 产物路径不存在。这些只证明观察时没有找到，不能证明原请求从未执行或已经结束。

root 授权后，只对这个准备 job 调用了官方取消接口；返回 `cancel_unknown`、`termination_confirmed=false`、`status_authoritative=false`。后续 status 仍无法定位 job。完整原始返回与请求在 `native/`；没有删改成成功结果，没有新 key 重发、改 registry 或任意 PID 信号。测试 stage 从未请求。

mac 的另一次只读检查 job `1a241c43261-e37d-a5e7` 已权威 succeeded / exit 0 / output complete。仅检查已知目录 `/Users/qianqi/work/hepta-reviewed-publisher-20261203-3f50` 及其标准 target；该位置没有 Git checkout、Cargo manifests 或 Memory target。没有扩大搜索、复制 cache 或启动 mac 构建。

## 为什么只保存分支

对 7b43 的全部 75 个 workflow 做了触发器读取。普通拟定 review 分支的纯 push，不创建 PR、不 dispatch，不匹配任何 push workflow；没有 create/workflow_run 触发器。`CI_CONTRACT.json` 保存所有 workflow 的源码身份及精确 push 条件。

分支 push 的限定只有：`main`；`**full-ci**`；`work/automation-taskflow-durable-causal-chain` 加路径；`integration/single-main-20260922` 加各自 workflow 路径。其余四个发布 push 只匹配 tags。拟定 review 分支不匹配这些条件；这是对固定提交的 Actions 源码合同检查，不是一次 CI 执行。

纯四文件若开 Draft PR，`blocking-ci` 没有 Draft 排除，且会进入四个 40 分钟 Cargo 分片。用原 selector 只读取基线和候选 Git tree 得到 143 个包，分片为 36/36/36/35，Memory 在 shard 2；`ci/four_file_plan.json` 是规划结果，不是测试回执。其余自动 architecture convergence 还会运行。加入本 qualification 后，未知 qualification 路径又会使 full-repository fallback 生效；不能把纯四文件选择范围外推到完整分支的未来 PR。

`hepta-consolidated-source` 也不是现成的单包手动门禁：唯一 input 是 `full_qualification`（dispatch 默认 true），没有 package/base/head/timeout 参数。手动事件没有 PR base 或 push before，传 false 仍走缺少 exact base 的全部 workspace fallback。它有 60 分钟 workspace job、45 分钟 qualification job及额外 sandbox/OS/product jobs；还含 256/16384 条 Memory perf。它的 fmt 是 check，Clippy 不是 `just fix`。本轮没有调用该 workflow。

## 实际后续单包入口

先取得原 runtime 对同准备 job 的权威终态或正式恢复，重新核对完整基线、候选文件哈希和实际缓存，保留每次原始失败。不要把同一未知请求换 key 重发。

准备完成、源码身份核实后，在同一已验证 checkout 的 `codex-rs` 目录、原 Rust 1.96.0 与缓存环境下，执行原项目入口：

```sh
just test -p codex-hepta-memory --locked --offline --test-threads 2
```

运行保持单 CPU、4 GiB、2 workers、600 秒上限。原缓存 locator 是 `/home/qian-qi/hepta-cell-history-3f50-cold-target`；`CARGO_TARGET_DIR`、`CARGO_BUILD_TARGET_DIR`、`CARGO_BUILD_BUILD_DIR` 都指向它，`CARGO_INCREMENTAL=0`、`CARGO_PROFILE_DEV_DEBUG=0`。不复制缓存、不先编整个 workspace。

先保留测试权威终态、完整日志和全源码 manifest；仅在该单包测试成功后执行：

```sh
just fix -p codex-hepta-memory --locked --offline
just fmt --base 7b43fe820cd4c4498faf31cbe0d0b3a69c7d37d4
```

显式原 base 保证候选已提交到 review 分支后仍格式化这四文件，而不是对当前 HEAD 的空 diff 做检查。按原 AGENTS 不在 fix/fmt 后重复测试；任何源变化及格式结果须留存，不能冒充测试覆盖了另一个源码快照。

## 尚未跨越的 owner 边界

pin 仅证明读取边界上重新得到相同观察；返回后仍可撤回。它不是训练全过程锁、durable training admission、ModelUpdate lease、发布/adoption 权限或机器遗忘。跨 Memory / ModelUpdate 的 durable intent 原子边界仍需要原 owner 的有界本地 fence、锁顺序和崩溃/撤回语义；不能靠改 digest 或外部 wrapper 宣称闭合。未来 Memory 序列化形状变化须明确版本/迁移，历史 pin 继续 fail closed。

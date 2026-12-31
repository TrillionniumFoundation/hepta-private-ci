# 715 编译修复后的 Agentd 27 项独立资格

## 固定对象

生产源 `6b2307479b6213e1b64a1da1e2cd11a25d4557c6` / tree `67ef4ff363e7fc6d44c7c8434d7dc64567819ee0` 已纳入精确两行修复：`external_mcp_public.rs` 的有界 JSON helper 采用 crate 内可见性，`external_mcp_capture.rs` 的 namespace 使用原 Digest32 Display 的规范字符串。对应 blob 为 `a02afd4c43a7dc05eb519d684e13a74c42118948` 与 `76099c2a5e981b850c915afc18bb81713c3317da`。不新增 Serialize 到核心摘要类型，不改权限、MCP effect owner、Memory 或测试断言。

资格源必须直接以此生产 commit 为唯一父，仅新增本请求中的 5 个 CI/说明文件。旧完整 workflow/runner、715 独立 workflow/runner、nextest profile、工具链和两 locks 保留原 blob；不会改变已失败的 715 对象。本请求冻结时尚未激活、0 新 Rust 测试。

## 为什么本对象是 27 项

原 `715eeac661dd2f7ecabdb610117ea41c7b3f591c` / run `52906582492` 的 4 个 Neuron parser 测试实际通过，完整原件在 `50468ca52df88861fd010bb0abc007dd6d8883b8`。该 run 整体仍为 failure，因为后四个 Agentd 目标编译失败、27 case 未执行，fix/fmt 未开始。

已实际逐层读取 `1c8fd07...` 和 `6b230747...` 的 Git tree：整个 codex-rs 顶层只有 hepta-agentd subtree 发生变化；其他 workspace 项及删除集保持相同。Neuron tree 为 `6421a05f4d1aa398ccacced3112241e5f04eb725`，types 为 `a950cb0663a2648f951393742f86e788a82e2e71`，artifacts 为 `80ce8cd91b1aa7f534b9eb1b0f34507e2a53730c`，两端均一致。旧 715 编排源码和 workflow 也全文与旧 pin 一致。这项源对照用于限定受影响复核范围，不将两次 source/run 拼成一次 31 项通过。

因此本对象只安排同源 CLI build + 受影响的 **27 项**：

|目标|精确顶层数|
|---|---:|
|external_mcp_cell|4|
|native_q24_encoder（完整该 integration target）|18|
|external_mcp_cell_adoption|4|
|native_public_mcp_projection|1|

每组全部名字在 REQUEST 和 driver 的 TEST_CASES 中固定。历史 parser4 只保留其原 source/run 身份；本 run 的记录明确 `prior_parser_reexecuted=false` 与 `new_source_parser_tests_claimed=0`。

## 实际执行契约

先用原锁构建 `cargo build --locked -p codex-cli --bin codex`。它是 build、0 tests。成功后测四个完整目标，每次使用本对象刚构建的原实际 CLI：

```text
env HEPTA_COGNITIVE_TEST_CODEX_EXE=<same-source CLI> just test --locked -p codex-hepta-agentd --test external_mcp_cell --test-threads=1
env HEPTA_COGNITIVE_TEST_CODEX_EXE=<same-source CLI> just test --locked -p codex-hepta-agentd --test native_q24_encoder --test-threads=1
env HEPTA_COGNITIVE_TEST_CODEX_EXE=<same-source CLI> just test --locked -p codex-hepta-agentd --test external_mcp_cell_adoption --test-threads=1
env HEPTA_COGNITIVE_TEST_CODEX_EXE=<same-source CLI> just test --locked -p codex-hepta-agentd --test native_public_mcp_projection --test-threads=1
```

CLI 全字节身份在每次目标之前和之后检查；旧运行的二进制不会用于本 run。build 失败或 CLI 变化即阻止依赖它的目标并记录未开始。独立目标若出现断言/编译失败，原日志仍保留，全部资格门失败，不能用另一个目标通过掩盖它。

Ubuntu 24.04、Rust 1.96.0、nextest 0.9.103、just 1.51.0、uv 0.11.3 沿用原支持流程，包括原 checksum-verified V8 archive/bindings、原完整 workspace 与本次实际 CLI 构建。原 local profile、重试规则和单测时限不改；setup/所有阶段/fix/fmt 共享原 6600 秒，上层 job 120 分钟。不会人为延长测试来凑持续时长。

源、父、tree、精确五个新增文件、原 helper/default/blob 必须匹配。named_cases 的完整函数沿用 65518 的实际 slow 修复，逐个精确 binary/name、唯一 RunID、官方 Summary、完整 raw log bytes/SHA256 校验。官方 first-attempt SLOW 可接受，重试、失败、缺失、重复、无关名字、零测试和变化源码均不接受。14 个 Python 编排控制独立保留原执行结果，不算 27 个 Rust case。

## 最后一次后处理及证据

全部实际 build/27 项门成功以后，沿原范围运行：

```text
just fix --locked -p codex-hepta-neuron -p codex-hepta-agentd -p codex-hepta-infer-worker-host -p codex-app-server-client
just fmt --base cd2e213602ab13db218fd2ca5eb43e29c934fc1c
```

原 base 包含此前 42ca client 变化；不改 formatter，不以 HEAD 空范围替代。保持原已审 runner 的后处理顺序，每个命令的失败独立留存。后处理不再派测试；修改字节与原受测对象分开记录，不能继承原测试通过。完整所有 stage raw logs、失败/未开始记录、CLI 前后身份、SOURCE/locks、SUMMARY、POSTPROCESS.patch 与工具版本通过 always artifact 保留。没有自动 commit/push。

本对象与 bundle-only journal 的 `525e873...` / run `52912415100` 完全分离。即使未来本对象通过，也不关闭双 owner 持久采用、真正跨进程恢复、foundation 质量或奖励结算缺口；旧 715 failure、403 failure 及 model-only 权限边界仍按各自原件保存。

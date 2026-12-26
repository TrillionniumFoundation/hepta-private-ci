# Native → Memory recovery-v2：格式化与独立 CLI 夹具来源核查

本记录固定两种不同的源码身份：本次待测的 Native → Memory / Agentd / App Server 库，以及作为隐藏 exec/fs helper 可执行文件的另一份已从源码构建的 Codex CLI。没有把后者说成本候选编译产物。这里尚未运行五项 Rust 测试，也没有执行该 CLI、访问真实 provider 或采集用户轨迹。

## 1. 本次候选的实际源码身份

| 对象 | 固定身份 |
|---|---|
| 权威基线 commit | `61361a05ab7e5f57e301d2472ac258a83ff66c62` |
| 完整基线 tree | `56200b8084bbf7c3db77c147102a39553fc69ccb` |
| desktop 原生 checkout 的合成 HEAD | `80f312f6a7861fb322c48a112d1450eaa3b7c8f0`；完整 tree 与上行相同，不冒充原 commit |
| 8 源变更、格式化前完整 tree | `7c2c8c5d82e1fc37a68c55fc8156b9dca800db93` |
| 单次 `just fmt` 后完整源码 tree | `2e77f19bed3e5a4b8c5c7d23d6ac62c1dd7e8881` |
| 格式化后 8 源 manifest SHA256 | `09b744b5176e68b0ee69ab8df293c17788c9e18f711e04288f5f529aadd0d9c6` |

本地 checkout `/tmp/hepta-native-memory-recovery-5362-v2` 使用真实 `61361…`；desktop `/home/qian-qi/hepta-native-memory-lock-5362-v1/source` 使用合成 HEAD。两边已实际核对格式化后完整源码 tree 相同。资格文档不包含在该 8 源 tree 中。

原 native format 作业为 `1a243df5364-e37d-cb74`，单次真实命令是 `/usr/bin/timeout --signal=TERM --kill-after=5s 240s /home/qian-qi/.cargo/bin/just fmt`，工作目录为上述 desktop checkout 的 `codex-rs`。实际 exit 0，formatter wall 为 `0.8351033970247954` 秒，controller wall 为 `1.3340204551350325` 秒，cgroup 上限 1 CPU / 512 MiB。没有编译、测试或访问共享 Rust target。

只有 `native_turn_capture_tests.rs`、`native_turn_memory.rs`、`native_turn_memory_document.rs`、`native_turn_memory_tests.rs` 的字节发生格式化变化。另一名审阅者以纯格式 patch 逆向重建四份原件，逐项核到原 `ef45…` manifest；差异为换行、尾逗号、import 顺序以及等价闭包 block，没有改变调用、比较、域、预算或断言。独审附录 SHA256 为 `e58082a686e108f58d0bda92004628711ef4ecaba30a97c628e0391bd31c2c93`。这份附录晚于 formatter 作业，不能倒算作其输入。

格式证据均在 `/home/qian-qi/hepta-native-memory-format-5362-v1/`：

| 相对文件 | SHA256 |
|---|---|
| `evidence/result.json` | `b92757c0511d18eb9bcb38aaf919947632f1525e6de1f4344bbd1af025752d46` |
| `evidence/initial-format-only.patch` | `9276e3baa5704cf3e1e999999f702ba99feb8d66cc176f581741fb73b90a556d` |
| `evidence/complete-candidate.patch` | `0be198154a7269cdcd6c84e8c1ec040e0110922f8a854155724ab3b004e66bac` |
| `FORMATTED_NATIVE_MEMORY_SOURCE_PACKET.tar.gz` | `a5036f92d3878a8b0665e6cc2d4200dc44304f7105f617654afe2b5044fafbfd` |

## 2. 原 physical fixture 真正要求什么

已逐读本候选 `codex-rs/hepta-infer-worker-host/src/native_app_server_tests.rs` 的 `real_agentd_worker_accepts_fresh_context_and_rejects_final_use_tombstone`，以及真实 `61361…` 下列生产辅助路径：

| 代码落点 | 实际约束或用途 |
|---|---|
| `native_app_server_tests.rs`，测试中的 CLI resolver | 优先使用 `HEPTA_COGNITIVE_TEST_CODEX_EXE`；否则 Bazel runfiles 或 `cargo_bin("codex")`。注释明确要求真实 source-built CLI，禁止把 Rust test harness 当作 Codex。 |
| `hepta-agentd/src/test_support.rs::CognitiveTestHost::start` | 路径必须 absolute；canonicalize 后必须是 regular file。没有与本候选 commit/tree/build identity 比较的要求。其固定基线 blob 是 `ac7ba596d49ed5fad98f7a33a9066e71a6ffddef`，文件 SHA256 为 `bfb74f04b83fae7c30f96b2d3d24a1a4d2a76122a092207a26d273fa2340c76b`。 |
| `hepta-agentd/src/test_support.rs` → `app_runtime.rs::run_app_server` | 真正的 Agentd control socket、SQLite cognitive owner 与 App Server 在当前测试编译的库中运行；CLI 路径只以 `Arg0DispatchPaths.codex_self_exe` 传入。 |
| `app-server/src/lib.rs::run_main_with_transport_options` | 将该路径传给 `ExecServerRuntimePaths::from_optional_paths`；这里运行的是当前候选 App Server 库。 |
| `exec-server/src/runtime_paths.rs` | 保存用于隐藏 helper 的 absolute executable 路径；没有源码 SHA 对比。 |
| `arg0/src/lib.rs` | 显式 `--codex-run-as-arg0-exec-helper` 与 `--codex-run-as-fs-helper` 分派到实际 exec-server helper。 |
| `cli/build.rs` | 确有编译身份生成机制，但上述 fixture/路径解析器没有读取或比较它。其存在不能替代本次原始构建记录。 |

因此，本门可以固定一个有成功源码构建证据的独立 CLI 夹具；不必为了证明本候选 Memory adapter 而重建另一份约 538 MiB 的 CLI。这个结论来自现有 fixture 的真实接口，不是修改或放宽测试条件。跨版本运行兼容性仍须由第五项实际测试来证明，静态检查不预报成功。

## 3. CLI：当前字节、原 manifest 和真实成功作业

当前可执行文件：`/home/qian-qi/hepta-cell-history-3f50-cold-target/debug/codex`。

| 属性 | 已核值 |
|---|---|
| 大小 | `563911592` bytes |
| SHA256 | `b4e7070b4ac49f402fa5d11c326ed74ede2484460449da60d2f911cf5b039784` |
| 文件版本 | `2050:49977768:563911592:1796428670524103987:1796428671143820483` |
| mode / hard links | `0700` / 2；另一个链接位于同一个旧 target 的 `debug/deps/codex-5ed13a86a93d87c5` |
| ELF / 宿主 | x86_64 ELF64；宿主 x86_64、glibc 2.39；解释器 `/lib64/ld-linux-x86-64.so.2` 存在 |

只读核查没有运行 `codex --version` 或其他 CLI 子命令。使用 ELF 元数据和 `ldconfig -p` 检查了 `libssl.so.3`、`libcrypto.so.3`、`libgcc_s.so.1`、`libm.so.6`、`libc.so.6`、动态加载器的实际文件存在。文件可执行且依赖可找到只是启动前条件，不是测试通过。

原成功构建目录为 `/home/qian-qi/hepta-q3-authority-import-binary-build-3f50-evidence-v2/01-build-binaries/`，原源目录为 `/home/qian-qi/hepta-q3-complete-3f50-source-v1`。对应事实链：

| 原始对象 | 固定内容 |
|---|---|
| 成功 job | `1a243e0cbe3-e37d-cb8b`；本轮再次通过原 runtime status 读取到 `succeeded`、exit 0、日志完整、未超时 |
| 原命令 | `cargo build --offline --locked -p codex-cli --bin codex -p codex-code-mode-host --bin codex-code-mode-host` |
| 原命令 wall | `4.289085441967472` 秒；这是已有缓存上的成功增量命令，不是全新冷构建耗时 |
| `receipt.json` SHA256 | `c245df4ffae158556ff3672ebb5ee93412c63e22aec2cf5ee125d601dec1d850` |
| `COMMAND_TERMINAL.json` SHA256 | `c0bfa3460ca1e54c0a16a716055bfa08da539b35de94db08ad700fcaed7aacb1` |
| before/after manifest | 各 `812320` bytes、`10337` 条，两个 `.json.gz` 的 SHA256 均为 `4f47ece1064b293e9f66074a8457cb4225243b6d9b6486cd2c4115374b186964` |
| 原 input digest | `652ab2c60a85ccb949bd7a509fa5545f4de25bf3a6ddf65bcf5a932611a70529`，before/after 相同 |
| 原构建 controller SHA256 | `d83c56e2f268117a34e5ae8dbb92db88ba6cf13065b5c1c96e986817ffce8390` |

本轮独立读取并核对了这些原件 SHA，按原 controller 的 `json.dumps(value, sort_keys=True, separators=(',', ':')).encode()` 算法重算整个 manifest digest，确实等于 `652ab2c6…`；不是仅相信 receipt 上的一个字符串。原 receipt 的无变更、无缺失、无 postcheck error 和成功构建状态也分别核过。当前可执行文件重新完整读取后的 SHA，与成功 receipt 中的 `binaries.codex.sha256` 相等，读取前后 fd/path metadata 稳定。

作为历史上下文，较早成功 build job `1a2437c7321-e37d-c2ea` 的原 receipt SHA256 是 `96b52b190fce851d7ce6ae39259034b63cf738100856b2edf0303c8541178519`，当时 input digest 为 `6d8ff1fb6bcc2399fc290a8a98d0620e881df517fccf429c658866d9b174adba`，CLI 字节相同。更早两个超时和后续旧 worker 测试失败保留原结论；没有把它们改称成功，也没有继承旧 worker 测试资格。当前成功增量 build 并未声称测试运行过。

新只读验证作业 `1a243ec4d6d-e37d-cc19` 实际 exit 0，耗时 `1.9597620964050293` 秒，未执行 CLI、Rust build 或测试。其结果在 `/home/qian-qi/hepta-native-memory-format-5362-v1/evidence/cli-provenance-verified.json`，`63839` bytes，SHA256：

`3b3a29c0c682b8f7a87ee67292d59c79e95988d629f9d5025b65b46eab065b7c`。

验证脚本为同目录父级的 `cli-provenance-verify.py`，`7263` bytes，SHA256 为 `e3f2226ad6cba83f8f438c6be1dbd8517419570d67f9e056021508a917b1780e`。结果保存了原成功 runtime status、完整 112 项选定文件对比和共享库静态存在性。

## 4. 明确不同源码，而不是推定全闭包相同

用原完整 build manifest 与真实 `61361…` 比较了全部 `exec-server/src`、`arg0/src`，以及相关 Cargo/CLI/fixture 文件，共 112 项，其中 110 项相同。两项不同为：

| 路径 | `61361…` SHA256 | CLI 原构建 manifest SHA256 |
|---|---|---|
| `codex-rs/app-server/src/lib.rs` | `26c1eb1dd56d624fd700f4a4ea32efe40aa195dc087293d0114cb9922decd9e3` | `cad4cb21508ac7f950e61b7d2c7e4d189424d83d6bc847100d8d82fb30b1dddc` |
| `codex-rs/Cargo.lock` | `fb44c80635050e54d2afa5a6bef3412be804b7f83585c683f3c111cb45e0b1d2` | `e3a0e98332ecd6b264de31162a470732c02e6315ca915070b373f171aa7a9218` |

这 112 项比较只界定核查范围，不能推出完整 CLI 或全部第三方依赖与 `61361…` 相同。CLI 原 build identity 用完整原 input manifest/digest 表示；其当前 origin checkout 的 HEAD 和工作区后来可能变化，不能反向充当历史构建证明。本候选还另外添加了 Memory/Paths 两个直接依赖，当前候选 Cargo.lock SHA 是 `e70cac377a215c76d0442dfde0db0c5cff0ace1069a35fbb2ebf3aeef55285c7`，也不会与 CLI 的原 lock 混用。

## 5. 后续一次 native gate 的边界

目标仍是 `NATIVE_GATE_PLAN.zh-CN.md` 中精确四项新增 Memory 回归和一项原 physical test。通过现有 `just test`、原 `NEXTEST_PROFILE=local`、`--retries 0`、`--test-threads 1` 执行，不改全局配置、不使用新的全 workspace gate。

第五项用 `memory_tests::assert_capture_memory_round_trip(&captured)` 复用同一次实际 private `NativeObservedTurnV1`，随后原 provider request 数量为 1 的断言保持不变；它没有为了 Memory 验证新增 provider 调用。此次 gate 的 source-built CLI 以以上原成功来源固定，运行前后必须保持相同 SHA/文件身份。不会把通过的 Memory 冷读反序列化当作新物理观察，也不会授予 ModelUpdate、first-Decision relation 或链上奖励能力。

在 root 结束其当前全部原生 gates/final 并正式交接唯一 target 前，本 agent 只准备 controller 和精确环境/资源记录。实际运行后必须收取新鲜原 JUnit，检查精确五个名字、5 passed、0 failure/error/skipped/retried，保留实际命令、完整有界日志、前后完整源码与 CLI 校验。不因报告路径猜错重跑测试；不把这个预检记录称为 Rust 已通过。之后仍需按仓库要求做 scoped fix 与最终格式化，机械修改不重新跑同组已通过测试。

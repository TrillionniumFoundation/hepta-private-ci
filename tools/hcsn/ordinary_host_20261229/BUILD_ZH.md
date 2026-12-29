# 离线构建记录

只在新建的隔离副本中检查两个生产库。未连接实际签署人、原生模型、观察端点或用户会话。完整的本地日志可能含临时目录和开发环境路径，只保留行数、摘要与去路径的必要诊断。源码检查和流程准入分开记账。

## 可核验的输入

| 阶段 | Git 树 ID | Rust 目录内的文件数 |
|---|---|---:|
| 可复用历史树 | `0cf15ef38da5904b6c2c99cb7488fc75324a4201` | 10,423 |
| MAIN | `d28c1cb6dd5b5c2b747b436f37166d7a1e985013` | 10,431 |
| LATEST | `943bbe1ad909bef56b2cd645e038f1c41473aeae` | 10,443 |
| A | `bdefc92292da3563696e515328e2e194f60447d2` | 10,448 |
| C | `a1fbd3eeb9e3ca77106635799b10ad541c01bb4c` | 10,449 |
| F | `1a42eb2271b900555c1e88ba2fa998d6cd548280` | 10,449 |
| G | `2acbf83bfe1fa85411c4beec2d569c2e0bc06804` | 10,449 |

`overlay.json` 给出两次上游增量、所需补全对象的公开相对路径和输入 ID。按 Git blob 校验每个对象，再按写入的树复核 MAIN、LATEST 和候选。原 Git 缓存只读，离线目录只还原 `codex-rs` 及必要的三个上层文件。

- `.cargo/config.toml` 对应 `997a73ad9294548674ff7c9dd8f2b0fb8e38c00f`。
- `docs/modules/MODULES.json` 对应 `e4a5965a06b0af917130bd929158e714684a91bc`，60,117 字节。其 SHA-256 为 `be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5`。单独按 LATEST 核对。
- `apps/hepta-ui-shared/chat_transport.rs` 对应 `05bd5e8f1ed33ba98d1c0eaddea0157e72a8fc6a`，8,938 字节。完整清单见 `d/roots.json`。

## 发现与处置

1. 首轮 A 已重建并通过 Rust 1.96.0、Cargo 1.96.0、离线元数据和指定双包依赖树的检查。只带上层 Cargo 配置的 A 首轮检查退出 101。`hepta-fleet/src/module_catalog.rs` 第 15 行通过 `include_str!` 读取 `docs/modules/MODULES.json`，但这份文档位于 Rust 根之外。当时的筛选器只列两个目标包内错误，结果为空，未能显示该依赖错误。
2. 追加的 `d/upgrade.py` 只向同一隔离目录补入这份固定文件，且验证上一版与目标树。A 到 C 只改动 8 个相对路径。改进的日志筛选同时包含依赖包的 Rust 错误。保留原始 `check.log` 和原构建缓存，新日志独立创建。实际扫描 10,449 项树中的普通 Rust 文件，只发现一处直接使用双引号、以父目录起始并越过 Rust 根的 `include!` 系列字面路径。该扫描不覆盖宏拼接、生成器、任意构建脚本或运行期依赖。
3. C 开始编译时还缺 `hepta-matrixd/src/chat.rs` 第 17 行通过 `#[path]` 指定的 `apps/hepta-ui-shared/chat_transport.rs`。同一次作业在编译到该依赖之前补入已核对的源码，C 双生产库检查退出 0，共 1,071 行日志。没有记录另一次缺该文件的 C 编译失败。为让冷启动有完整输入，重建命令改为先用 `d/catalog.py` 核对并补齐三项上层依赖再开编译。扫描覆盖双引号中以父目录起始的普通路径文字，实际命中两条，见 `receipts.json`。仍需逐一确认命中与构建的关系。
4. 在缩小到固定源码的临时副本内，验证了增量补丁应用、重复调用、既有日志与缓存不变、文档及 Rust 文件漂移拒绝。该试验只替换缩小样本的期望树 ID，完整目录的 ID 另由实际应用记录确认。

## 重建命令

优先用完整 LATEST 临时检出配合 README 的 `--diff`。如复用另一份已含上述历史树及足量 blob 的只读 Git 对象库，使用下面的重建过程。四个源码目录依照 README 的固定提交。SOURCE 指向只读 Git 缓存，NEW 是尚未存在的临时目录，三个脚本路径也需为新路径。要求本地已装 1.96.0 和锁定的 Cargo 离线依赖。脚本不下载依赖，不发起实际服务请求。构建仍会调用项目及依赖的正常构建脚本。

```sh
python3 -B d/verify_update.py "$MAIN" "$ROBUST" "$RSI" "$LATEST"
python3 -B assemble.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" --output "$RESTORE"
python3 -B d/upgrade.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$UPDATE"
python3 -B d/catalog.py "$LATEST" "$CATALOG"
python3 -I -B "$RESTORE" restore "$SOURCE" "$NEW"
python3 -I -B "$RESTORE" probe "$NEW"
python3 -I -B "$UPDATE" apply "$NEW"
python3 -I -B "$CATALOG" apply "$NEW"
python3 -I -B "$CATALOG" check "$NEW"
```

复核历史失败时可在 apply 前单独执行 `python3 -I -B "$RESTORE" check "$NEW"`，预计缺文档，退出 101。直接用 `c/candidate.py --installer` 重建 C 的隔离副本时只需执行 CATALOG 的两条命令以补依赖及编译。完整 LATEST 临时检出自带全部三个上层文件，无需使用此增量工具。每轮构建采用同一离线命令，单线程，禁用编译器增量模式，保留 Cargo 的依赖产物缓存。

```sh
cargo check --locked --offline -j 1 --lib -p codex-hepta-agentd -p codex-hepta-infer-worker-host --message-format=short
```

## 逐步复核 F 和 G

从已经恢复的 C 版隔离副本继续。F 及 G 安装器都要核对原目录指纹和上层文件，再按索引应用差分，最后确认目标树。每个构建日志均只创建一次，重新执行相同构建时使用新副本。只需 G 时可跳过 F，生成 G 的命令加 `--previous c`。

```sh
python3 -B f/recheck.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$F_JOB"
python3 -I -B "$F_JOB" apply "$NEW"
python3 -I -B "$F_JOB" check "$NEW"
python3 -I -B "$F_JOB" tests "$NEW"
python3 -B g/integrate.py "$MAIN" "$ROBUST" "$RSI" "$LATEST" "$G_JOB"
python3 -I -B "$G_JOB" apply "$NEW"
python3 -I -B "$G_JOB" check "$NEW"
python3 -I -B "$G_JOB" tests "$NEW"
python3 -I -B "$G_JOB" suite "$NEW"
```

`check` 检查两个生产库，`tests` 追加 `--tests` 检查测试目标的类型，两者均不运行测试程序。`suite` 在 G 的实际 `codex-hepta-agentd` 包上执行离线 `cargo test --lib`，只传入 `g/G.json` 中的 20 个精确测试名并要求单线程。除进程退出 0，还要求每个名称恰好通过一次，且通过集合与清单严格一致。组件检验和真实包试验分别记账，前者不能代替后者。

## 已观察到的构建结果

`receipts.json` 汇总真实试验的去路径记录。此前的 `result.json` 只描述 A。退出码 0 仅表示相应命令通过，不能推出所有测试、全工作区、实际部署或普通请求链合格。编译器输出行数含依赖诊断及警告，不能当成测试数量。

| 尝试 | 命令范围 | 退出码 | 结论 |
|---|---|---:|---|
| A | 两个生产库 | 101 | 因缺根文件停止，不能判断 A 的类型是否完整正确 |
| C | 两个生产库 | 0 | 同一作业内补齐外部模块后通过 |
| F | 两个生产库 | 0 | 具有队列关闭错误反馈的版本，三个上层文件均按摘要预验 |
| F | 两个生产库及测试目标的类型检查 | 0 | 通过，未执行测试二进制 |
| G | 两个生产库 | 0 | 令牌计价和独立队列容量检查均已在实际生产库中通过类型检查 |
| G | 两个生产库及测试目标的类型检查 | 0 | 通过，未执行测试二进制 |
| G | 实际 Agentd 包的 20 个精确测试名 | 0 | 执行并通过 20 项，名称集合严格匹配，零失败 |

G 的正式包测试在固定 609a Rust 树叠加 G 后运行。完整日志共 941 行，摘要和精确名称见 `receipts.json` 内 `suiteg`。原包实际执行的这 20 项与 G 的独立组件组有相同试验目标，不能据此声称 40 项独立证据。宿主生命周期、授权端和真实业务请求仍不在该次运行范围内。

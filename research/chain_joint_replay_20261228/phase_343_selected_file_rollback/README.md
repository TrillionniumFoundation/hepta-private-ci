# 本地模型采用、只读文件和回滚

**[已验证]** 公开测试提交 `2881e99bc7ba822ef4abeb30efca517dcc3b97b7` 的树为 `c921d023ee14c019c676a5ed604606614430c7db`。新候选树为 `c9545dcf488403f5c1b5177703973a0a122046d8`。在 ROG 持久卷 ext4 259:2 的独立工作目录中，只改了两个单元测试文件。新增一项通过，另三项本地正向回归通过。开发与暂存预检、包级格式检查、库和测试的严格 Clippy 都通过。生产配置保持关闭。

## 为何需要这个测试

**[已实现]** #322 演练了测试夹具的原子选择文件和持有旧句柄的进程。系统还分别有持久采用日志、驻留选择、完整内容检查的测试。新增用例把现有正式选择入口 `CellAdoptionOwnerV1::with_selected_guard`、冷开后内容解析 `CellVersionContentV2::decode`、只读缓存复查 `verify_cached` 和实际文件读取放在同一条本地路径。采用日志决定选择，测试按完整版本承诺查找事先建立的私有目录。每次读取采用新的日志连接和只读缓存连接，写者在读取回调结束后独立重开并提交下一项决定。

| 日志修订 | 模型代 | 运行环境代 | 基础文件摘要前 16 位 | 新开时已持有句柄 | 回读前代句柄 |
|---:|---:|---:|---|---:|---|
| 1 | 2 | 1 | 057766e555c27276 | 0 | 无 |
| 2 | 3 | 1 | cfc2a117f99f3c69 | 1 | 无 |
| 3 | 2 | 1 | 057766e555c27276 | 2 | 已重新选中初版，复读初始句柄 |

**[已验证]** 选择修订递增，首次与回滚时的版本、内容、基础文件清单和载荷标识均相同，第二阶段各不相同。三次运行环境标识相同。每次都核对模型声明的 runtime 与完整环境闭包，完整扫描含 4 个 32,769 字节文件和 12 个逻辑块，验证会话每次预留 131,076 字节。此数值不表示物理磁盘读量。另有三次新开基础文件和一次重新读取初始句柄，各读取完整三块并调用 `pin.verify_chunk`。两代载荷的 SHA-256 由离线脚本从原夹具的字节规则独立复算。

**[已验证]** 新开文件和所有旧句柄都用系统访问标志检查只读模式。读者保留已打开的文件描述符，以设备号和 inode 比较身份。切换后基础文件与初版不同，回滚后新开文件与仍在打开的初版相同、与候选不同。旧句柄在未获当前选择时只检查元数据。复读旧字节必须已经进入新修订的选择回调。每次结束都逐字节对比 SQLite 缓存主文件和首次读取前的映像。文件身份、读模式、逐块匹配和主文件一致性由 Rust 断言核对，日志只保留版本和读者状态，未导出 inode、主库或临时路径。这个比较不涵盖 SQLite 辅助文件状态。

## 复现

用 Python 3.10 及以上的标准库在本目录执行

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - result.json
python3 -IBO tests.py
```

`selected-files.patch` 是完整两文件补丁。`source.zb64` 依次按 Base64、zlib、JSON 解码，键为仓库相对路径，值是格式化后文件全文。`inputs.xz64` 依次按 Base64、XZ、JSON 解码，含 Git 路径上的树对象、公开测试夹具、构建身份、名单、调用记录及归一化日志。复算脚本检查新旧树之间仅两处变化、测试范围和原生回执。Python 核对不启动 Rust 测试。输出是本地证据的内部一致性记录。

在上述父提交的独立工作树中执行原生重放，预先备好 Rust 1.95.0 和 Cargo.lock 对应的离线缓存

```sh
bash scripts/project-preflight.sh --dev
git apply --check /path/to/selected-files.patch
git apply --index /path/to/selected-files.patch
bash scripts/project-preflight.sh --staged
cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check
cargo clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 --tests -- -D warnings
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::adoption::tests::selected_files::read_only_handles_follow_adoption_and_rollback -- --exact --nocapture --test-threads=1
```

**[已验证]** 新二进制 SHA-256 为 `a31cff51af22894f1874a152029d8d45686a7f0d7b403eceba9bf05a37c29360`。仅核对库测试名单由 1,011 增至 1,012 条，实际单独执行 4 条。其余三条是 `a_retained_child_can_be_explicitly_readopted_after_rollback_at_a_new_revision`、`full_content_roundtrip_reads_actual_model_and_environment_bytes` 和 `cached_snapshot_reopens_shared_chunks_and_switches_back_explicitly`。工具链在项目目录与目标目录工具链记录中均为 1.95.0。工作区外的默认版本为 1.100.0。使用一颗逻辑 CPU 和单任务构建。曾直接对缺少历史 blob 的稀疏源索引生成差异失败，随后从未改动的父副本补入同一对象，只写隔离对象库并验证了反向补丁检查。

**[未解决 / 纯概念]** 父副本有 5,688 个在盘文件，另 36,222 个历史 evidence 路径和 formal、qualification 下 8 个 JSON 只保留索引，未重新验其内容。trillionnium 子树无缺件。测试使用已有公开小文件和本地决定，目录布局是测试夹具。回滚含义仅为持久日志重新选择已保留初版。未实现生产加载器、实时请求或撤销密钥，没有证明已经发出的旧字节能被收回。采用方仍需持有独立的实际使用授权。未涉及跨机器、并发写入、断电、网络、分片、模型训练或性能测量。

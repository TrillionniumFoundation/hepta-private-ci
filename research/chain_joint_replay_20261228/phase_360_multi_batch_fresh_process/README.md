# 360 采用、回滚和重新采用后的跨进程 F32 消费

[已验证] 同一台持久卷主机上的五个独立读进程，分别重开选择日志、缓存和当前版本文件。每个进程在同一次 `with_adopted_version` 回调中，读取选定文件的两个相邻 F32 批次，逐个核对驻留张量的原始位模式。修订 3 的第二个任务没有写入新决定，读回同一修订、历史和原值。修订 4 另行明确采用，选择第 3 代。

| 任务 | 修订 | 本地决定 | 代 | 先后消费的两个 F32 | 所选文件累计读取 |
|---:|---:|---|---:|---|---:|
| 2 | 1 | 初次采用 | 2 | 1.25、−2.0 | 75 字节 |
| 4 | 2 | 采用后继 | 3 | −2.0、1.25 | 75 字节 |
| 6 | 3 | 回滚 | 2 | 1.25、−2.0 | 75 字节 |
| 7 | 3 | 无新决定，再次打开 | 2 | 1.25、−2.0 | 75 字节 |
| 8 | 4 | 重新采用后继 | 3 | −2.0、1.25 | 75 字节 |

## 真实入口与边界

[已实现] 仅在 Unix 测试模块登记并增加一个原生用例。原始公开接口和生产路径不变。测试沿用两代 75 字节静态文件。父进程决定并关闭写者，把独立保留的最低快照、首版和所选 CTS1 标识、TCV2 标识、预期文件身份与任务编号交给子进程。每个子进程使用同一个测试二进制的精确选择器，从独立目录真实重开。父进程核对启动的子进程号与返回标记、单个用例通过及任务输出，并在返回后比较缓存主文件的完整字节。测试以设备号和 inode 核对新打开的只读文件，归档不包含两者或进程号。

[已验证] 持久选择快照与父进程持有的回执一致，新进程验证版本、运行环境、完整版本内容和加载条件。采用前置条件由 `prepare_cached_release_snapshot` 以及 `admit_local_release_snapshot` 检查。进入 `with_adopted_version` 后按选择的精确版本路径打开只读文件，在当前任务和同一截止内执行 `verified_f32_batches`。读者把本次实际返回的 75 字节另外保存在固定数组，完整文件校验成功后用这份单块副本核对 TCV2，再逐批取值，逐位对照 `read_f32`，在返回前重新检查取消状态和截止时间。组对象、文件和读者不离开此次许可回调。每次回调对外只给出测试诊断字段。

[已验证] 读者逐次累加实际读取量，五次消费中所选文件合计 375 字节，交付 10 个 F32。每次分组结果有效字节为 8，读者另有 75 字节校验副本。TCV2 另做一次版本扫描预留，每次分别覆盖 75 字节权重、64 字节规则、27 字节词表、21 字节运行环境，共 187 字节及 4 块。五个进程合计预留 935 字节及 20 块。预留量与文件读取量分别统计。此处没有计量数据库、目录、清单、描述文件、驻留准备及其他系统调用的实际 I/O。

[理论可行] 保持每次选择的单文件输入与单块约束，若有 n 个独立任务且各自只读一次该文件，则文件读取量为 75n 字节。此公式仅适用于本夹具。

[未解决 / 纯概念] 本测试展示合作式本地选择与受控回调。回滚不撤回既往已经复制的数据。测试所有者的父子进程交接不具备跨域独立性，也未验证真实 Hepta 请求、外部权限撤销、FinalUse、主机重启、掉电恢复、生产部署、训练、推理、网络或吞吐。未将此项当成生产或多域验收。

## 证据复算

[已验证] 在本目录用 Python 3.10 或以上标准库执行

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - result.json
python3 -IBO tests.py
```

`source.zb64` 经 Base64、zlib、JSON 解码为两份测试源码路径到全文的映射。`batch.patch` 为两文件差异。`inputs.xz64` 经 Base64、XZ、JSON 解码含父源码、Git 树对象、名单、命令、归一化日志与原日志摘要。复算脚本核对树差异、跨进程任务、日志修订、缓存预算和文件读取量，并根据小夹具重新构造每一版的摘要及 F32 位模式，独立比对旧入口回归的同一版输出。14 项自测仅改动内存副本。封包时首版自测误将未修改的张量库列入两文件增量，触发 KeyError。第二次自测遗漏向检查函数传入已变更的日志副本，触发 read=75 提示。修正两处自测引用后重新核对，Rust 源码和实测保持原样。

公开父提交为 `be3cd7c404918897d789106458623f90a126c6f7`，父树为 `4e522fd27eb8e3012049c660e66b9c0dc6869919`，候选树为 `e72ef809bce72ef4d52233447f89414a33c11798`。库测试名单从 1,016 增至 1,017。本次只执行新用例及 4 项回归，结果 5/5 通过。五次子进程调用均在新增用例内，未重复计数。程序 SHA-256 为 `71f17511c9cdc00b69be894bb00f75fa26d54a7b9133be5b06e5a8b7b289c4ea`。ROG 持久卷 ext4 259:2，单逻辑 CPU、Rust/Cargo 1.95.0、单任务离线构建。父树物化 5,689 个文件，候选增加 1 个测试文件。另有 36,222 个历史证据路径和 formal、qualification 下 8 份 JSON 只核对索引。trillionnium 子树文件完整。开发及暂存预检、包级格式与库和测试的严格 Clippy 通过。用父提交独立副本并将 TMPDIR 指向可写私有持久目录，可重放主要用例

```sh
bash scripts/project-preflight.sh --dev
git apply --check /path/to/batch.patch
git apply --index /path/to/batch.patch
bash scripts/project-preflight.sh --staged
cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check
cargo clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 --tests -- -D warnings
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::adoption::tests::selected_files::process::fresh_process_consumes_adjacent_batches_after_each_choice -- --exact --nocapture --test-threads=1
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::adoption::tests::selected_files::verified_f32_files_match_adopted_resident_values_across_rollback -- --exact --nocapture --test-threads=1
```

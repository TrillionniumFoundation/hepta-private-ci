# 本地文件与驻留张量的 F32 读取核对

**[已验证]** 固定父提交 `23df6c2f4dd36052c767390dbe6e566ee7005c36`，父树 `c9545dcf488403f5c1b5177703973a0a122046d8`。候选树 `15ace45f64b5473bf3adcfa4fadc426062ee2c63`。正式采用回调内的文件读取值和驻留张量读取值逐位相同。新代交换了原夹具的两个固定元素。回滚后重新打开初版，并从仍在打开的旧句柄再次读到初版。六项本地单测通过，包级格式、严格 Clippy、开发及暂存预检通过。没有运行推理、训练、分片、压测或网络任务。

| 日志修订 | 模型代 | 两个 F32 | 小端解码后的位模式 | 已持有并复读同版旧句柄 |
|---:|---:|---|---|---|
| 1 | 2 | 1.25，−2.0 | 3fa00000，c0000000 | 否 |
| 2 | 3 | −2.0，1.25 | c0000000，3fa00000 | 否 |
| 3 | 2 | 1.25，−2.0 | 3fa00000，c0000000 | 是 |

两份文件各 75 字节。初版 SHA-256 为 `81da3aca1d95461c08b01fb6377980071b04dbfe3fdffa82718e36394171bc35`，下一版为 `92cf1a8d1e4595cba09efd24a623314ebd12956f36ed11781786dfe562960c5c`。三次运行环境闭包均为 `e4a85fd9d498bf1056d1f8b533bbd1f184d20d64848af26282c909924a3c3074`。

## 新增内容

**[已实现]** 本包包含一处库增量和三处测试增量。目录前缀为 `trillionnium/crates/trnm-data-availability/src/cell/`。

- `tensor.rs` 新增 `CellTensorModelManifestV1::verified_f32_values`。调用方先按已有资源限额打开并读取完整文件，再传入独立 TMA1 标识、文件编号、张量名、不可变字节片和绝对截止。方法核对 TMA1，复用 `verify_reader_layout` 的完整文件长度、摘要、稠密结构及张量范围校验。返回迭代器直接借用同一字节片，按小端顺序解码目标 F32。每次调用都会扫描整份输入，调用方控制缓冲区和使用期限。
- `adoption/tests/selected_files.rs` 增加从真实缓存取件到读完的 Unix 正向用例。复用仓库内的两元素张量、规则、分词器和环境文件。首次采用、升级、回滚都在持久采用日志中显式提交。每次新开采用方和只读缓存，复查完整 TCV2，准备并准入 CTS1。正式 `with_adopted_version` 回调同时核对新开文件、当前 TCV1、独立 CTS1 与 TMA1 绑定，并调用 `read_f32`。只在该回调内读取权重。基础文件读到有界缓冲区后逐块复核。本夹具的基础文件只有一块。日志打印驻留值，Rust 断言核对从文件独立读取的全部值、数量和位模式。
- `adoption_boundary/tests.rs` 在仅测试模块中提取接受显式字节的后继构造函数。保留旧测试所用的 32,769 字节重复值夹具和既有版本关系。
- `tensor_tests.rs` 使用既有 F32、F16、BF16 混合数据，按名称只取 F32 的两个元素 1.0 和 −2.0。

**[已验证]** #343 的 `base.bin` 是原始字节夹具，不带张量头。这里使用 `release_snapshot/tests.rs` 的既有 `base.safetensors`，只对第二版交换最后两个四字节值。模型代变更时运行环境和文件映射保持固定。进程同时保留不同代的文件句柄。用只读访问标志、设备号和 inode 断言确认换代的基础文件不同，回滚后与初始文件相同。旧版再次被选择后复读此前的初始句柄，其他时期仅查看旧句柄元数据。每次对比缓存主库字节与原映像一致。没有把这个检查扩展到 SQLite 辅助文件。

## 复算与执行证据

在本目录使用 Python 3.10 或更高版本标准库运行

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - result.json
python3 -IBO tests.py
```

`source.zb64` 经 Base64、zlib、JSON 解码是候选四个路径到完整源码的映射。`typed-files.patch` 为四文件差异。`inputs.xz64` 经 Base64、XZ、JSON 解码后包含原版文件、原静态夹具、Git 树对象、两轮命令、归一化日志、名单以及初轮差异。脚本复算 Git 树和文件绑定、固定张量的二进制内容及 SHA-256、逐位 F32 对照与实际选择器。八项附加检查只修改内存中的证据副本。首轮是三文件候选树 `024622307fab719af30b06488bfff96e8edaaaae`，只执行了新增的 Unix 用例。第二轮完善说明、补混合文件用例，重新构建后以最终程序执行六项。两轮单独核对，未将初轮通过累加至最终结果。

**[已验证]** 最终库测试二进制 SHA-256 为 `061677e296eb1aa1d3c20f106873243d9eb975b75017efd132b89df12b947ffd`。名单从 1,012 变为 1,014。实际执行两条新增测试、#343 旧句柄用例，以及既有的权重变更边界、完整内容读回和驻留释放切换回归。具体原命令和选择器在 `inputs.xz64`。ROG 的 ext4 259:2 上使用单逻辑 CPU、Rust 1.95.0、单构建任务和锁定离线依赖。父副本和候选各有 5,689 个物化文件，36,222 个历史证据路径及 formal、qualification 下另外 8 个 JSON 仅核对索引。trillionnium 子树文件完整。

要在上述父提交的独立副本重放新增两条测试，可使用

```sh
bash scripts/project-preflight.sh --dev
git apply --check /path/to/typed-files.patch
git apply --index /path/to/typed-files.patch
bash scripts/project-preflight.sh --staged
cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check
cargo clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 --tests -- -D warnings
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::adoption::tests::selected_files::verified_f32_files_match_adopted_resident_values_across_rollback -- --exact --nocapture --test-threads=1
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::tensor_tests::named_f32_view_selects_only_the_dense_f32_values -- --exact --nocapture --test-threads=1
```

**[未解决 / 纯概念]** 新接口只处理调用方已提供的整份稳定文件字节，未实现任意大小文件的流式读取、运行期授权或生产加载器。使用方仍需保留选择、资源、撤销与使用检查。这里验证的是静态数值输入读取，未验证真实模型输出或改善、并发替换、掉电恢复或运营域独立性。未改生产配置。

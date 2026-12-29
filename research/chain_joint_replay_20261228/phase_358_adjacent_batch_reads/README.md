# 358 一次整文件校验交付多个相邻 F32 批次

[已验证] 同一份 400,080 字节文件、相同四个区间、相同绝对截止下，四次单批调用从读者取得 1,600,320 字节，合并调用取得 400,080 字节，少读 1,200,240 字节（75%）。两组都用持久卷只读文件。新调用保留 262,144 字节有效数据，测试读取的向量容量为 262,144 字节。这里的读取量指 Rust Read 接口实际交给解析器的字节数，不衡量物理盘 I/O、页缓存命中、用时或吞吐。

父提交为 `b1caebb1cd19d7fc6e841bff9b1c29571df25829`，父树为 `29e7c65a8af73df2c650b40e7e0eba790b6f8b39`，候选树为 `4e522fd27eb8e3012049c660e66b9c0dc6869919`。四个文件有改动，分别是张量库、模块导出和两份本地测试。生产开关保持原状。

## 调用和交付

[已实现] 调用者在有效的选择、资源、使用和撤销检查下传入独立 TMA1 标识、稠密文件序号、张量名、半开元素区间、稳定读者和原始截止时间。下例使用现有双值夹具。

```rust
let group = model.verified_f32_batches(pin, 0, "weight", &[0..1, 1..2], &mut file, deadline)?;
for batch in group.batches() {
    for value in batch {
        consume(value);
    }
}
```

只允许同一张量按序紧邻的 1 至 4 批，每批 1 至 16,384 个 F32。四批上限用于控制本地暂存，不改变线格式。保留 `verified_f32_values` 和 `verified_f32_batch` 的原调用接口。后者与新接口共享单次读取函数，上层将紧邻区间视作一段连续字节。原文件解析和校验逻辑逐字节未改。它通过布局、名称、类型与范围检查后，从计算整文件摘要的同一缓冲区依次复制目标交集。整组数据在私有缓冲中，只有 EOF、长度复核、整文件摘要、批次覆盖及最后截止均通过才能交付。调用方不能提前拿到第一批。组内迭代只解码已持有的字节，不重新读文件。结果没有附带未来使用权，应用在消费期间仍须持有各项使用许可。

## 功能回执与边界

[已验证] 用例先把原 100,000 元素零值夹具移交写盘，再分别新开两个只读描述符。夹具固定 80 字节前缀及头部、400,000 字节数据，底层每次至多交付 1,024 字节。每次单批读取都断言累计量，新入口断言文件末尾、实际暂存容量和读取量，释放读者后逐批核对长度和全部元素。实际单次请求的最大值为 65,536 字节。

| 批次 | 扁平元素范围 | 数据区相对字节范围 |
|---|---|---|
| 1 | [16,383, 32,767) | [65,532, 131,068) |
| 2 | [32,767, 49,151) | [131,068, 196,604) |
| 3 | [49,151, 65,535) | [196,604, 262,140) |
| 4 | [65,535, 81,919) | [262,140, 327,676) |

[已验证] 另用 75 字节双值夹具核对顺序。在 `with_adopted_version` 回调内保留原 TCV1 选择、CTS1 准入、TCV2 文件及分块校验、只读描述符身份检查，额外对两个相邻单元素批次逐位比较驻留数据。修订 1、2、3 依次选择第 2、3、2 代，返回 [1.25, −2.0]、[−2.0, 1.25]、[1.25, −2.0]。回滚后新开描述符和先前持有的初版描述符都通过。旧文件仅在对应版本再次被当前选择授权后读取。权限检查和缓存分块检查仍由调用方负责。

[理论可行] 若相邻区间为 [a₀,a₁), …, [aₙ₋₁,aₙ)，合并后应截取数据区内 [4a₀,4aₙ)。顺序扫描块覆盖整个区间且互不重叠。本例五次有效交集长为 4、65,536、65,536、65,536、65,532 字节。端点表按 4(aᵢ−a₀) 拆分，任一范围的长度为 4(aᵢ−aᵢ₋₁)。因此最大暂存数据为 4 × 16,384 × 4 字节。预分配后仅顺序追加，最终长度与容量相等，故本例最大有效暂存为 256 KiB。计入 64 KiB 扫描缓冲，这两项共 320 KiB。最多四个 usize 的有效端点另计，64 位平台为 32 字节。未计头部、布局、清单及序列化、分配器、读者、缓存或调用方收集的输出，未测进程 RSS。

[未解决 / 纯概念] 一次仅覆盖同一张量的紧邻范围。对 q 个可按顺序分组的相邻批次，按每四批一组仍需 ⌈q/4⌉ 次整文件校验。零值大夹具不能单独区分元素次序，非等值双元素用例补充了顺序对照。未测非相邻随机读取、整模型加载、推理、分发、训练、吞吐或网络运行。七项功能通过不能代替生产验收。

## 证据复算

[已验证] 在本目录用 Python 3.10 或以上标准库执行

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - result.json
python3 -IBO tests.py
```

`source.zb64` 经 Base64、zlib、JSON 解码为四份源码路径到全文的映射。`batch.patch` 为四份文件差异。`inputs.xz64` 经 Base64、XZ、JSON 解码含原源码、Git 树对象、名单、命令、归一化日志与原日志摘要。脚本复核树差异、静态数据、批次边界、日志和采用记录。自测仅改动内存副本。编写复算脚本时早期两次对 Rust 多行签名与尾逗号匹配失败，按 rustfmt 的实际签名校正，原 Rust 代码与实测未变。

库测试名单由 1,015 增至 1,016。只执行新用例和六项指定回归，全部通过。程序 SHA-256 为 `5b4c710708587900343864d2a109c9e83ecdd87c48ffe353269faf31c172c56f`。ROG 持久卷 ext4 259:2，单逻辑 CPU、Rust/Cargo 1.95.0、单任务离线构建。物化 5,689 个文件，36,222 个历史证据路径和 formal、qualification 下 8 份 JSON 只核对索引。trillionnium 子树文件完整。开发及暂存预检、包级格式与库和测试的严格 Clippy 通过。用父提交独立副本可重放主要用例

```sh
bash scripts/project-preflight.sh --dev
git apply --check /path/to/batch.patch
git apply --index /path/to/batch.patch
bash scripts/project-preflight.sh --staged
cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check
cargo clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 --tests -- -D warnings
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::tensor_tests::adjacent_verified_f32_batches_use_one_file_scan -- --exact --nocapture --test-threads=1
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::adoption::tests::selected_files::verified_f32_files_match_adopted_resident_values_across_rollback -- --exact --nocapture --test-threads=1
```

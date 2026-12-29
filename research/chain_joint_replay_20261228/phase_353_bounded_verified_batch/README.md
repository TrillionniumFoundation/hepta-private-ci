# 353 有界 F32 批次的文件验收

**[已验证]** 在公开父提交 `4596a61b45f5d7939eceb409ac22701455bed3dc` 上，父树 `15ace45f64b5473bf3adcfa4fadc426062ee2c63`，最终候选树 `29e7c65a8af73df2c650b40e7e0eba790b6f8b39`。只改动张量库和两个本地测试文件。保留上一版 `verified_f32_values` 整文件接口。新增批次入口从持久卷只读描述符读取 400,080 字节，最大单次请求 65,536 字节。通过完整核对后返回 16,384 个元素。最终程序执行 6 项单测，全部通过。生产配置未启用。

## 接口与范围

**[已实现]** 新方法 `CellTensorModelManifestV1::verified_f32_batch` 接收独立 TMA1 标识、稠密文件编号、张量名称、按存储次序的元素半开区间、稳定的 `Read + Seek` 读者与原绝对截止。一次限 1 至 16,384 个 F32。例中 `model`、`pin`、`file` 和 `deadline` 由当前选择及权限持有者提供。

```rust
let values = model.verified_f32_batch(pin, 0, "weight", 1..2, &mut file, deadline)?;
```

现有 `tensor_reader.rs` 的 CachePayloadReader 逐片读取和查验已固定的缓存条目，`seek` 只修改读取位置。`residency/tensor.rs` 的 `read_f32` 从已准入的驻留数据读单个元素。#348 的接口要求完整不可变字节片。本次复用 `tensor.rs` 的正式流式布局解析器。上述旧解析路径传入空的批次参数。需要批次时，解析器完成名称、类型、形状、区间覆盖和实际长度检查，再从送入整文件摘要计算的同一个缓冲区复制目标交集。暂存内容在私有变量中，未向调用方开放写入缓冲或回调。只有 EOF、最终长度、整文件摘要、批次长度及最后的截止检查全部通过，方法才能返回拥有这批字节的迭代器。没有第二次定位到目标区间重新读取。调用者仍须维持普通使用、资源、任务、撤销和选择检查。

**[已验证]** Unix 采用测试在原 `with_adopted_version` 回调内继续检查 TCV1 选择、CTS1 准入、TCV2 缓存和原 75 字节文件的分块身份，保留文件描述符和只读检查，额外从该文件读取范围 `1..2`。新方法用持有者已确认的 TMA1 标识验证本次实际输入。对比同一回调内的驻留 `read_f32` 与原完整文件结果，三次选择的第二个值为 −2.0、1.25、−2.0。回滚时旧初版句柄和新句柄均通过。旧句柄只在当前再次选中初版时读取。另有混合类型文件的 `a[1..2]` 确认为 −2.0。整文件对照和新的批次调用是各自独立的读取。新入口的直接保证仅涵盖一次 TMA1 文件读取，其他授权与 TCV2 检查仍由调用方承担。

## 实测与内存上界

[已验证] 两轮使用同一份原有 100,000 个 F32 的静态零值夹具。初轮由持有整份输入的 Cursor 供数。最终用例先将夹具所有权移动给写文件调用并释放完整缓冲，再打开只读文件。每次底层读取最多交付 1,024 字节，测试记录请求上限及实际累计字节，并在释放读者后检查全部返回元素。以下为最终回执的数字和依据代码复算的交集。

| 项目 | 值 |
|---|---:|
| 前缀及填充后头部 | 80 字节 |
| 稠密数据 | 400,000 字节 |
| 实际累计交付 | 400,080 字节 |
| 本次最大单次请求 | 65,536 字节 |
| 扁平 F32 区间 | [16,383, 32,767) |
| 相对数据区的字节区间 | [65,532, 131,068) |
| 两个命中扫描块分别保留 | 4、65,532 字节 |
| 完成校验后可读取 | 16,384 个元素 |

**[理论可行]** 对已验证的张量数据区 [a,b)，每个 F32 占 4 字节。申请 [i,j) 时先检查 0 ≤ i < j ≤ (b−a)/4 且 j−i ≤ 16,384。目标字节区为 [a+4i,a+4j)。解析器按顺序读取互不重叠的扫描块，覆盖全部稠密区。目标区与各扫描块交集也互不重叠，按序拼接恰好得到原区间，交集长度之和为 4(j−i)。即使一个元素跨块，拼字节后再作小端解码仍保留原位模式。无论批次如何取，暂存的有效数据最多 65,536 字节。加上原 65,536 字节扫描缓冲，两部分最多 131,072 字节。迭代器按需解码，无第二个同尺寸输出数组。

上述为数据缓冲字节上界，不代表整个进程峰值。还需计入已存在的文件头上限 1 MiB、解析结构、模型清单及其序列化、区间列表、分配器、输入读者或缓存和调用方自行收集的输出。区间列表按最多 16,384 个 `(u64,u64)` 条目计算，有效条目最多 262,144 字节。未测 RSS 或页缓存。批次上限是本次库内存决策，不改变任何线格式。

**[未解决 / 纯概念]** 每次取批都扫描整份文件。若连续调用 q 次，文件大小为 L，则读取量依然为 qL。没有验证随机按需读的吞吐和生产效果。跨块大夹具内容恒为零，另用非等值小夹具验证偏移及选择。未运行网络、分片、训练、推理或压力测试。未将该项当作生产验收。

## 复算与重放

[已验证] 在本目录使用 Python 3.10 以上标准库执行

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py | cmp - result.json
python3 -IBO tests.py
```

`batch.patch` 为三文件差异。`source.zb64` 经 Base64、zlib、JSON 解码为三份源码的仓库相对路径到全文映射。`inputs.xz64` 经 Base64、XZ、JSON 解码包含父源码、Git 树对象、名单和命令、两轮归一化日志、首轮差异。离线脚本独立复核两个静态数值文件、主测试交集、代码次序、Git 差异与执行记录。10 项一致性检查只修改内存副本。首轮树为 `7d659f51c8d941d0115e6ccc4a8f249f2ee01ca1`，每轮各执行六项，仅终版计入最终验收。库测试名单由 1,014 增至 1,015。终版二进制 SHA-256 为 `70fd45b882a189245cb2cbd409c9f186bdf79d9b241c7f8ae0e8e53e8e4a0bcb`。

ROG 持久卷 ext4 259:2，单逻辑 CPU、Rust/Cargo 1.95.0、单任务离线构建。每版物化 5,689 个文件，另 36,222 个历史证据路径及 formal、qualification 下 8 个 JSON 只核对索引。trillionnium 子树文件完整。开发及暂存预检、包级格式与库和测试的严格 Clippy 均已通过。使用父提交独立副本可重放两个主用例

```sh
bash scripts/project-preflight.sh --dev
git apply --check /path/to/batch.patch
git apply --index /path/to/batch.patch
bash scripts/project-preflight.sh --staged
cargo fmt --manifest-path trillionnium/Cargo.toml -p trnm-data-availability -- --check
cargo clippy --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 --tests -- -D warnings
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::tensor_tests::verified_f32_batch_crosses_stream_boundaries_in_one_scan -- --exact --nocapture --test-threads=1
cargo test --locked --offline --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --lib -j 1 cell::adoption::tests::selected_files::verified_f32_files_match_adopted_resident_values_across_rollback -- --exact --nocapture --test-threads=1
```

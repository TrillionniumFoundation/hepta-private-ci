# P385 · HTE5 原生入口与收据范围

新模块为 `temporal_trace_anchored`。使用同一个 `39a992754acf646c66c76aba0215ec368e2a2b29` 的库投影，与 `temporal_trace_v2` 及 `relaxation` 一起编入新的临时 Rust 测试入口。没有挂载 HTE3、HTE4 或跨读试验。P380 的 `relaxation.rs` 共 1,875 字节，其前 1,352 字节数值函数原样投影；仅独立控制台入口未作为库模块编译。

预登记原 329 个单测、3 个 P367 用例和本轮以下 4 个新键，共 336 项。排序清单为 30,487 字节，SHA-256 为 `dc1aef19d494c650a4993c9aa952e7df9a278551796504e3dea0a6c98ad03a34`。只选择本轮新增 4 项，过滤其余 332 项。

- `temporal_trace_anchored::tests::spectrum_151_exact`
- `temporal_trace_anchored::tests::arbitrary_partitions`
- `temporal_trace_anchored::tests::coordinate_changes_and_full_width`
- `temporal_trace_anchored::tests::owner_reopens_and_replays`

## 复核方法

在之前的扁平目录中加入 `anchored.py`、`anchored_plan.json`、`temporal_trace_anchored.rs` 和本次原生回执。复用之前已有的 `relaxation.rs`、`temporal_trace_v2.rs`、`base.json`、`driver.py`、`plan.json`、`pre.py`、`extend.py`、`verify.py`。本命令仅离线核对，无需重新编译或访问原数据。

```sh
python3 -ISBO anchored.py --verify anchored.json | cmp - anchored_output.json
```

复核项包括原始源文件及实际投影字节标识、目标 Git 树、111 份库编译输入计数、14 份 infer-core 编译输入与原始收据的一致性、整套注册摘要以及本次选择的精确键和测试终态。只在具备 P366 原始授权输入和只读依赖的 Linux 环境内，才可以另行重放。

```sh
python3 -ISBO anchored.py "$P196" "$P321/target321" --anchored >anchored_repeat.json
```

该试验只计入 HTE5 研究扩展。仅凭登记和回执不能推断工作区 CI、生产升级或模型质量。

## 定向运行结果

[已验证] 四个新增测试全部通过。完整登记 336 项，本次仅运行四项。除这四个之外未重复计算旧键。固定速率表锁定在配置摘要中，重开需要能重新取得该配置。

[已实现] 每坐标保存带符号 80 位段起点、64 位起点时刻、两路 32 位驱动与预测。恒定输入下插入采样帧不会重新量化起点。不同坐标独立换挡。每个事件仍保留自身的输入、序号和前态身份。256 维检查点 6,973 字节，另有 4,096 字节固定速率表。两者合计 11,069 字节，超过一个检查点的 8,192 字节。若强制同时计入预算，上限为 187 维。

[已验证] 同目录用 python3 -ISBO check_anchor.py 与 comparison.json 逐字比较，独立核对三个固定谱测试、预算和短时间序列。细分不改变固定驱动段的共同端点，不能保证每个输入更接近连续时间的实数参考。输出又会影响下一次驱动的闭环任务需要独立评价。

# P390 · 上游时间核与研究扩展共存的原生检查

本项有自己的测试树，与 P389 原上游的 105 个通过项分开。驱动先独立核对上游 `3d15d49f` 的 10 件增量、P366 源目录、原依赖与锁。确认上游 neuron 源树为 `0ca9bb58f76c68bac74128ca8c524cce7d6a21fb` 后，仅在临时目录加入三个文件和相应模块声明。

- `relaxation.rs` 使用 P380 前 1,352 B 的数值实现，去除独立控制台入口。
- `temporal_trace_anchored.rs` 沿用 P385 的 HTE5 实现及四项测试。
- `temporal_trace_coexist.rs` 仅在测试形态挂载，新增两个用例。

新树为 `53461549d7c3461571d050f3215e6de130d42bce`。上游 `temporal_trace_v2.rs` 保持原样，不挂载 P367 同名实验。共存范围是同一个 Rust 库内的两个具体类型。历史读回用例分别开设独立的 owner、日志和见证，不进行枚举扩展、模型训练、身份授权或旧状态迁移。模型和编码器为本地合成夹具。

| 新键 | 正向验收 |
|---|---|
| `temporal_trace_coexist::same_inputs_independent_checkpoints` | 固定宽度 256、相同合成输入，核对两种更新方程的单段与两段整数结果、状态身份及编码预算 |
| `temporal_trace_coexist::typed_histories_after_reopen` | 每种类型完成三次真实 journal 提交，第二帧后重开续算，第三帧后重开，按 2、1 顺序取回历史帧，核对当前头、完整早期状态、模型调用数及文件内容保持 |

离线核对需要 P389 的入口、原始回执与依赖文件，另需 `relaxation.rs`、`temporal_trace_anchored.rs`、`anchored.json`、`anchored_output.json` 和本轮新增测试、计划、驱动与回执。独立数学参考另见 `NUMERIC390.md`。

```sh
python3 -ISBO coexist390.py --verify coexist390.json | cmp - coexist390_output.json
python3 -ISBO compare390.py | cmp - numeric390.json
```

在授权的原 Linux 隔离环境可另用 `python3 -ISBO coexist390.py "$P196" "$P321/target321" >coexist390_repeat.json` 复演。重跑须有 P389 的所有私有原件。该证据不能将研究模块认定为上游默认实现。

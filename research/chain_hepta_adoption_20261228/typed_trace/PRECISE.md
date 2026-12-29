# P381 · Q102 指数时间核独立验收

本次基线仍为 `39a992754acf646c66c76aba0215ec368e2a2b29` 的 Hepta 两库源投影。在全新的 Linux 临时副本中依次追加 `temporal_trace_v2`、`relaxation`、`temporal_trace_precise` 三个模块。前一版 HTE3 的原生回执单独保留，本轮未挂载它的 Rust 模块。

## 预登记

原库单元 329 项和已有 P367 模块 3 项维持原名。P381 新增 4 项正向用例，各用例完整前缀为 `temporal_trace_precise::tests::`。

- `spectrum_151_exact`
- `signed_resume_and_advance`
- `slow_step_and_legacy_view`
- `owner_reopens_and_replays`

共登记 336 项，仅执行新增 4 项，其余 332 项不运行。测试名按完整键排序，固定清单 30,480 字节，SHA-256 为 `45817ea792ee953498419bf6cfd0378c7a15b4b455df0fe67b9f428ed5c20a8f`。检查本轮输入 111 项和上游 329 项清单身份，使用直接 rustc 库单测入口。稳定的程序集和依赖清单沿用 P366 的回执。计数仅用于该候选，未增加原包通过数量。

## 输入

保留 P380 全部 1,875 字节的 `relaxation.rs`。隔离投影只取该文件开头的 1,352 字节，涵盖数值函数，省去原独立控制台入口。原始文件、前缀、其余两模块和临时源树各自按预登记标识核对。两个候选文件分别按原字节装载，原库只在临时目录追加模块声明。

## 同目录离线复核

将本轮文件与之前保留的同目录 `base.json`、`verify.py`、`driver.py`、`pre.py`、`extend.py`、`plan.json`、`temporal_trace_v2.rs` 一起使用。下列命令核对三模块、原始与实际编译输入、可执行文件标识、清单、被筛选的具名用例及其终态，不会执行 Rust。

```sh
python3 -ISBO precise.py --verify precise.json | cmp - precise_output.json
```

## 原始输入持有者的受控重放

在已有授权的离线投影中，源、依赖和可写临时目录按 P366 的边界分离。使用同一份私有增量 `payload.gz` 和 P321 的只读依赖目录，另备 `precise.py`、`precise_plan.json`、`relaxation.rs`、`temporal_trace_precise.rs`。为避免覆盖已取得的证据，重放结果另存。

```sh
python3 -ISBO precise.py "$P196" "$P321/target321" --precise >precise_repeat.json
python3 -ISBO precise.py --verify precise_repeat.json
```

本轮的旧版读取限于测试所定义的只读视图，没有证实旧运行状态可原地改版续算。要验证跨版本实物，还需由旧版实际写入，再由新版本读回并对齐。数值正确性、回放及重开结果不能替代完整工作区 CI、模型质量评测、迁移批准或共识验收。

[已验证] 已取得实际四项测试通过的原生回执，其余 332 项被筛除。旧版视图本次采用单独构造的参考输入。另见 PRECISION_102.md，单独用 python3 -ISBO check_precision.py 重建 precision102.json。

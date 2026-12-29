# P541　把断点续传的真实 HCSN 增量写入 Chain 缓存

**[已验证]** 在三条实际训练轨迹上重复 [P539](../work539/READ539.md) 的两次预定中断。接收库已经提交的连续帧构成 FP01 流。按 P535 公布的边界取出 6 段，连同第 300 步父版，调用 Chain 的原生 CellStoreV1 写入，每次写入立即重做。预览就绪时在新进程里读前 4 件。补齐后依次在新进程读全部 7 件、前 4 件、仅父版。只读进程执行 manifest 读取及 materialize_until。预览与完整解码器只收到导出的文件数据和原有 104 B 标识。模型进程逐次重载并计算两组章节损失。

|三种子合计|初始|预览就绪|精确就绪|
|---|---:|---:|---:|
|含父版的有效载荷 B|301,056|387,968|526,295|
|缓存逻辑用量 B|303,246|393,056|534,485|
|清单数|3|12|21|
|块数|21|30|42|

**[已验证]** 共发起 30 个 Rust 子进程。9 次整组重写没有增加行数和逻辑用量。12 次只读重开均取得对应版本，24 个评分逐值等于先前记录。完整状态的逻辑用量分为 526,295 B 正文、6,174 B 清单编码及 63 行各 32 B。块宽 16,384 B，各种子单独建库。这是缓存计量，未含文件系统、数据库页、WAL、工作区、接收库或进程开销。仅在本批输入的各块均不相同时按引用数计块。原始时长覆盖原生子进程创建至退出，不含外部 Python 解码及模型评分。

**[未解决 / 纯概念]** 本试验用本地文件表描述顺序，运行环境标记仅记录本次 CPU 实验和适配器。没有组装 TCV1、TCV2，未接默认 Agentd。测试在单机隔离的临时文件系统内执行，不能据此声称跨域分发、掉电恢复、外部消费、生产授权或端到端吞吐。复现训练仍沿用 P535 的冻结条件，比较 300 与 400 步只为检验交付。训练器选择的是 100 步。

## 来源与复核

实验副本 Chain `1a1c3c6a11c78e446591c1f05c035525f309c920`。与 [主线材料](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-data-availability/src) 的 crate 源码树均为 `f9ac0dd060469d5f864ff8850fe1fa96503696fd`，trillionnium/Cargo.lock 的 Git 对象均为 `19530b3bce6b679ae87cb5b92b0578faf781c0b3`。整个 crate 树不同，未声称主线整仓构建通过。

两台受管机分别按普通与优化模式核对接收记录、模型标识、时序之外的训练指标、分片尺寸、缓存用量和版本评分，结果均为 2,149 B。核对器只需本次文件和同分支的 P539 原始回执。

```sh
python3 -ISB verify541.py | cmp - results541.json
python3 -ISBO verify541.py | cmp - results541.json
```

原生部分使用 rustc 1.95.0、gcc 和已有锁定依赖。下列命令在隔离的 trillionnium 目录执行，预先提供可写临时构建目录与适配器源码。

```sh
export CARGO_TARGET_DIR=/target CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
cargo build --offline --locked -j 2 -q -p trnm-data-availability --lib
rustc --edition=2021 -C linker=gcc -C opt-level=1 --extern trnm_data_availability=/target/debug/libtrnm_data_availability.rlib -L dependency=/target/debug/deps /tmp/store541.rs -o /target/store541
```

完整重跑需原受管机的冻结输入和环境。将二进制只读挂至 /store541，将 store541a.py、P535 的 layers535.b64 和 P539 所用的各依赖放入原私有运行目录，用 `python -IB store541a.py . /pg11.txt /books`。二进制及程序摘要、时长对应记录中的特定构建，重建时单独记录。未提交模型、原语料或缓存库。

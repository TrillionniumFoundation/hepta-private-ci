# P520　Chain 原生版本清单与本地缓存互操作

**[已验证]** Python 使用 Chain 的正式合成向量生成程序。独立 Rust 进程对照预期版本、模型根、环境根，调用原始 CellVersionManifestV1 及 CellStoreV1 公共 API。TCV1 为 2,413 B。4 个文件共 131,076 B，各按 16,384 B 分片，12 个引用，12 个不同分块。关闭写连接后只读重开、完整扫描、逐件物化和 Python 字节比较均成功。第二进程没有输入块目录，只读恢复四件，新增缓存行和正文均为零。逻辑缓存计费 132,956 B，与正文、TCM1 编码和每个键 32 B 独立计算相符。数据库实际磁盘占用另计。

### 复现

Chain 使用 [1a1c3c6a11c78e446591c1f05c035525f309c920](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/1a1c3c6a11c78e446591c1f05c035525f309c920) 的工作树。另有三个尚未进入该树的 scripts/ci 路径，对编译无影响。编译前核对 crates、Cargo.toml、Cargo.lock、config 和 formal 路径。相对 660e56dd 的提交差异里该数据可用性包仅多出三件 examples。本次使用 Linux、Rust 1.95.0、已缓存依赖、离线环境。令 CHAIN 指向上述 Chain 仓库的绝对路径，以下命令从本目录运行，参数目录都要在隔离试验区内。

```sh
set -eu
stage=$(mktemp -d)
export CARGO_TARGET_DIR="$stage/target" CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0
(cd "$CHAIN/trillionnium" && cargo build --offline --locked -j 2 -q -p trnm-data-availability --lib)
rustc --edition=2021 -C linker=gcc --extern trnm_data_availability="$CARGO_TARGET_DIR/debug/libtrnm_data_availability.rlib" -L dependency="$CARGO_TARGET_DIR/debug/deps" bridge520.rs -o "$stage/bridge520"
python3 -ISBO exchange520.py "$CHAIN/scripts/cell_complete_version_vector.py" "$stage/bridge520" > "$stage/result"
cmp "$stage/result" public520.json
```

**[已实现]** counts 九列依次为读回清单数、扫描引用、扫描字节、库存清单行、库存块行、逻辑字节、新增清单行、新增块行、新增块正文。读取阶段的 10 秒期限仅用于完整读回和物化。摘要见 build520.json，编译产物摘要只描述本机观测，工具链与路径不同会改变二进制。

**[未解决 / 纯概念]** 标准向量是人造数据，测试使用同一个向量生成器给出的三项期望值。这里验证字节互通，未建立发布者身份、实际运行环境全依赖清单、独立权威选版或跨机交付。后续真实模型试验另行固定来源和期望值。程序没有发布、激活、CURRENT 或 FinalUse 权限。

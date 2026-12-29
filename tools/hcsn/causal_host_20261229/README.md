# CPU 权重与 Hepta Cell 的离线互操作

四档 HCSN 已重新跑过 CPU 前向。当前可直接复核的是公开 Hepta 的 HIA v9 原生执行、`execute_core` 解释器以及本目录独立编译的 C++ 消费端。四档共 448 个有效分数、224 个辅助分数、256 个契约摘要均一致，52 个损坏或错配用例被拒绝。

**Rust 主线还没有在本地编译或启动。** 本环境的 PATH、常见工具链目录和本地系统包缓存中都未找到 rustc 或 cargo。公开 [Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc) 提供 HIA 工具链，在同一提交读取 `codex-rs/hepta-neuron/src/cell_head.rs` 得到 404。该 Rust 宿主在独立代码树中。`causal_host.rs` 是依据宿主实际导出 API 编写的 example，必须在有权使用且已具备离线构建依赖的宿主检出中另行验证。没有启动 Agentd、写线上日志、调用网络服务或执行外部动作。

## 核验依据

`SOURCE.json` 列出公开 Hepta 提交和 Rust 宿主提交 `613d138b3ffeaf1e316ef00050c392cf33efefb9` 的源文件 Git blob 标识。复查宿主 `9138464d652384c68052d4c8724b8769f8045145` 时，列出的 11 个宿主文件标识均未改变。本次本地实际核过公开执行入口及其依赖的五个文件，另用既有源码归档核对了 Rust 的 `cell_head.rs` 和 `shared_encoder.rs`，两者与所审主线逐字节对应。Git 标识用于核对版本，不能授予任何权限。

- `codex-rs/hepta-neuron/src/shared_encoder.rs` 定义 `SharedEncoderDriver`、`SharedEncoderOwnerV1::encode_for_cells` 和输入、共享特征的规范摘要。Rust 示例每个事件创建一次只可消费一次的记录驱动，把同一不可变特征切片交给七个头。每个事件重新建 owner，不声称常驻服务或跨代状态迁移已验证。
- `codex-rs/hepta-neuron/src/cell_head.rs` 和 `cell_head_tests.rs` 定义头、动作回执和阈值行为。每头取四个实际输出行，并附加数值固定为 0 的 value 行与固定为 1 的 uncertainty 行。阈值为 0，按严格大于判断，因此总是弃权。除 ACT 外，其余各头仅借用四个输出槽传输数据，不能将这些值作为动作或已校准的不确定性。
- 完整隐藏宽度直接送入上限为 4,096 的轻量头。本路径没有调用源宽上限 1,024 的旧投影。每个事件的输入为 32 个 F32，七个头按 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 排列。事件 1、2 使用父代，3、4 使用已封存的 CI 编辑。编辑应只改变物理行 8。两个版本共用同一骨干轨迹。
- 规范摘要采用 SHA-256。标识字符串和向量长度按大端 u64 编码，Q24 分量按大端 i64 编码。特征、输入、头和动作各有独立前缀。动作摘要包含头、输入、特征摘要及输出和弃权位。完整包还由调用者提供独立的 SHA-256 固定值，约束原始浮点位型、事件顺序、上游权重身份和预期结果。

## 数据包 HCSNCH01

所有整数和浮点位型均为大端。宽度 d 仅接受 192、1024、2048、2560。调用者应在可信环境中保留独立的包摘要。随意更换输入和预期摘要不构成真实性验证。

| 次序 | 数据 | 字节 |
|---|---|---:|
| 1 | 标识 HCSNCH01、宽度、上游 RELEASE 与两个 NPZ 的 SHA-256 | 112 |
| 2 | 两代 F32 矩阵，均为 28 行，每行 d 个权重和末尾偏置 | 224 × (d+1) |
| 3 | 下列事件体，按时序重复四次 | 4 × (4d + 864) |

事件体依次保存原始 32 维输入、d 维隐藏 F32、28 个 HIA 原生 Q24 分数、输入摘要、特征摘要、七组头与动作摘要。前 80 字节绑定不变的 encoder 身份。没有包含可执行代码。包中的隐藏态来自本次真实前向，Rust 适配器读取已算出的特征。在 Rust 内部原生运行完整 HCSN 骨干仍属后续工作。

## 本地实际执行

Linux x86-64，Python 3.12、NumPy 2.3.5、GNU ld、g++ 14.2 和 OpenSSL libcrypto 及其开发头文件。无需 GPU、下载模型或安装服务。需有完整的公开 Hepta 检出、同级 `causal_stem_20261229` 和可加载本地新建共享库的临时目录。上游 `RELEASE.json` 固定值为 `29a266de424cbe9aee465b47fb329a4e65d176c6bacbdad5d783f313c6fc26d2`，生成前校验所读文件长度与摘要。脚本自行在临时目录使用 g++ 编译本目录的 `verify.cpp`，不接受调用者提供的可执行程序。

在本目录运行下面的命令。变量 HEPTA_CHECKOUT 指向公开 Hepta 根目录，OUT 指向将要新建的输出目录。

```bash
export PYTHONPATH="$HEPTA_CHECKOUT"
export OPENBLAS_NUM_THREADS=1
python3 -B prepare.py --emit "$OUT" > /tmp/hcsn-host-check.json
```

仅校验时省去 `--emit "$OUT"`。可用 `--sizes compact 0.1B` 缩小范围。完整宿主树可另加 `--host-tree "$HOST"` 核对 11 个源文件。若只有原始桥接源码归档，改用 `--fixture-tree "$ARCHIVE_SOURCE"` 核对两个接口文件。本次记录为后一模式。输出包的形成依赖浮点运行环境，若摘要有差异，应核对差异后再决定是否接纳新包。

| 规格 | 包字节 | HIA 解释器调用 | 负数非整除累加数 | F32 与 Q24 的最大绝对差 |
|---|---:|---:|---:|---:|
| compact | 49,872 | 196 | 24 | 1.78814×10⁻⁶ |
| 0.1B | 249,552 | 196 | 26 | 1.19209×10⁻⁶ |
| 0.5B | 495,312 | 196 | 26 | 1.81794×10⁻⁶ |
| 1B | 618,192 | 196 | 25 | 1.46031×10⁻⁶ |

`finish.hepta` 通过公开 Hepta 的 `execute_core` 在每个实际头上检查六个有符号末端除法和一个严格阈值比较。另有 7 个边界检查，共 791 次、3,049 步。Python 宽整数计算完整带偏置的 Q48 累加和，先检查能否进入这条 i64 标量路径。HIA 原生向量核另行计算原始四行，NumPy 执行其余稠密计算。C++ 从原始 F32 独立作最近偶数 Q24 量化并用 128 位累加，带偏置整体向零截断，再重算四类规范摘要。本次最坏差异指 F32 与定点结果的差，三个定点检查路径的实际输出逐个相等。

每档在 C++ 端拒绝 13 类错误，覆盖整包摘要、标识、宽度、发布版本、权重身份、非数、错误编辑行、错误分数、三类内部摘要位置、截断和尾随数据。除外层摘要负例外，先更新损坏包的外层摘要再测试内部拒绝，避免只测到最外层。另重复生成了 compact 文件，字节长度和摘要均与首次一致。

## Rust 后续验证入口

需要宿主的完整 `codex-rs` 工作区、原有 Cargo.lock、`rust-toolchain.toml` 指定的 1.96.0 工具链、可用的本地依赖缓存。该工作区使用 Rust 2024 edition。组件直接依赖 `codex-hepta-neuron`、`codex-hepta-types`，工作区还需 `codex-hepta-infer-core`、sha2 0.10、serde 1 的 derive 和 rc、serde_json 1、开发依赖 pretty_assertions 1.4.1 及对应锁定的传递依赖。示例本身只新增 Rust 标准库调用。

以下是尚未执行的离线命令，用于独立、可写的宿主测试检出。HOST 为该检出根目录，OUT 为上面已生成的包目录，两个变量都使用绝对路径。RUST_BIN 指向已安装的 Rust 1.96.0 工具链二进制目录。先核对上游包摘要与本次结果，再使用对应档的固定值。示例的预期标准输出为 `verified 1024 4 28 112 64`。

```bash
set -e
export PATH="$RUST_BIN:$PATH"
mkdir -p "$HOST/codex-rs/hepta-neuron/examples"
cp -n causal_host.rs "$HOST/codex-rs/hepta-neuron/examples/causal_host.rs"
cmp causal_host.rs "$HOST/codex-rs/hepta-neuron/examples/causal_host.rs"
cd "$HOST/codex-rs"
"$RUST_BIN/cargo" run --offline --locked -p codex-hepta-neuron --example causal_host -- \
  8f121595ced1bb284c4993bc12675a0bc767f3b084b624fd367344d9a951b14e < "$OUT/0.1B.hch"
```

本地 C++ 和 HIA 一致性不能替代这次 Rust 编译与运行。实际的长期宿主还要接入有权限的请求来源、独立见证、跨进程恢复、真实任务校准与下游效果观察。这里只检验从完整读出权重到共享特征及 CellHead 固定点契约这一段。

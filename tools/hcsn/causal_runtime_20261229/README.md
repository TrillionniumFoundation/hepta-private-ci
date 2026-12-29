# 三档 LEARN 权重的离线实物改写与还原

三档文件均在 Linux x86_64 上完成读入、改写到独立文件、重新读入、反向改写到第三份文件、再次读入和逐字节比对。每个源文件仅以读模式打开。改动的系数属于 `hepta.cell.head` 的零基第 24 行最后一列，即 LEARN 第一通道的同伴冲突项。数值从 0.0625 调到 0.03125 再还原，F32 小端字由 `0000803d` 变为 `0000003d`，每档实际只改变一个字节。三份恢复文件的 SHA-256 和每个字节均等于各自源文件。

| 档位 | 张量形状 | 文件字节 | 扁平索引 | 改变字节的零基文件偏移 | 对目标增量的最大绝对误差 |
|---|---:|---:|---:|---:|---:|
| 0.1B | 28 × 1,026 | 115,000 | 25,649 | 102,686 | 7.451 × 10⁻⁹ |
| 0.5B | 28 × 2,050 | 229,688 | 51,249 | 205,086 | 7.451 × 10⁻⁹ |
| 1B | 28 × 2,562 | 287,032 | 64,049 | 256,286 | 3.726 × 10⁻⁹ |

这些 safetensors 文件只包含物理读出头。档位沿用 [HCSN 主干登记](../causal_stem_20261229/README.md)，其余大矩阵仍按原主干程序展开。逐档检查每行除尾列外与冻结的 `weights.npz` 逐位一致，并从完整主干实际生成投影输入。该编辑改变的是人为指定的评分系数，未证明对实际任务有收益。所有权限保持 `DENY_ALL`。

## 哪些部分运行过

上游固定为 [TrillionniumFoundation/hepta-runtime 28bcc3cf](https://github.com/TrillionniumFoundation/hepta-runtime/tree/28bcc3cf2a51cd0614c21a414a2e81b784299f82)，文件清单见 [SOURCE.json](SOURCE.json)。

- Linux 的 [verify.py](verify.py) 在预先核对 5 份 Git blob 后，调用该仓 Python 权重 worker 里的 [PathPolicy.bound](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/workers/weight/weight_runtime/artifacts.py) 检查根目录、最大长度和整文件身份，并调用该仓所收录的 [MIT 实验读写器 st_numpy](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/experiments/weight/mit_reproduction_20261104/upstream/exp8_math/code/st_numpy.py) 的 `read_header`、`load` 和 `save`。源文件、实际改写副本和实际恢复副本均独立解析。另以本地单张量严格解析及整字节写回重复验证。临时副本在核对后自动移除，登记数据保留在 [RESULT.json](RESULT.json)。
- [probe.rs](probe.rs) 逐字保留上游 [weight_forward.rs 的 check_inputs 与 calculate](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/src/mcp/weight_forward.rs#L126)，以独立测试程序提供固定格式的输入解析和错误类型。程序只读源文件，在内存中改动并逆转字节。版权说明在源文件头，许可见 [LICENSE-APACHE-2.0](LICENSE-APACHE-2.0)。
- **独立 Rust 已执行**。另一次 Linux CPU 实测使用 Rust 1.96.0 编译该单文件，三档合计产生 18,159 字节标准输出。其 SHA-256 为 `8d48389df7361a1fa13adaadf8d7b92a76af43fe84eb5f104a35e8650eda8f2b`，与独立 Python 计算的 2,016 个 F32 位模式及固定文本格式的预期摘要一致。该结果单独记录，Python 程序本身不调用 Rust。单文件注释所说的参考文件实际命名为 `RESULT.json`，对应字段为 `rust_probe_expected_stdout_sha256`。Rust 覆盖每档 12 个固定线性输入，另 52 个实际主干事件由 Linux Python 验证。
- [weight_tensor.rs](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/src/mcp/weight_tensor.rs) 定义整文件摘要、扁平索引和原值、目标值小端精确字。这里实现了针对一个已登记位置的独立编辑器。[原生发布路径](https://github.com/TrillionniumFoundation/hepta-runtime/blob/28bcc3cf2a51cd0614c21a414a2e81b784299f82/src/mcp/weight_artifact.rs#L399) 另有受控状态目录、Linux 独占重命名、工件身份和回执要求。本测试没有调用 REA 隔离解析、MCP、控制器、`weight_artifact_patch` 或 `weight_artifact_restore`，没有生成 `wa1_` 身份或更换驻留权重。原控制器资源配置和原生发布的端到端验收仍待完成。

## 数值结果和迁移限制

每档用 12 个固定线性输入及 13 条各 4 帧的独立时序输入。第一条来自 [example.json](../causal_safetensors_20261229/example.json)，另 12 条用种子 932170 生成合法的有界输入。后 52 帧走既有 CPU 主干，使用 Q24 观测和同伴值计算 Q48 的反向乘积非负部分，再转成该读出头的 F32 尾列输入。本测试没有再编译 HIA。单次 64 行、最多 4,591,104 个乘加，满足上游线性算子的形状和运算量上限。

每档 35 个输入使 LEARN 第一通道改变，另 29 个完全不变。其余 27 通道共 5,184 个读出逐位保持，三档恢复后的全部 5,376 个读出逐位恢复。30 个负例覆盖整文件身份、错误原字、非法位置、非有限值、截断、多余字节、错误名称、错误类型和错误形状。精确空改写也逐字节保持。

**迁移到顺序 F32 时仍有舍入差异。** 上游的计算顺序是按输入列逐一执行 F32 乘法、再执行 F32 加法。独立 Python 按同一顺序累加，各行相互独立。对 156 个实际主干事件，4,368 个原始读出中有 4,138 个与原 BLAS 计算结果出现数值差异，最大绝对差约 2.981 × 10⁻⁶。编辑隔离性和恢复一致性均以同一累加方式逐位检查。两个实现之间需重新登记输出身份并单独验收下游阈值行为，不应把两套输出摘要直接互换。

## 复现

从本目录运行。需要同级的原主干和三个登记的 `learn.safetensors`、对应 `port.json` 与 `example.json`，Linux 小端 CPU，Python 3.10+ 和 NumPy。本次为 NumPy 2.3.5。可使用已在本地的固定上游检出，程序先验证将要使用的源文件身份，只把已核对的模块临时放进测试目录。省略 `--upstream` 可仅用独立实现复跑。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B verify.py --upstream "$HEPTA_RUNTIME_SOURCE"
python3 -B verify.py
```

独立 Rust 只需要 rustc，先核对三份原件的整文件身份。使用测试专用的可写空目录 OUT 保存二进制和输出。以下命令均不连接控制器。

```bash
set -eu
ROOT=../causal_safetensors_20261229/results
(
  cd "$ROOT"
  sha256sum --check <<'PINS'
36d47e7737b60562afb31223669d6d33521b7887f9da84ed40ca41cd3e5e0e14  0.1B/learn.safetensors
9ebf2514a9d23d234952c569b75d9e3e16a020eef876fe0b8f20aa5e1dffe7ee  0.5B/learn.safetensors
2f3e28d104bcda710cb58b63276eb107c57343e0cae6a6ebbfcfffaf5368517d  1B/learn.safetensors
PINS
)
rustc --edition=2024 -O probe.rs -o "$OUT/probe"
"$OUT/probe" "$ROOT/0.1B/learn.safetensors" "$ROOT/0.5B/learn.safetensors" \
  "$ROOT/1B/learn.safetensors" > "$OUT/words.txt"
wc -c "$OUT/words.txt"
sha256sum "$OUT/words.txt"
```

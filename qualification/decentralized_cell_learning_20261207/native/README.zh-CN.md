# 两坐标权重程序：真实 Rust CellHead 构造、序列化和执行闭环

## 已完成的边界

本次把此前 Python 中的有限合同权重程序，推进到了真实 Rust `CellHeadV1`：保存的父模型和两坐标修改后的模型，先由已有原生研究入口构造并执行，再从实际生成的 canonical artifact 字节重新解码和执行。两次原生路径的 action logits 都与冻结的精确整数结果逐项相同。

这关闭了本次权重程序“只有 Python 数值替身”和“未实际从序列化字节读取”两个具体缺口。它不改变实验的任务范围：两个预先定义的流程、手工设计的语义字段、30 条旧动作、30 个已经公开并用于构造修改的规格状态。没有增加新的训练样本或者独立验证集。

## 实际执行与结果

| 阶段 | 真正调用的原生接口 | 实际执行 | 结果 |
|---|---|---:|---|
| 已有 map-only 入口 | canonical digest → `CellHeadV1::new` → `SharedEncoderOwnerV1` → `evaluate` → artifact `to_bytes` | 2 个进程，120 次 head 求值 | 720 个 action logits 逐整数一致 |
| 新增只读 artifact 入口 | `CellHeadArtifactV1::from_bytes` → `SharedEncoderOwnerV1` → `evaluate` → `to_bytes` | 2 个进程，120 次 head 求值 | 同样 720 个 action logits 一致；输出 artifact 与原字节完全相同 |
| 输入权重干扰控制 | 使用 programmed artifact，但把输入 JSON 附带的权重和 bias 全改成 0 | 1 个进程，60 次 head 求值 | 输出完全不变，实际使用的是解码 artifact 的参数 |
| 摘要损坏控制 | artifact 某个权重增加 1 个 Q24 整数单位，保留旧摘要 | 1 个进程，0 次 head 求值 | 精确返回 `Head(ParameterDigestMismatch)`，没有输出 artifact |

总计 6 个原生进程，其中 5 个成功、1 个按预期拒绝；300 次实际 head 求值是对已公开输入的重复核验，不是 300 个独立样本。该计数不包括回归测试内的求值。

实际 artifact 的权重只有原生 row-major 索引 **30、52** 发生变化，增量分别为 **16,963,562** 和 **19,954,765**。原矩阵的第 0 行只拆成 bias 一次；其余 10 行按 `action * 10 + feature` 转换。对应语义是 pending→D 和 denied→F。其余 action 参数、bias、encoder binding、generation 和非动作参数保持相同。

已有研究入口为两头统一附加固定 `value=0`、`uncertainty=Q/2`、`abstention_threshold=Q`。新增解码入口逐行确认实际输出 value=0、uncertainty=8,388,608、abstain=false。这些是固定的研究通道，不能被称为学得的置信校准。

## 源码、构建与回归检查

原有 Rust 入口从远端干净研究 worktree 的 commit `daf660223a83882c55fc9c446ba1fda895b869e1` 通过 `git archive` 导出，生产源码保持不变。`GIT_SOURCE_PROOF.json` 另外在禁用 replace objects 的读取下，确认该 commit 的 example blob 为 `61c937efb9e8bdc79587a1943a7bb0631d1a419c`；原始 blob 的 SHA-256 与实际构建源一致。它是研究分支证据，不代表这些研究入口已合并至主干。

新增的 `native_head_readback.rs` 只在隔离源码副本中实现。它不会从输入 JSON 的权重字段构造头；参数、身份和摘要来自 `CellHeadArtifactV1::from_bytes`，特征通过原 `SharedEncoderOwnerV1` 和原 `evaluate` 执行。没有修改 HIA 分支、原研究 worktree 或主干，也没有发布、部署或者采用模型。

定向命令：

```text
just test --locked --offline -p codex-hepta-neuron --test-threads 2 --retries 0
cargo build --locked --offline -p codex-hepta-neuron --example native_head_readback --release
just fix --locked --offline -p codex-hepta-neuron
just fmt
```

现有 neuron 回归测试 **450/450 通过，0 skipped**。测试阶段 17.539 秒，整个 test 命令含构建 29.440 秒。随后运行两个真实正例和两个边界控制。最后完成 fix/fmt，没有在样式处理后重跑测试。

`codec-build-01/native_head_readback.rs` 保存实际测试和执行版本；`source_reference/native_head_readback.rs` 保存最终格式版本。将测试版本仅经过同一配置的 rustfmt，结果与最终版本逐字节相等，记录于 `codec-style-02/RESULT.json`。没有用未测试的语义修改替换已经测试的源。

## 成本记录

| 阶段 | wall | child CPU |
|---|---:|---:|
| 隔离构建原 map-only example | 13.505 s | 21.810 s |
| map-only 父模型，首次启动 | 3.165 s | 4.513 ms |
| map-only 修改后模型 | 23.952 ms | 3.728 ms |
| 新 example 的定向 test 命令 | 29.440 s | 34.757 s |
| 新 example release build | 1.863 s | 4.331 s |
| artifact decode 父模型，首次启动 | 2.021 s | 4.937 ms |
| artifact decode 修改后模型 | 24.917 ms | 4.534 ms |
| artifact decode 输入权重干扰控制 | 23.542 ms | 4.160 ms |
| artifact 摘要损坏拒绝 | 8.626 ms | 2.767 ms |

map-only 整个 driver 为 3.192 秒；decode 四进程 campaign 为 2.084 秒。首次启动、冷开销和拒绝尝试都保留。这不是 BP 对照基准，不能把 warm kernel 或进程耗时宣称为完整训练加速倍数。没有新拟合、反向传播、teacher/provider 调用或 Transformer 推理。

三个准备失败也没有删除：首次 archive 检查拒绝了仓库内唯一的合法 `LICENSE→COPYING` 同目录 symlink，审阅后按原样安全导出；首次本地输入准备混用了派生 event_id 和原始 record_sha256，在任何原生执行前已修正；首次 fmt 因局部源码快照缺少原仓库的 frozen-artifact manifest 而拒绝，随后从同一 commit 补齐原 manifest 和 13 个哈希匹配的封存文件，未更改格式规则或封存内容。

## 证据文件

- `RUN_RESULT.json`、`parent/`、`programmed/`：原 map-only 入口的实际 artifact、整数输出和成本。
- `codec-readback-01/RESULT.json`、各 `READBACK.json` / `ROUNDTRIP.json`：真实字节解码、完整通道输出、原始 stdout/stderr、每个进程成本和两个控制。
- `codec-build-01/`：定向测试的完整输出、测试源码、构建和二进制指纹。
- `codec-style-01/`、`codec-style-02/`：样式命令首次失败、恢复及构造式源身份验证。
- `source_reference/`：实际依赖的 CellHead、artifact codec、shared encoder、已有 example、最终新 example 与锁定依赖文件。
- `binaries/`：此次 macOS 构建的两个原生二进制内容。它们不是跨平台发行包。
- `EVIDENCE_MANIFEST.json`：83 个封存文件的字节数和 SHA-256。
- `ARCHIVE_VERIFICATION.json`：下载后独立核对 archive 和全部 83 个文件的结果。

完整证据包为 `NATIVE_TYPED_READBACK_EVIDENCE.tar.xz`，420,964 bytes，SHA-256：

```text
a82e529fb8c524b0eb53c863727bfe16d1755b4a40c30c972b33b2032fe962a6
```

## 仍然不能由本次结果推出的结论

两头是 generation=1 的独立 standalone artifact；本次没有完成 ModelUpdate successor、currentness、在线采用、可撤销权利、网络传输、链上奖励或 native 环境/circuit 的执行闭环。执行行为的任务级验证仍来自先前的 Python 环境和独立事件回放。

两坐标程序只是在明确的有限合同内修复权限优先级。它对该指定修改族的最小性、旧动作保护和新的规格状态正确性已经分别核对；这不等于通用 Transformer 内部知识编辑，不证明跨大模型潜空间对齐，也不证明 foundation model 能力随用户数量自发增长。

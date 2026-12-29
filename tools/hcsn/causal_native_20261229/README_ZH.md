# Hepta Neuron / Cell 的 Linux 原生回归

在独立 Linux x86-64 用户设备上，用已装 Rust 1.96.0、原 Cargo.lock 和本地依赖缓存实际执行。早期 [注册研究](../causal_integration_20261229/README.md) 的“尚未执行”记录是当时状态。现已追加以下测试结果。全部为独立目录里的 cfg(test) 单元测试，未改运行服务、未启动 Agentd、未取得外部签名或消费。不同扩展覆盖重叠，不能相加。

| 构建 | 实际命中单项 | codex-hepta-neuron 的 --lib 全回归 |
|---|---:|---:|
| [注册物理分数](../causal_integration_20261229/causal_registered.rs) | 1/1 | 348/348 |
| [文件日志与学习候选](../causal_worker_20261229/README.md) | 1/1 | 349/349 |
| [独立进程重开](../causal_reopen_20261229/README.md) | 1/1 | 350/350 |
| [重开时恢复原采样](../causal_timed_20261229/README_ZH.md) | 1/1 | 350/350 |

首层输入是四档 CPU/HIA 预先生成的 16 帧物理分数，真实宿主进行提交、回读和重试。第二层真实文件日志和见证再开，回放全部 16 帧，生成四个只读候选。第三层启动 32 个独立子进程，实际按四种切点退出。最后一版仅在成功响应自带可复核的原始排队采样时回填。不能把单元测试中的许可、耗时字段和独立见证文件当作第三方授权和实际效用。另用 [独立 Rust 线性计算](../causal_runtime_20261229/README.md) 在三份真实 safetensors 上交叉核验输出。该实验不在 350 项内。

## 版本核对

基线 [f49b329c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs) 的 Git 子树 ID 为 0a492d6f3207afb37e70f2963dc75603cec70870。Git 树 11,656 条记录，其中有 10,449 个普通文件、一个许可证符号链接，剩余为目录。设备接收的公开源码流在读完目标目录后等待其他无关路径时超时。对已取得的纯净普通文件，逐一计算 Git blob 对象号后按相对路径排序，全部 10,449 项的清单与独立 GitHub 树清单完全一致。清单不包含权限位和该许可证链接。测试构建前已验证该范围，没有将残缺的其他仓库路径作为构建输入。

TESTS.json 从设备原始运行记录抽出测试名、通过数、工具链、工件身份和计时，不含私人路径或完整日志。不是外部署名证明。每次均用 --offline --locked。编译器提示一个可选依赖补丁未使用，未更新依赖。执行范围限于目标 crate 的库单测。更新检查见 [宿主增量](../causal_host_delta_20261229/README.md)。

## 重放工具

需要无额外文件的上述 codex-rs 源目录、Rust 1.96.0 实际二进制目录和原锁文件对应的本地依赖缓存。每次输出使用新路径。run.py 是事后汇总的复现工具，原测试在设备上逐级建立隔离树，用同样的补丁与 cargo 条件执行。只核对现有摘要可直接运行 verify.py。

```bash
python -B verify.py
python -B source.py "$PRISTINE_CODEX_RS"
python -B run.py "$PRISTINE_CODEX_RS" "$NEW_DIRECTORY" "$RUST_BIN" --tier 3 --all
python -B run.py "$PRISTINE_CODEX_RS" "$ANOTHER_NEW_DIR" "$RUST_BIN" --tier 3 --timed --all
```
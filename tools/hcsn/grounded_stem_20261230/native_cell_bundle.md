# 从 0.1B 实体权重到 Hepta Cell 参数包

本地实验使用原仓 Rust 代码核验两套完整的 F32LE 参数，并向内存中的 `CellParameterBundleOwnerV1` 依次追加原包、编辑包和回滚包。三张回执均为 `DENY_ALL`。两次独立构建和运行生成的 JSON 逐字节一致。

## 字节到引用

`native_cell_bundle.py` 固定 `pft_paged_results.json` 的父子根，检查 208 个 NPY 的形状、顺序、类型和有效区长度。向 Rust 传递按原图顺序拼接的 100,824,092 个参数、预先登记的分片摘要和单独的 ACT0 编辑。Rust 保留一个 403,296,368 字节内存缓冲区及原读出头，原文件只读。

每条流单独生成 V1 清单，按 6 个 64 MiB 片和末尾 643,184 字节片交由 `verify_pft_parameter_shards_v1` 实读校验。区间摘要绑定具名张量布局、片序和左右端点，图摘要绑定 `scale_replay.py`、档位及布局。父流作为本次编辑的基准。研究页代号 0、1 在本实验映射至原生 Cell 代号 1、2。研究页的 JSON 仅提供已知摘要，V1 的二进制格式由原仓编码器生成。

| 本地映射 | 绑定内容 | 字节 | 第 2 代 |
|---|---|---:|---|
| adapter | 输入投影及偏置 | 135,168 | 克隆 |
| shared_base | 24 个完整块 | 403,046,400 | 引用完全相同 |
| head | 七个读出头及偏置 | 114,800 | 新建引用 |

编辑覆盖 `heads.ACT.weight` 首行 1,024 个值和 `heads.ACT.bias` 第一个值，合计 4,100 字节。三个区域连续无重叠。测试代码从实际区域内容计算摘要，以布局、名称和字节范围定义本地兼容性描述。原仓 Cell 校验器检查引用、清单和谱系。协议适配和按引用重建字节由实验代码完成。项目未规定这三个区域必须如此划分。

## 校验结果

| 检查 | 实测 |
|---|---|
| PFT 编解码、完整读入与摘要核验 | 父、子各 7 片通过 |
| PFT 负控 | 每条流分别拒绝改动首字节、缺片、错误布局、错误代号，共 8 次 |
| Cell 负控 | 拒绝错误包摘要、清单错配、伪克隆、过期日志头和被改序号的回执，共 5 次 |
| 继承与重试 | 3 张回执均能重放，重复追加子包及重复回滚均未增加日志长度 |
| 恢复 | 第 3 代保留新谱系，恢复原代三项引用，内存重建后的全流摘要与原代相等 |

伪克隆用例让新头声明从自身内容克隆。这个包独立封装和校验均通过，原仓 owner 对照已登记的父代内容后拒绝追加。此用例说明单包校验无法单独证明真实继承。三代包摘要、两份 V1 清单摘要、原始与编辑全流身份见 `native_cell_bundle_results.json`。

## 实际编译范围与复现

基于 [hepta-private-ci 固定版本](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs) 的七个完整文件核对 SHA-256。临时 Cargo 工程完整复制 `hepta-types/src/{bounded,digest,identity}.rs` 及 `hepta-learning-artifacts/src/{cell_parameter_bundle,cell_parameter_bundle_owner}.rs`。从同目录的 `pft_parameter_shards.rs` 逐字提取第 1–12、14–15、20–336 行，从 `pft_boundary_candidate.rs` 提取第 27–45、82–92 行。普通 release 构建只执行本实验断言。所有构建输入摘要和工具版本保存在 JSON 中。

在含本实验代码的工作树使用 Rust 2024、Cargo、NumPy，令 `HEPTA_SOURCE` 指向上述固定版本的根，`WEIGHTS` 指向已有 `scale_replay.py --export` 导出目录，其中含 `0.1B` 子目录。数值环境若导致权重字节偏离已登记的根，脚本会拒绝。Cargo 首次使用需取得锁文件指定的依赖，缓存齐全时可离线执行。

```bash
src=tools/hcsn/grounded_stem_20261230
python -B "$src/native_cell_bundle.py" "$WEIGHTS" --source "$HEPTA_SOURCE"
```

## 未覆盖范围

- 七个片是七个逻辑编号。当前实验没有跨机持有、持久化 CAS、独立授权的布局登记、主机掉电恢复或生产服务发布。
- 验证器只读取边界对象中与分片有关的字段。求解器、数据集、测度、批次和发布证据均未补造，对应字段留零。未调用边界发布准备函数，未签发训练资格。
- 此路径只覆盖单清单可容纳的 0.1B。0.5B 和 1B 的多页根仍需原生协议。还缺完整工作区构建、正式模型加载、Neuron 与 Cell 运行时前向、Agentd 资格和独立任务效果验证。本次没有操作设备。

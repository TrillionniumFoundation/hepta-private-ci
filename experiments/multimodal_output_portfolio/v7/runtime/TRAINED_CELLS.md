# 已训练的双时点模型在 Rust Cell 上的回放

在 ROG 数据主机，用种子 19931 的两份冻结模型回放。第一份只使用严格首秒特征和早后验。第二份使用晚时点数据和晚后验。源自 `03d4c78009b7bf05cb228671362ca09264eb29a2` 的三个公开 crate 在该机器用 Rust 1.100.0 离线编译。对照来自原始 PyTorch `Process.init` 与 `Process.emit`，版本 2.13.0+rocm10.0.0，CPU 双精度。训练文件、媒体、逐例输入和输出均留在主机上。

## 范围修正

首秒输入绝对峰值为 8.47856，单路仿射投影绝对峰值为 27.67160，文本头为 8.05617。直接用带符号 Q24 会超过运行时允许的正负 8。采用 `--quarter-affine`，保留原接口的范围校验。

- 令音频特征除以 2，把编码矩阵中对应的列乘 2。视频帧和图像的残差基准保持不变。
- 全部输入投影和四个输出头的仿射权重与偏置再除以 4。在四路投影合并之后、LayerNorm 之前乘回 4。在头输出之后、温度和激活函数之前同样乘回 4。这些变换在实数算术下保持原函数，避免了直接削顶。缩放后本次单路投影绝对峰值为 6.91790。
- 这组比例固定用于本次回放。继续部署到其他权重或输入时需重新检查幅度。模型若超出范围，程序报错。

## 对照结果

| 留出集 | 请求数 | 购买数 | 早路最大解码绝对误差 | 晚路最大解码绝对误差 |
| --- | ---: | ---: | ---: | ---: |
| evaluation | 64 | 32 | 5.13e-7 | 2.42e-7 |
| external | 128 | 64 | 3.91e-7 | 2.63e-7 |
| replica | 256 | 128 | 5.82e-7 | 2.86e-7 |

表中误差向上舍入。详细数值见 `trained_cells.json`，各向量按文本、音频、图像、视频排列。

- 896 个文本首选、448 个是否购买晚观察的决定、448 个四头更新掩码均一致。购买的 224 条中更新掩码也全部一致。学习控制器的购买概率最大绝对差为 7.78e-7 以内。
- 早路使用同一早后验填充两个输入槽。先根据早路状态决定每批 32 条中购买哪 16 条，再读取晚路。为逐例核对，离线回放计算所有潜在晚输出。读取范围不等于现场仅取 16 条时的实际成本。
- 真实 Rust 模态投影器和 305 个 Cell 读出分片执行两端仿射运算，Rust 浮点适配器执行平滑动力学和解码后处理。控制器与更新掩码的比较仍使用 Python，分别代入 Rust 与 PyTorch 结果。掩码预测器仅用拟合集训练。数据支持这一对检查点的数值迁移，未对生成质量、其他种子或线上吞吐作独立判断。

## 在持有数据的机器上复现

在仓库根目录运行。需要工作区的 Rust 依赖已缓存、原始 GRID 目录和 `prefix` 目录及其上级保存的训练文件。请将 `GRID_ROOT` 和 `PREFIX_DIR` 分别指向数据根目录和首秒特征目录。

```sh
set -eu
work=$(mktemp -d)
runtime="$PWD/experiments/multimodal_output_portfolio/v7/runtime"
cp codex-rs/Cargo.lock "$work/"
cat > "$work/Cargo.toml" <<TOML
[workspace]
[package]
name = "joint-cells"
version = "0.0.0"
edition = "2024"
[[bin]]
name = "joint-cells"
path = "$runtime/joint_cells.rs"
[dependencies]
codex-hepta-neuron = { path = "$PWD/codex-rs/hepta-neuron" }
codex-hepta-types = { path = "$PWD/codex-rs/hepta-types" }
TOML
cargo build --offline --release --manifest-path "$work/Cargo.toml" --target-dir "$work/target"
python3 -B "$runtime/check_trained_cells.py" "$GRID_ROOT" "$PREFIX_DIR" "$work/target/release/joint-cells"
```

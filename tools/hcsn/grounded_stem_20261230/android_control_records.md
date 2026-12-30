# AndroidControl 单步观察解析

本地开发样本为公开分片 00000 开头 32 MiB。解析得到 **9 条完整演示、41 条单步观察、5,163 个可见且有屏内面积的节点**。41 个动作前观察的尺寸均为 1080×2400，空树为零。数据源 SHA-256 与统计见 `android_control_records_results.json`。本轮没有读取验收分片，也未测模型正确率。

## 原始格式与截断

字段依据 [AndroidControl 说明](https://github.com/google-research/google-research/blob/b58316bfe718ba898b4a6f332624186b17140061/android_control/README.md)、[AndroidEnv 的无障碍树定义](https://github.com/google-deepmind/android_env/tree/f27c21c0d9c4942d3745726e96af925785aab17d/android_env/proto/a11y) 和 [TensorFlow Example 定义](https://github.com/tensorflow/tensorflow/tree/v2.16.1/tensorflow/core/example)。脚本只用 Python 标准库，按这些消息的字段号读取需要的 protobuf 类型。

逐块解压单个 GZIP 流，分别校验 TFRecord 的小端长度和有效载荷的掩码 CRC32C。此样本解压了 36,751,518 字节，前九帧的 18 项 CRC 验证通过。第十帧头给出的总长度为 14,602,722 字节，现有 3,533,501 字节，整帧排除。缺少完整 gzip 尾部，无法核验整个压缩成员。默认拒绝不完整流，只有显式使用 `allow_prefix=True` 才接受这种前缀。完整帧校验失败、完整 gzip 中残留不完整记录、多成员或尾随数据都会被拒绝。

## 给模型的唯一输入

每次仅传一条记录，键为 `instruction`、`width`、`height`、`nodes`。同一动作对应 `step_instructions[i]` 原文和动作前第 i 个控件树。维度使用记录中的像素宽高，并对照 PNG 签名和 IHDR 的两个尺寸。解析器不解码图像像素，最终状态不生成决策输入。原指令可能在连续步骤中重复，未合并。

| 节点字段 | 语义 |
|---|---|
| `bounds` | 屏幕像素坐标 [left, top, right, bottom]，右下开区间，裁剪到屏幕 |
| `text`、`description`、`hint`、`class_name` | 文字、内容描述、提示及控件类。密码节点前三项清空 |
| `clickable`、`long_clickable`、`editable`、`enabled`、`scrollable`、`checked`、`selected`、`focused` | 原节点对应布尔属性 |
| `children` | 仅当前屏幕可见直接子节点的列表下标，每个窗口内部解析 ID，隐藏中间节点不跨层连接 |

只保留可见且裁剪后面积为正的节点。不传动作标签、控件动作枚举、包名、资源 ID、原节点编号、任务或步骤编号、全局目标、图像、其他步骤或历史。可见性依据无障碍标记，不保证遮挡和真实点击命中。该协议测量给定单步指令时的决策，不测从高阶目标自主规划。

## 离线重放

```bash
src=tools/hcsn/grounded_stem_20261230
python -B "$src/test_android_control_records.py" -v
python -B "$src/android_control_records.py" "$DEV_PREFIX" --allow-prefix --out "$NEW_OBSERVATIONS"
```

导出命令以私有权限新建观察数组并拒绝覆盖，标准输出仅给聚合统计。观察和原始记录都可能含敏感文字，应留在本地。模型进程只接收一条观察，不能获得原分片、整个数组或评分文件。评分侧可在同一准备进程中复用最近四个源文件的解析缓存。文件状态变化时重新读取，缓存不保留截图。超出缓存容量或切换进程会重新解析。

- `observations(path, allow_prefix=True)` 迭代各步对象，返回新解析的副本。
- `task_lengths(path, allow_prefix=True)` 仅供评分侧取得每段演示的步数，用于核对整任务全对数。
- `references(path, predictions, seal, allow_prefix=True)` 仅供独立评分侧使用。传入原分片路径、已封存预测 JSON 数组路径和独立留存的预测文件 SHA-256 十六进制串。先核对摘要、数组类型和步数，再解码并逐步返回原动作。单个摘要不能证明封存发生的时间或访问隔离，需要外部流程保留预测与封存依据。

八组不依赖数据集的测试覆盖 CRC32C 已知值、消息截断、错误帧、两种前缀处理、跨窗口 ID、隐藏节点、可见边界、密码值、标签字节隔离、任务步数、错误封存、PNG 尺寸和私有导出。解析器仅实现上述格式所需的 protobuf 子集，限制单帧不超过 256 MiB。

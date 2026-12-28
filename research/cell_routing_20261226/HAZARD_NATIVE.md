# 从标量流直接训练 HIA 终止模型

[冻结协议](HAZARD_NATIVE_PLAN.md) · [程序](hazard_train.hepta) · [构建记录](hazard_native_build.json) · [边界检查](hazard_checks.py) · [原始复算](hazard_replay.py) · [逐步摘要](hazard_stream.json)

**原生实现通过。** 在 ROG 上使用固定 HIA 自举工具编译两次，生成相同的 45,928 字节 Linux x86-64 动态库，未使用 Python 发射或备用实现。另一台 x86-64 机器核对映像后执行。宿主只把每个输入标量转为宽度和类别，追加结束事件。分桶、清零、计数、两级平滑、后验计算和每条串的重置在原生程序内执行。每次由事件重新训练，程序没有读入浮点参数。

|批次|完整字符串|边界事件|以 4000 为上限的调用|以 1831 为上限的调用|两种求和每串最大差，bit|
|---|---:|---:|---:|---:|---:|
|第一|2320|66096|17|37|1.78×10⁻¹⁵|
|第六|2900|87337|22|49|1.78×10⁻¹⁵|
|第八|1600|48203|13|27|3.56×10⁻¹⁵|

- 独立训练使用四端共 712 条文本、26,963 个事件。加一次只有训练的运行，共 166 次调用。两种分法的每一次都从首个训练事件开始，原生返回的 256 个整数、128 个读出概率及 201,636 行事件的四列 binary64 结果与顺序参考逐字一致。两种分法重复使用相同数据。表中误差是换回旧模型更精确求和时的差。
- 调用耗时合计 10.6872 秒，包含动态调用、缓冲区与保护字节核验，不含组帧、资源提取、参考解及调用后的完整比较。重复训练消耗包括在内。没有同条件 BP 速度对照。
- [异常帧和随机帧](hazard_checks_result.json)覆盖 187 个有效帧、50 个超范围或非法流、70 个长度和容量等控制。最初测试给最大帧再加了填充，超出宿主 131,072 字节上限，在调用前被拒绝。修正为仅在有余量时增加填充，各帧额外的 16 字节外部保护区不变。错误时输出均未改变。
- 顺序读出使用整数实现的有符号 binary64。此处不需要梯度，学习仅改变结束概率。原[三批效果](HAZARD_RESULTS.md)中中文仍输两种对照。未提供语言内容模型、硬件向量浮点训练或独立宿主采用的证明。

## 复现

遵循[有符号算术](SIGNED_MATH.md)准备编译器、源码和构建参数，按[基础输入](MASSIVE_DATA.md)准备公开压缩包。新输出目录须不存在。Python 3.12.3，Unicode 数据版本 15.0.0。

~~~sh
python3 -B signed_build.py "$HEPTA" "$work/hia/native-compiler" "$PROBE/hia_residual_probe.py" "$BIN64" "$work/hazard" hazard_train.hepta
cmp "$work/hazard/build.json" hazard_native_build.json
python3 -B hazard_checks.py "$work/hazard/kernel.so" | cmp - hazard_checks_result.json
python3 -B hazard_replay.py "$archive" "$work/hazard/kernel.so" | cmp - hazard_stream.json
~~~

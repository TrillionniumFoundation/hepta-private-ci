# 冻结输出头的跨环境算术诊断

原 `ndu-fitdev-portfolio-b388-colab-v1` 在严格的旧端点整数概率表复现门禁失败。准备与 FIT/DEV 选择已完成，但评估在第一个不一致断言停止；这不是完成的科学结果。该 Colab 会话随后不可用，原冻结表没有回收，因此不能依据本地复算推断原现场具体差异。

本地 NumPy 2.3.5 的旧实现、新实现和原记录共 820 个端点全部逐整数相同；原 Colab 使用 NumPy 2.4.6。版本差异目前只是诊断线索，尚不是已证明的原因。

这里单独登记一个新诊断程序。它只从完整 SHA256 固定的原归档读取五个成员：公开 encoder contexts、折分、FIT 模型、旧预测表和旧输出头源码。它不读取 POSTERIOR、目标媒体、DEV 评价系数或 TEST 目标律，不重新拟合、不重新选择价格、不交付新媒体。

新实现的两个端点与 Gram 矩阵无关。诊断用单位 Gram 调用原封存 `predict`，仅核对其 `p0` 与 `p1`，分别比较当前旧源码、当前新源码和归档预测表。所有差异保留完整整数计数、总变差与 argmin 前四名及其浮点十六进制表示。不得把 argmin 翻转归入无害的一计数舍入误差。

该诊断不修改原科学实验的任何判据。后续若需要固定 BLAS 环境或定义可移植的点积／并列处理规则，必须独立登记，并保留原失败；原 TEST 资料已被项目历史使用，任何新选择实验仍属回顾性研究。

执行方式：

```bash
python diagnose.py STRICT_410_DEPLOYABLE_TEMPLATE_HEAD.tar.xz ../fit-dev-portfolio-b388/allocator.py /new/diagnostic-output
```

`LOCAL_HEAD_REPLAY_DIAGNOSIS.json` 是先前本地只读复算的保留记录。新诊断的结果保存在独立输出目录，不改变源码封存。

# 真实 Laya scorer 原生重放与 GELU 数值资格

## 已验证结果

真实 scorer 的 6 个历史捕获组均保留原始张量形状 `[1, 7, 768]` 分别执行。完整 LayerNorm、768 行线性层、原行 LoRA、精确 GELU 和共享 scalar head 重放后的 `h1`、`h3`、`logits` 均与原始 Torch 捕获逐 bit 一致；18 项比较最大误差全部为 0。没有拼接六组改变 GEMM 形状，没有用 4 行裁剪矩阵替代原 768 行算子。

环境是 Python 3.14.4、NumPy 2.4.1、Torch 2.13.0+cpu，单线程 CPU F32。导入之后重放 wall time 0.078539677 秒，进程 user/system CPU 为 0.463121 / 0.080718 秒，峰值 RSS 243152 KiB。这里的导入后 wall time 与包含导入的进程 CPU 时间口径不同。

- 原生重放源：`full_scorer_replay.py`，SHA256 `682123f37ee0d5a3af7e8e89544aafb57725225bdf7e62e9c794c6cb132b7dc1`。
- 原始完整结果：`FULL_SCORER_BASELINE_RESULT.json`，11878 B，SHA256 `2668166899145dfc35c1b2b5f170ee548ea969ec2c5e704ffa293ed3354ec61e`。
- 新提取的 pre-GELU z：6 个原生 F32 数组，仅作私有研究输入；归档 116064 B，SHA256 `41c24b96f65d9c7fbad0ecbc76d8a4958dcba2dce9f25b50840d625efb7d8d04`。
- 最小完整 scorer F16 切片 1185794 B，SHA256 `242fbf9af6a180f06cf5cf355c4fb977d1495d3418494520d3cb344c09fe01df`。来自全模型 SHA256 `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` 的已验证字节范围；没有下载完整 643835514 B 权重。

## 实际算子与可编辑位置

| 层 | 原生算子 | LoRA 位置 |
| --- | --- | --- |
| scorer.0 | LayerNorm(768)，eps=1e-5，affine + bias | 无 |
| scorer.1 | Linear(768, 768) + bias | 输出行 0、1、2、3；A 为 2×768，B 为 4×2 |
| scorer.2 | GELU，approximate=none | 无 |
| scorer.3 | Linear(768, 1) + bias | 输出行 0；A 为 1×768，B 为 1×1 |

行 LoRA 执行顺序为 `base(x).index_add(-1, rows, linear(linear(x,A),B))`，没有额外 alpha 缩放。输出是七个候选共享的一行 scalar scorer；不能把它建模成七个独立分类头。末端随后 squeeze/float，并在原模型中按 marker mask 屏蔽无效位置。

本次重放来源 `laya_common.py` 的 SHA256 为 `09367ede4c900fba2116e3dfdfe857dce63aa717e773b63f91051a1bc1191e7f`，RowLoRA 原实现 SHA256 为 `64bfa801f4d98c795f64d76fedea70c377b5b9225a26d73c426893e5338be29d`。原 child adapter SHA256 为 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`。这些来源身份均由执行脚本校验。

固定 scorer.1 的 B 时，四个可编辑通道上的更新必须属于 B 的二维像空间。scorer.2 使用平滑 GELU，固定符号并不能生成精确仿射区域；联合 body/head 更新还含交叉项。后续求解必须显式处理这些结构和非线性误差。

## GELU 合成测试的原生补验

已独立审阅的冻结源码包 SHA256 为 `4a39992664a5b0a453cb287a480a4e60df43be8513fa8d089e682a21b5ee4119`，其中 `gelu_scorer.py` / `test_gelu_scorer.py` 的 SHA256 分别为：

- `75cdce8259112766a83bf6854e26c7008c3b584e3415a59b80363b6f06cae24a`
- `2754c1f2fced168721376cda7345f1a54bc6cea9b9f98b32453e95bbe6577ba5`

第一次真实尝试因原 Torch 环境没有 SciPy 而在前置 import 失败，尚未执行测试。失败结果保存在 `GELU_NATIVE_MISSING_SCIPY_RESULT.json`。随后只在本任务独立依赖目录安装固定 SciPy 1.17.0，不改原 venv，不更改 NumPy 或 Torch；wheel 35.0 MB，SHA256 `00fb5f8ec8398ad90215008d8b6009c9db9fa924fd4c7d6be307c6f945f9cd73`。原始安装报告与监督执行回执私有保留。

相同冻结模块最终在原 CPU Torch 环境执行 **8 run / 0 skipped / 0 failure / 0 error**。含导入 wall time 0.990299887 秒，CPU user/system 0.513626 / 0.083797 秒，峰值 RSS 249396 KiB。源码前后哈希不变。成功原始结果 `GELU_NATIVE_SYNTHETIC_QUALIFICATION.json` 为 3071 B，SHA256 `2ce0f36e44362936a7abbc74685fa2d9691bef9b56ee4b5aa79d4e09f5d2dfc4`。

## 结论适用范围

这次闭合的是实际局部 scorer 的输入/参数身份、完整原生浮点重放、pre-GELU 捕获，以及解析模块在合成输入上的 Torch F32 资格。六组来自三条已公开给本研究的历史 TRAIN 样本，不构成独立留出质量提升证据。没有 encoder forward、重新拟合、生产权重写入或 GPU 初始化；也没有宣称现有生产质量门已接纳外部评估。

此前 Colab 的 Fashion 训练阶段、封存后测试和 train-only 四逻辑分片 QR 等价资格均已完成采集。自有运行环境于 2026-12-30 16:41:47 UTC 确认释放，三阶段原始结果在释放前重新核对哈希；本次重放没有复用已释放的运行环境。

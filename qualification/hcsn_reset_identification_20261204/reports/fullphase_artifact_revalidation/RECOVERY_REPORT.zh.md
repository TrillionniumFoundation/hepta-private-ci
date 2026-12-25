# 原 Fullphase 产物恢复后的独立重验

这是丢失旧本地 /tmp 后对同一批原产物的 recovery revalidation。没有新增训练、GPU 执行、seed、样本或观测，也没有恢复旧验收报告的原始字节。新报告具有新的开始时间与 CPU runtime 元数据。

固定来源为 Git commit d25883906fbcf511d894ef7bcee8aac2ccb0e236。18 个原始分片重组为原 65003/65017 的两份 result.json 与两份 predictions.npz；分片、整文件及原 source/validator/helper 共 29 项身份检查全部通过。65003 使用原 v1 validator，65017 使用原 order-only v2；两个原 VALIDATION_PLAN.md 均按同 head 原字节恢复。

| 原 GPU seed | 新恢复验收检查 | 独立归档前向 | Argmax 差异 | 训练完成 | 原 half-step 门 | 两个 validation quality 门 |
|---|---:|---:|---:|---:|---:|---:|
| 65003 | 5680 / 0 fail | 60 | 0 | 8/8 | 4/4 | 各 7/8 |
| 65017 | 5680 / 0 fail | 60 | 0 | 8/8 | 4/4 | 各 7/8 |

每 seed 的 60 次前向由 56 个归档 checkpoint/test 前向和 4 个归档细步前向组成。它们不是优化轨迹重放；未恢复 Adam 状态或每一步训练梯度。最大 CPU/归档 logit 误差分别为 4.668776333272007e-5、5.1359929797101245e-5，与原容差相容。

plain_exact_short 在两个 seed 的 0.80 和 0.85 validation 阈值下都仍为 right-censored。不能将其用完 128 步的时间计作成功 time-to-quality，也不能把 8/8 执行完成写成 8/8 质量达标。全部原 GPU 计时保持原测量范围；新的 CPU 恢复耗时没有被称作训练速度。65029 没有在此重验。

本次恢复保留一个真实包装失败：第一次 CLI 调用遗漏相邻 VALIDATION_PLAN.md，两个 seed 在科学检查开始前抛出 FileNotFoundError。ATTEMPT1_STDERR.log 保留原错误。随后只补回固定 head 的原 plan，再执行原 CLI；没有修改 validator、helper、原数据、模型或任何阈值。另有 ROG 环境缺少 threadpoolctl 的预检失败，由 cloud_resources 单独保存；本地使用现有 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、threadpoolctl 3.6.0，没有安装依赖。

新报告 SHA256：

- 65003 RECOVERY_VALIDATION.json，609926 bytes：274be77e3d2b92e303d6e3f57ec31801f5b3b90449eef66f2167f2de59af212b。
- 65017 RECOVERY_VALIDATION.json，609942 bytes：6ba8e9f9555b4063ce5fc38daa1bccda908075a0853863074c553eb4f30c27aa。

完整报告按原字节分片保存，REPORT_PARTS.json / RECOVERY_ARCHIVE_MANIFEST.json 给出拼接顺序、全 SHA 和 immutable blob。RECOVERY_SUMMARY.json 逐 seed 保存真实 gate、质量删失、最终分数及身份；INPUT_VERIFICATION.json 保存恢复前的字节核验。结论复现的是原有 2-seed 开发集科学证据，不增加其统计独立性或外部泛化范围。

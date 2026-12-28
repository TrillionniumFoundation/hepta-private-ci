# 尾部风险字段：阶段 B 新文章验证

本阶段只验证阶段 A 已提交的参数选择，不进行拟合、调参或权重写入。

源码及新队列的抽样规则先固定；阶段 A 的实际系数、SELECTION 和结果提交完成后，再创建 BINDING.json，固定 A 的提交与两份输入文件的完整 SHA/字节数。命令必须显式提供该 BINDING 原始字节的 SHA256，验证通过后才允许读取新的 validation 数据。

运行命令：

```bash
python tail_evaluate.py --out /absolute/new_run_dir --binding /absolute/BINDING.json --binding-sha256 COMMITTED_BINDING_SHA256 --old-coefficients /absolute/original/COEFFICIENTS.npz --tail-coefficients /absolute/stage_A/COEFFICIENTS.npz --selection /absolute/stage_A/SELECTION.json
```

同一固定 Pythia-14M，16 篇新 validation 文章、每篇 2 个位置；固定 seed 2026122213，排除以前 seed 2026122202 的 16 篇 development 文章。文章 SHA 或 64-token 前缀重复时直接失败，不改抽样。

所有参数选择只来自阶段 A。保留父模型、旧均值目标字段、新 raw/selected 字段及 bias raw/selected 的全部结果；相同字段严格按矩阵字节去重，零字段合并到父模型。保护、训练目标、梯度和误差界的资格不能被本阶段的新数据覆盖。

计算采用原部署约定：F64 特征和字段加到缓存 F32 logits 后写回 F32，再全词表归一化。另用 NumPy 行矩阵向量积重构分数，并以独立 scalar math.fsum 实现重算 NLL、KL 和 task 聚合。每个唯一字段：常规评估 2 次 GEMM/32 行，独立参考 1 次 GEMM/32 行、32 次 matvec，共 128 行完整词表归一化；模型的 4 次骨干、4 次 head、32 行 head 和 2,048 个输入 token 另计，特征投影也另计。异常时记录部分耗时和已完成操作，未返回操作量标为未知。

主验收门固定为：A 两族均合格；选择非零完整字段；新文章 mean ΔNLL≤0、最差四篇 mean ΔNLL≤0、KL≤0.02；raw 完整字段的尾部改善超过旧均值字段至少 0.001；selected 完整字段的尾部改善超过 selected bias 至少 0.001。父模型回退不能算学习成功。

本次只有一个小型固定新队列。它可以检验这次候选的迁移表现，无法单凭一次结果建立总体保证、动态 NDU 时间一致性或完整训练加速。

原 PROTOCOL 和 BINDING 字节原样归档。完整观察 logits、hidden、features、标签、task 与前缀均保存，支持离线指标核对。实际执行失败、原候选结果和所有门均保留；不自动重跑。

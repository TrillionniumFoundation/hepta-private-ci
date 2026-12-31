# Pythia 首轮实际失败与严格加载静态审阅 V1

本目录保存同一次已收集、已释放的正常 Colab 实际失败，以及独立官方源码审阅。固定公开 checkpoint 的一次获取与完整重哈希成功；科学子进程在严格 state load 失败，forward 和候选均为零，原异常具体文本缺失。匹配参数可能已部分复制，数量未知。

官方固定版本确认了输出头从 embed_out 到 lm_head 的迁移，并定位原 runner 的两处旧名称。实际 checkpoint 完整 schema 尚未保存；此静态差异不是已经确定的原失败唯一根因。下一版必须记录并核对完整键、shape、dtype，只允许官方依据支持的一一重命名，再 strict=True。

实际结果与静态审阅分别保存在两个子目录，原字节和失败状态不变。156 项只读 postrun 核对与 AST 分析均不是成功模型实验。历史另一 fetch 的 UNKNOWN 保留；资源生命周期成功不等于科学通过。新兼容运行另行冻结，未纳入本版本。

根协调者完整阅读两份中文结论和公开清单，并按清单核对所有发布字节。详情、成本与来源见 actual_failure/READOUT_ZH.md 和 independent_static_review/PYTHIA_STRICT_LOAD_STATIC_REVIEW_V1_ZH.md。

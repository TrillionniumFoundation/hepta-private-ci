# 固定补丁重放的公开审核说明

本目录发布已完成的公开 Qwen 固定补丁重放材料。实际模型执行只有一次成功的 v2 七条件矩阵；v1 在准备脚本异常处终止、0 前向。编辑器自主搜索、传统训练比较和保留能力 suite 均未在本 pilot 执行。

## 来源与冻结

官方仓库：https://github.com/y3nk0/weight-space-programming-study ，访问 2026-12-30。
commit 为 `82a218c340b4ba32b5f224d552100090cd70a69e`；tree 为 `2e5f9ece62d4fb5d623c827b79c104d87bf72ce9`。旧清单 tree 字段误填已通过单独更正投影披露，原清单与失败 payload 保留。模型固定到 Qwen/Qwen2.5-0.5B revision `060db6499f32faf8b98477b0a26969ef7d8b9987`，494,032,768 参数，权重文件 988,097,824 B；delta 35,197 B。

实际 scientific runner 与准备 wrapper 在此保持原 bytes。为了移除账户标签，公开 v2 protocol 的 `revision_from.original_attempt` 和 bundle 中该标签被改为通用名称；公开结果中相同元数据同步投影。**公开投影不是执行时原文件的逐字节替代品。** 每个文件的执行时/保留原 SHA 与公开 SHA 同时列于 PUBLICATION_MANIFEST.json。原 `protocol_sha256` 字段仍指执行时协议。所有科学参数、输出、评分、成本和随机种子未变；没有重新运行模型。

## 预先固定的比较

16 个 demonstrations、30 dev、114 test；capital seed=2。七条件为 base zero-shot、base 16-shot、author delta、同三张量/同稀疏支持/同逐张量范数的三个固定随机方向，以及完整恢复后的 base。FP32、greedy、left padding、batch 32、关闭 TF32。原长度规则读取 train/dev/test 答案 token 长度，得到固定 max_new_tokens=8；这一标签长度先验明确保留。

官方前缀容许评分与严格归一化首行匹配同时报告。严格指标不是原始字符串逐字节匹配，也不是人工语义判题。三个聚合分数对齐作者报告不等于全部历史生成相同。严格 author delta 为 100/114，ICL 为 110/114；本 pilot 不支持宣称编辑优于 ICL。

## 实际成本与控制

实际成功任务 60.262 秒、科学子进程 31.034 秒、224 forward、0 backward、0 editor API；下载公开资产 999,632,728 B，依赖 wheel 下载 0。v2 T4 已正式释放。v1 科学停止、结果已收回，但正式 reservation retirement 尚未成功，最后同原请求检查返回 ACCOUNT_OR_REQUEST_BUSY；另一个旧只读管理 PTY 仍 unknown。详见 RUN_LEDGER.public.json，不推断锁的持有者。

本地 `audit_saved_replay.py` 仅从固定数据与保存的原始生成重算评分，无 Torch、无模型载入。它验证全部 798 个样本条件的原评分和严格评分，以及数据摘要/顺序、作者历史输出一致数、随机输出一致数和严格回退案例。`analyze_replay.py` 给出描述性区间与配对表；固定国家列表不能当作独立随机抽样总体。

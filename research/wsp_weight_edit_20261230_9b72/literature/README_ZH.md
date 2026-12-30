# 公开 Weight-Space Programming 固定补丁重放

本包包含实际完成的七条件模型重放、原失败历史与独立评分核查。它不重现编辑器自主搜索。开始阅读 `RESULTS_ZH.md`、`REPLAY_AUDIT.public.md` 和 `RUN_LEDGER.public.json`。

## 主要结果

114 个固定 test 项上，原评分为 base 3、16-shot ICL 110、作者补丁 103、三个随机控制各 3、恢复后 3；严格归一化首行匹配分别为 2、110、100、2/2/2、2。四次张量恢复逐位一致，最后 114 个原始生成与 base 完全一致。224 次 forward，0 backward，0 editor API。局限和完整实际成本见结果报告。

## 无模型审核

在本目录运行下列命令只审核已保存结果，不联网、不下载模型、不使用 Torch。输出路径必须是尚不存在的新文件。

```bash
python -B audit_saved_replay.py --output score_audit_local.json
python -B analyze_replay.py raw_v2/pilot_result.json --output analysis_local.json
```

`ACTUAL_OUTPUT_AUDIT_V2.json` 是最初的独立审核，`SCORE_AUDIT_REPRODUCTION.json` 为原文件的可执行核查。公开原始结果的传输标签已投影，因此新审核的 input SHA 会与最初原字节 SHA 不同，评分与数据相同。映射见 PUBLICATION_MANIFEST.json。

## 模型重放入口

`task_v2.py` 是小于 262,144 B 的单文本 bundle，包含准备阶段与科学子进程；准备从固定公开来源获取约 1 GB 资产，科学阶段使用 local_files_only。`build_colab_task_v2.py` 可从分离的文件重新生成。只有在合适的已授权独占临时运行目录与资源合同内才执行，原私有任务 ID 不应重放。

成功运行使用 Tesla T4、Python 3.13.18、Torch 2.14.1+cu130、Transformers 5.24.1；完整环境在 preparation_result.json。固定预算为准备 110 秒、科学子进程 480 秒、适配器 600 秒。包不包含模型或 delta 二进制；未在本次发布时重新执行科学实验。

此目录仅公开原任务的运输标签/云临时路径投影，所有执行时源摘要仍保留。论文、代码、模型的来源及许可见 THIRD_PARTY_NOTICES_ZH.md；不要省略 upstream/LICENSE。

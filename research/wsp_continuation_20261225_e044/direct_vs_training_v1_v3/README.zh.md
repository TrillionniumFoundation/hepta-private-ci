# 本轮 Direct 与 Head-Adam：v1–v3 完整既有工件交付

这是 e044 工作线、同一 172222 字节 E6 controller 的三个 32 train /16 selection /64 test 实验。它不替代此前 128 TRAIN、152955 字节 controller 的 LS159_COMPLETE_STUDY_RAW 历史包；两者已按实际 archive 内容和 protocol 核对。

## 保留的科学结果

| 版本 | 实际编辑/求解对象 | 原结果 |
|---|---|---|
| LS159 v1 | 新增 159 维残差子空间；共享球直接谱解与 4096 步 Head-Adam，同编译二次目标 | 直接法二次证书更紧，但所有选择候选违反调用预算，按协议回退 E6；raw direct 无端到端提升 |
| call-price v2 | 固定 λ 菜单的预算定价 teacher；仍为新增 159 维残差 | 所选 Direct/Adam 在 test 退化为同一根终止策略，mean 门失败；负结果保留 |
| original Head147 v3 | 真实原 w2[:3,:48]/b2[:3] 写回、保存后精确范数、原 Actor 重跑；Direct 与固定 Head-Adam | 原参数写回成立，但所选策略 risk/calls 门失败；研究 staging 整 gzip 恢复 |

三者的源码、冻结协议、模型/独立 law 身份、train/selection/test publics 与 seed、二次编译数据、求解/证书细节、全部保存的参数候选、完整 PMF、原评分/失败门、配对统计及原日志都保留。v1/v2 是新增残差读出，不冒充原网络参数修改；Head-Adam 是冻结 encoder 的头部训练，不冒充完整网络 BP 对照。

主要阅读入口：恢复后的 `neuron_audit/NEURON_AUDIT.zh.md`、`LS159_V2_RESULTS.zh.md`、`HEAD147_V3_RESULTS.zh.md`，及各原 RESULT、CANDIDATES_SEALED、STATISTICS。v3 原生写回/负质量身份绑定的补充说明与已有桥接审计也保留，完整原生事务数据库由此前单独交付，不在此重复。

## 去重与逐字恢复

`MANIFEST.json` 将原相对路径映射到完整内容摘要，`objects/` 仅保存唯一字节对象。原阶段 ZIP 的压缩 payload、local header、descriptor 和 central directory 都按原字节保留。恢复时仅拼接原压缩片段，**不重新压缩**，因此连原阶段 ZIP 自身的完整 SHA256 也可恢复。普通文件直接复用相同 payload；相同 E6、learner、候选、源码及 phase 副本只存一份。

在一个新的空目录中取出顶层恢复程序，并运行：

```bash
python3 restore_archive.py --archive Hepta_WSP_Direct_Vs_Training_V1_V3_20261225.private.zip --destination recovered --receipt restoration_receipt.json
```

程序只写入原始工件副本，校验所有存储对象、所有完整文件及原 ZIP 每个成员的摘要；它不导入科学模块，不训练、不评分、不重新执行审计，也不向远程主机发送请求。目标目录与收据必须不存在，避免覆盖已有证据。

原目录布局和源码均保持。原 host 脚本中的历史绝对路径、request ID 和执行环境身份也原样保留；重新开展科学运行需独立工作目录与相应输入映射，不能直接覆盖封存实验。包中没有 Python/NumPy 二进制环境、上游大型基模或下载 wheel。

## 明确的历史边界

1. 所有曾单独保存的候选参数与 checkpoint 均逐字保存。未单独持久化的 selection α 候选保留原 rawδ×固定α recipe、完整指标与失败门；v3 还保留其原 edited-checkpoint SHA 和实际范数收据。没有事后制造文件并称其为当时原件。
2. v1 保留内部 CPU、冻结 runtime、完整 stdout/stderr 和原报告；当时没有单独留存 v2/v3 式外层 RLIMIT/RSS 回执。此缺项明确保留，未回填或伪造。v2 和 v3 的实际资源包装收据齐全。
3. v2 的原远程 staging 记录保留 `UNKNOWN_REMOTE_STAGING_ONLY`，原 idempotency key 为 `wsp-e044-ls159-v2-upload-fit-r1`，预留科学 request 为 `wsp-e044-ls159-lambda-fit-v2-r1`。后续相同身份恢复的相对 executable 拒绝与远程路径 FileNotFound 观察分别存档，不重写历史 UNKNOWN，也不把 staging 当作云实验。
4. v3 官方 Colab plan 的 auth 失败及全部 Colab/Kaggle readiness 收据保留。三个版本科学结果来自已记录的本地执行；没有补派云科学任务。
5. v1/v2 的独立数学/源码审查及既有 TRAIN 归因、v3 的静态、功能、真实词边界与独立结果审计全部按既有记录纳入。本次仅做打包及字节恢复核验，没有重跑这些审计。

`COVERAGE.json` 给出各协议、模型身份和明确范围；外部 BUILD/RESTORATION/Library 回执提供本次交付记录。本包不宣称模型质量提升、生产采用、当前 Pocket 大模型完整备份或未来总体收益。

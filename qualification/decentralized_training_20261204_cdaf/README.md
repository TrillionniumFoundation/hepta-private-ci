# Decentralized trajectory learning and useful-work audit

[完整中文审计、实现结果和剩余门](AUDIT.zh-CN.md)回答两个仓库中的真实接线、
在线轨迹学习、Cell协作、Neural Circuit、HIA、权重编辑/BP、模型效用与共识问题。
这是有冻结版本和证据边界的审计快照；不是所有源码的逐行安全认证，也没有声称
系统已形成独立foundation model或全部blocker已闭合。

## 已发布代码与资格

| 交付 | 固定提交 | 实际限定结果 |
| --- | --- | --- |
| Chain router独立读回 | `0952922ecb156c402fcbe12b502f814e95596b95`，PR #1064 | 80项suite、256固定数值对照；不执行模型 |
| Chain Darwin/当前映射 | `74f36e5b7cfbce13dd73e98f25dd37bef06d7a94` | 96项本地控制；实际Linux lanes通过，macOS cancelled未知 |
| Chain嵌套源码pin | `ce8fa71391c91eaaddaaaff2c5944003d4864e43`，独立分支 | 实际loader链及2,652条映射；完整131项新CI尚未执行 |
| Cell多来源statistics | `8a555f83d0ce3696ffcd26f7ad24c778a7f9cb22`，PR #7997 | 345项package通过，保留逐来源上下文 |
| Circuit恢复与主线组合 | `da959a4f229bf042310cef10e2827edfb453464a`，PR #7998 | 128项package通过；实际全CI有外部环境失败 |
| Cell完整主线依赖组合 | `3a001eaa79bdfc149d42afbd3120a327c80a1939`，PR #8000 | 375项package通过；新CI九个失败job均有OCI 401 |
| 持久训练owner | `113391e5bb2a6e11f70c9f3fd8f470ab622f3acc`，独立分支 | 385项package、真实子进程中断/冷恢复；不含生产授权adapter |

Agentd/Worker真实capture、新Decision准入、snapshot/ABA拒绝与dense ordinary
loader正在最终同源组合上资格验证。较早capture阶段有真实双进程通过记录，
随后发现并修正的snapshot/incarnation问题没有用旧通过结果掩盖。
独立dense审查的初稿缺陷与v3修复均在`dense_artifact_loader_review/`保留；
审查结论明确为source fixed/native pending。

## 证据与复核入口

- [全树版本清单](SOURCE_INVENTORIES.json)：两个gzip保存所有路径、mode和Git对象。
- [反馈、负迁移、回路稳定与持续评估证明](FEEDBACK_AND_ADAPTIVE_EVALUATION.md)：
  原14项精确结果，不等于14个用户实验。
- [撤回与父模型来源影响](WITHDRAWAL_AND_LINEAGE.md)：三项Fraction检查，
  区分当代统计减法、停用依赖工件与真正反事实机器遗忘。
- [资源增长推导](RESOURCE_SCALING.md)：来源复制、row ID、parent prior与完整成本。
- `RESEARCH_EVIDENCE_PACKAGE.zip`：原PEN来源退化诊断和外部UJI固定迁移，含失败尝试。
- `METADATA_FOLLOWUP_SUPPLEMENT.zip`：评估后元数据补查，没有倒填预注册假设。
- `REPRODUCIBILITY_SUPPLEMENT.zip`及[离线复核说明](research_replay/REPRODUCIBILITY.md)：
  数据、四模型、原C/ELF、许可证及可重定位adapter，明确未保留的旧逐行输出。
- [完整CodeQL结果逐条审查](ci_observations/codeql_095/README.md)：981条独立结果，
  原六份SARIF和181个源码/门控文件；两个历史正则缺陷未被隐藏。
- [原priority性能失败](ci_observations/priority_095/README.md)：原始调用链与投影，
  不重跑53分钟原矩阵，不改变四秒/六层/配额门。
- [新Hepta CI](ci_observations/hepta_integration_8000/README.md)与
  [Chain实际follow-up CI](ci_observations/chain_followup_74f/README.md)：
  确切head、完整失败日志、取消/缺失日志及未完成的安全门。

`PACKAGE_INDEX.json`为本目录各文件的bytes/SHA256/Git blob清单，排除其自身；
封存ZIP内部manifest保持原始字节。阅读副本不替代完整封存包。
各复核脚本只在各自说明的完整输入布局下运行。

## 当前边界

真实source-use和model-update授权仍须来自原owner；fixture或同名digest不能生成
生产权限。全用户净收益、学得Circuit优于同预算强flat、全生命周期训练加速、
抗复制/联盟经济模型、原压力门和独立foundation-model能力仍缺相应证据。
已暂停的小时任务没有重新启用；没有以20/24小时占满算力的实验替代研究推进。

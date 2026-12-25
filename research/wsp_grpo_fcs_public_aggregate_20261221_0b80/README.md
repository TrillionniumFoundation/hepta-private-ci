# 公开 WSP / GRPO 与 FCS 复核

[完整中文报告](publication/REPORT_ZH.md) · [40 项精确结果 CSV](publication/COMPARISONS_40.csv) · [双面板图](publication/FIGURE_2_PANEL.png) · [8 族 Holm 汇总](publication/HOLM_8_FAMILIES.csv)

固定 Day333/wsp-vs-grpo 提交 a9cfdb72605d3ad4230113fa683582ed620ce9b9，保留 16 份 MIT 原源码和全部 20 组 / 40 项比较。原代码合成资格与汇总整数核验唯一运行一次；本研究没有重跑真实模型或原配对预测。

- 180 个边际显示全部对应唯一整数计数。
- 原 FCS 16 合成流、816 运输表 / 1,632 上下界见证及 6 个非法输入拒绝通过。
- 原发布 p 值的 20 项族内 Holm 敏感性：严格准确率 GRPO 18 正向、WSP 11 正向；原基线解析子集 GRPO 10 正 / 1 负、WSP 1 正 / 1 负。
- 净 U 减少不等于真实 U→S 流量；完整紧界和端点见证保留。
- 7 个派生显示差均小于 0.0001 个百分点，不据此作实质异常判断。

[原执行](ORIGINAL_EXECUTION.json) · [冻结协议](PROTOCOL_FROZEN.json) · [唯一结果](audit_once/RESULT.json) · [独立保存结果审阅](peer_review/SAVED_RESULT_REVIEW_ZH.md) · [原来源与许可](PINNED_SOURCE_IDENTITIES.json) / [MIT](vendor/LICENSE)

[Git 完整读回回执](delivery/GITHUB_DELIVERY_RECEIPT.json)记录 9 次 CAS 提交：每次源码 / 文档增量小于 500 行，机械输出单独保存。50 个原发布文件逐字读回一致，包括 PNG 全字节；报告渲染成本独立记录，未重算原 p 值。

当前 Library 配额阻止新上传，未删除旧用户档案。完整 ZIP 的本地位置、长度与 SHA 见回执；Git 保留全部独立源、结果、图表及执行证明。

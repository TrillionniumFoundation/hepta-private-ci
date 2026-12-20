# 固定 Q147 点：原始验证结果与恢复交付

**原始 RESULT 已从成功保存的私有证据包恢复，并逐字补交。** 先前宿主离线时发布的结果重述与源码交付保留在 Git 历史中；此次恢复没有重新运行科学程序。

- [RESULT.json](RESULT.json)：原 6,836 字节完整结果，SHA-256 3fe8efaef46f0dd7481bbb1350fe3cca1d2f52ea67bf3fdc441f7d788dc48bb7。
- [VERIFIED_FIXED_POINT_PUBLIC.json](VERIFIED_FIXED_POINT_PUBLIC.json)：原运行结束后生成的聚合文件，也按原字节恢复。
- [RESEARCH_REPORT_ZH.md](RESEARCH_REPORT_ZH.md)：已明确标识的新中文结果重述。其基线比较、成本与墙钟已再次同原 RESULT 核对一致。
- [ORIGINAL_RESULT_RECOVERY_PUBLIC.json](ORIGINAL_RESULT_RECOVERY_PUBLIC.json)：恢复、全包 CRC／SHA、源文件身份与公开范围的记录。

固定设计结论不变：原 36,364 约束通过，原 Actor 13,452 次与 66 law DAG 完整完成；reference／R3 的 26,904 个 state-law 值中 20 改善、其余相同、零下降；选定根增量约 0.0125。Belief 等固定通道逐位不变。这里只验收归档 33-world 设计，没有 fresh OOS、live Trader 或全局 NDU 最优结论。

原 LP 的独立超时事件及 accepted=false 保留在相邻 wsp_q147_linf_lp_20261220_4e1f_r1 目录；本目录成功属于其已冻结点的新验证事件。所有失败和成本仍累计。

## 保存结果的追加审计

[逐世界与完整成本说明](WORLD_AND_COST_ACCOUNTING_ZH.md) 确认两个改善 root-law 来自同一世界，10 个独立状态在两套 law 下改善。十个研究事件保留全部失败后的记录 wall 合计 756.851031524998689 秒；本次只读审计另记。完整数字分别见 [世界聚合](WORLD_GAIN_ACCOUNTING_PUBLIC.json) 与 [成本账本](RECORDED_COST_LEDGER_PUBLIC.json)。

[并发 49d 范围审阅](PARALLEL_49D_SCOPE_REVIEW_ZH.md) 区分固定 BP4/H/2288 标签的顺序 F32 排除、50 状态一维共同偏移空集、24 次 HIA 功能资格，以及本目录的 F64 价值安全成功点。这些结果的域与合同不同，不互相替代。审阅未重跑任何模型或科学程序。

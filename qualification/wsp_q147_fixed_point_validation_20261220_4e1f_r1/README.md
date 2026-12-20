# 固定 Q147 点：原始验证结果与恢复交付

**原始 RESULT 已从成功保存的私有证据包恢复，并逐字补交。** 先前宿主离线时发布的结果重述与源码交付保留在 Git 历史中；此次恢复没有重新运行科学程序。

- [RESULT.json](RESULT.json)：原 6,836 字节完整结果，SHA-256 3fe8efaef46f0dd7481bbb1350fe3cca1d2f52ea67bf3fdc441f7d788dc48bb7。
- [VERIFIED_FIXED_POINT_PUBLIC.json](VERIFIED_FIXED_POINT_PUBLIC.json)：原运行结束后生成的聚合文件，也按原字节恢复。
- [RESEARCH_REPORT_ZH.md](RESEARCH_REPORT_ZH.md)：已明确标识的新中文结果重述。其基线比较、成本与墙钟已再次同原 RESULT 核对一致。
- [ORIGINAL_RESULT_RECOVERY_PUBLIC.json](ORIGINAL_RESULT_RECOVERY_PUBLIC.json)：恢复、全包 CRC／SHA、源文件身份与公开范围的记录。

固定设计结论不变：原 36,364 约束通过，原 Actor 13,452 次与 66 law DAG 完整完成；reference／R3 的 26,904 个 state-law 值中 20 改善、其余相同、零下降；选定根增量约 0.0125。Belief 等固定通道逐位不变。这里只验收归档 33-world 设计，没有 fresh OOS、live Trader 或全局 NDU 最优结论。

原 LP 的独立超时事件及 accepted=false 保留在相邻 wsp_q147_linf_lp_20261220_4e1f_r1 目录；本目录成功属于其已冻结点的新验证事件。所有失败和成本仍累计。

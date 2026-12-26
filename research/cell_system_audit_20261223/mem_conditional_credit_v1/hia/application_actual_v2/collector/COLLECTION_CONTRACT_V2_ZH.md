# V2 原件收档器：静态交付与边界

本文件描述新收档器，不授权 SDK plan、execute、collect 或应用调用。V1 收档器和已发布失败原件保持原字节。本轮只写新文本、读取文件身份；未导入/运行收档器，未再运行任何 checker、oracle 或 33+6 案例。

## 精确输入

- 实际 request：cell-fcf2-mem-direct-quarter-qualification-v2。
- 实际 normal plan digest：9f258f2f7193d3503ed63060341f1ee811f804e94b8eca5bcae7e12f4d0ff8b8。
- 实际 wrapper：53341593ba7066fc67518d1a657b96344c7fc0c0cd1cc02c75b8dd9180d1f934。
- 原23科学源、30成员原输入包、实际 ELF、frame 与 admission 不变。
- 唯一未来运行输入是 root 已完成的 SDK collect stdout 原件及其 bytes/SHA；目前不预填该文件身份或结果。

## 相对 V1 的必要增量

保留 V1 的13产物/八part、压缩与展开边界、所有成员逐SHA与回读、完整原日志、原科学checker文件清单、33次原native RETURN和6host原结果绑定。新 collector 仍不执行上述检查器或数值 oracle。

新增 metadata-only 路径核对原 ISOLATION_BEGIN.txt、ISOLATION_AFTER.json、TOOL_OBSERVATION.json、资源 attestation 与 CHILD_ENVIRONMENT_HANDOFF.json：
1. 原11整数 capsule、原flags、同PID/PGID，SDK科学子进程PID与实际隔离后PID一致；原同组exec一次。
2. 实际 isolated/ignore_environment/no_user_site/no_site/dont_write_bytecode/safe_path 与 optimize 完整固定；/dev/null pycache prefix。
3. deadline 精确等于第一次入口 clock + 300s；原封包计时与单次terminal样本保持次序。原PASS才要求该样本在deadline内。provider bootstrap 仍在首次入口样本之前，不被倒算为已测。
4. parent/child键集合只差PYTHONPATH；原出现/长度、被省略值长度/SHA、无新增或其他改变、parent unchanged 原断言；原child EXECUTION_INPUT确认 forbidden override 空集。
5. 完整rootGO与SDK两项私有输入的原pin；新rootGO只允许同PID隔离与child单键省略。派生childGO、实际固定-I/-S/-B argv、实际Python/limits、原结果与原预算一并绑定。
6. 原child/inner单调区间嵌套；PASS的inner<=120s。subprocess timeout=150s不被误写成包含spawn/留存全部尾部的精确150s墙钟。

## 不能据此宣称的事实

收档器能比对原键集合、长度、原SHA、flags、时钟和输入，但非空PYTHONPATH及完整环境值刻意未留存，不能在收档时独立重算其值hash。parent unchanged来自固定源码执行时的前后比较与原receipt；不是任意未知程序环境来源证明。结束报告写入、print、exit与最终进程状态仍需要root核原权威h/provider终态。

## 失败、缺件和成本

先复制原产物/日志，再解包并保存原字节。metadata缺件为INCOMPLETE；验证异常为FAIL；它们不会生成qualification PASS。即使原provider失败，只要完整字节归档核对完成，COLLECTION_CHECK可表示PASS_RETAINED_BYTES_ONLY，而RETAINED_SUMMARY仍明确失败/未知资格，不能混同。

原BEGIN/RETURN和上界沿V1保留。缺少marker不变成0调用，source失守保持未知上界。若13件不齐，已取得字节仍保留，收档失败且不捏造完整归档。旧V1原失败不重写。

## 运行待绑定

root提供 actual collect stdout FilePin并审本源码后，才可唯一执行纯元数据收档。输出必须是全新 application-retained-v2，原内部门90s；建议外层120s、512MiB、CPU100%、nice15。该资源只覆盖收档，不扩任何科学预算。输出 COLLECTION_CHECK_V2、RETAINED_SUMMARY_V2、V2_HANDOFF_REVIEW 与原件；本交付没有实际运行结果。

# R349 local/paired V2：仅 IO 保留继任

状态：SOURCE_ONLY，未导入候选，未执行保存再分析、故障测试、科学入口或 H。Root 已明确原 V1 未派发；新 V2 不冒充任何已执行作业的续跑。

原包保持：93eca6b6ed32d1d11beaf95f2bc926274e745601，230770 B，SHA256 677c3af643ed95917e0a04e414d2c47d84e62f5c0b6a876deb5edf968e40933a。六个变更文件的完整旧正文放在 before/，完整正反差分为 SOURCE_DELTA.patch；其他原成员均逐字保留。

## 1. 成员、归档与缓冲的首因

原 Saved 构造使用 with tarfile.open；成员读取或 pin 检查失败时，归档关闭的后续异常可能覆盖原异常，成员 extractfile 流也没有显式关闭。V2 的 member_bytes 在成员读取时保存 primary，对成员流独立 close；读取失败后 close 又失败，仍抛出原 primary 对象，close 异常进入 late_errors。若原本没有错误，close 失败成为 primary。成员关闭标签在资源取得之前构造。

外层归档循环也先保存 primary，随后独立尝试 archive.close 和 buffer.close。一次清理或清理错误记录失败不应跳过另一个已经登记的关闭；record_late 本身采用原有的尽力记录方法，不反向替换已持有 primary。没有 catch 后继续数值工作，没有重读成员绕过 pin，没有重复求界。

此范围是源码中的异常对象传播和独立清理路径。Python 无法继续执行 finally、进程被杀或存储持续失败时，不承诺完整晚错列表或最终 RESULT 必能写出。原异常被重新抛出；本次未运行故障注入，不把静态审阅称为实际故障资格。

## 2. 构造中途成功读取的后核

read_regular 成功返回完整归档 bytes 与前后 metadata 后，Saved 立即将该真实读取记录放入调用者拥有的 result['archive_before']。后续 whole-pin、成员解析、成员 pin、协议或原矩接合即使失败，原记录仍在外层。

最终化的 archive-after 依据这个记录执行独立完整只读回核，而不再依赖 Saved 构造已经成功赋给外部变量。config-after 和 source-after 仍为独立动作。后核失败只在没有 primary 时成为首错；否则保留为后续错误。若 read_regular 自身没有成功返回，V2 不捏造读取成功记录，也不把未知读范围写成完整。

新增模块级 verify_archive_after 与原实例方法复用完全相同的 whole hash、大小和 metadata 判断。源、配置、归档的原读取帽不变。

## 3. 文案与依赖 pins

原程序已对全部 108 个 raw 构造直方图；其中 36 个 train 直方图不用于拟合，72 个 calibration 直方图用于核原矩。THEORY 和 PROTOCOL 仅改正这一描述，158976 原索引计数与实际循环不变。

CONFIG 只更新两个 IO 源的 pins 和独立输出目录；LOCAL_INVOCATION 只更新 V2 源/配置/输出路径及对应 pins。沿用原 schema 是接口不变，并非将 V2 伪装为旧执行。paired_bounds.py、六个 inputs 原件、菜单、δ、work/位数/时限/内存/输出帽、历史负值、adopt=false 全部不变。

本包顶层 STATIC_REVIEW*.json、STATIC_FINAL_JOINS*.json 和 STATIC_BUILD_FAILURE_001.json 是原 V1 历史记录，原字保留，不能当成 V2 pins。V2 当前身份与仅 AST/字节核对见 STATIC_V2_REVIEW.json、V2_FROZEN.json。没有新的数值通过主张。

## 4. 数学审阅范围

第二轮反例压力报告在 reviews/STRESS_REVIEW_ZH.md；代码定位在 reviews/MATH_CODE_LEDGER.json。六个重点数学接缝在原 E0、同一 law/费用/clock 与完整支持前提下未发现确定错误。该结论与上面两项实际 IO 缺口分开记录。

原 BoundInconsistency 语义不变：流程可以 complete=true，但 bound_rows_complete=false 或 new_root_comparisons<8；不能把流程收口冒充八根均有有效新界。V2 没有执行，因此也没有新的界数值、排名或正结果。

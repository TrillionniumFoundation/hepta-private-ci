# Identical-feature batch V2 — exact qualification

本包保存一次真实数值资格；原V1在线核与旧Woodbury较慢的事件未改动。结果：112阶段、11747检查通过，四个主批次的原16面参数字节不变，0新forward/目标。完整成本与边界见 [中文结果报告](IDENTICAL_FEATURE_BATCH_RESULTS_20261221_ZH.md)。

- 原科学源码/62输入/实际runtime：execution-bundle-v1/EXECUTION_FREEZE.json。
- 一次原H请求：PLANNED_SINGLE_EXECUTION_V2.json；权威启动/终态：authority/SCIENTIFIC_START_RAW.json、authority/SCIENTIFIC_TERMINAL_RAW.json。
- 所有115个科学输出：execution-bundle-v1/execution-v1/；RESULT、COUNTS、STAGES、LAUNCH_RESULT、OUTPUT_MANIFEST均原字保留。
- 完整14份numeric state、7份2560成员、全部48面系数和控制FitResult均在上述目录；不只保存摘要或最佳面。
- 独立只读518项校验：readback-v1/；其原源码：postprocess-v1/readback_saved_outputs_v2.py。
- 不增加求解的成本聚合：SAVED_STAGE_COST_ANALYSIS_V2.json；原CPU/wall及所有零/失败字段都保留。
- 原core/theory候选和driver冻结历史：history/candidate-v1/、history/driver-candidate-v1/；不得以最终运行状态覆盖其当时“未运行”声明。
- 早期只读输出宽度metadata的schema失败也保存于execution-bundle-v1/preparation/与authority/；不属于数学求解失败或科学重试。
- ROG_CAPSULE_MANIFEST.json是传输前230成员子集清单；PACKAGE_MANIFEST.json是增加原冻结历史与主机接收材料后的最终全包清单。两者作用域不同，不改原清单。
- archive仅用于运输，完整身份在包外DELIVERY_RECEIPT.json。Git发布展开本包，相同输入可复用同一Git对象，不必重复嵌入压缩大包。

16MiB总输出/4MiB单文件仅为本次硬限额。实测11924773字节通过；一般16384-bit Fraction上界不能保证所有输入装下。该研究数值接口仅接受严格相同feature字节、固定Problem/Frame/anchor与有界原成员；不代表任意低秩更新、生产授权或普遍BP优势。

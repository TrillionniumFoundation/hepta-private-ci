# B2 V4 单行接线修订：末端独立静态核对

结论：GO_STATIC_WITH_LIMITS，仅批准该修订的源码语义；没有运行或授予正式研究执行权限。

逐字读取 V4 selection_coordinator.py（8102 B，SHA256 317a4747992a855c3de671c80313f2ef8f2f7d2b2ee98c44c5d93e295d01c543），与先前实际读取的 V3（8087 B，f947577e1f4942feeca2a759bb645d5bef86bc0bfbd2480b232d1a3e9177fb7f）作全文字符串比较：V3 中原 probe 表达式恰出现一次，只将它替换为当前代 V 的固定首行后，全文与 V4 完全相等。该比较没有导入 Python 或执行研究模块。

已全文读取 V3_TO_V4_NEXT_USE.diff（741 B，ba0c31dbf4736859474565c41e634a87648727e50dd1da8e7e91be121944c7c0）、SOURCE_COMPARISON_V4.json（6588 B，cc3d8800029df651f8eff2b858ecf431390ea9d828e29a38c34cfa0d9d884900）、NEXT_USE_DOMAIN_CONTRACT_V4_ZH.md（3291 B，e607a338ead620bd2210376fc6aa23b993f814401ef3227401f77f0411f05526）。清单报告另 87 成员原字节不变；本次没有重新读取那 87 个实体，不能把清单声明称作重新全量核验。

原 PROTOCOL 没有将接续使用限定为 T2；原 ledger 允许 V1 或 V2，精确 ID 门不变。第 1 代固定 V1[0]，第 2 代固定 V2[0]，选择不依赖输出、标签或已观察收益。它仍发生在原数值门之后，使用真实新 operation/receipt 与原 owner/CURRENT/读回。原调用去重、截止、固定预算、V/E 隔离和一代一次接续使用均未放宽。该接续输入确实改变，属于语义修复，不能称纯身份变化。

原 T2 接线错误及其实际失败/取消/费用必须保留；这次静态确认不把旧 NO_ADOPTION 解释为负学习效果，也不证明新正式链已成功。未读取当前或封存 E；0 新案例、0 Reader/native、0 Cargo、0 Git ref。

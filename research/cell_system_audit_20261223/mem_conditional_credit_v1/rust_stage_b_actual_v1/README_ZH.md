# Stage B：真实参数 owner 的五项功能测试与最终源码

原唯一目标 h1a2a74cfa5f-d253-1a336，Nextest UUID66ba98ea-8586-486d-bb53-7519a5d9941b，5/5通过、0skip/0retry；不与Stage A583相加，不称整个Agentd包回归。原JUnit1340B，SHA256 74ffb776283967f2671fcead0a17fb133b16a478c37610e31620f22cda164ace。

scoped fix实际0，但自动修复改动两个范围外旧文件；原观察器记录scope failure。只恢复这两个完整父文件的实际作业、随后fmt和最终观察均0。最终两测试文件已发布c96eb633e3617ac83d67c810899d8592cff073d9，tree678488c0cf690b9a2844c46c2ac1abf53eb5194d，parent39d15a87。最终改变仅格式化；仓库规定下未在fix/fmt后复测。

此处先发布完整关键原件：原收集结果、源码清单、JUnit、最终观察、最终源码清单/差分、精确恢复回执和原h终态。所有八作业、失败范围观察和完整日志/源码前沿的大归档随后单独发布；本条不能替代该完整归档。

原test主管实时时间跨度412022ms，Nextest3.040s已经包含在其中；缺失CPU/峰值/完整单调总时间保持null。最终fmt跨度355ms也不是CPU时间。此测试验证实际参数读取、来源与候选编码；持久信用owner、真实HIA组合、学习收益和RSI另验。

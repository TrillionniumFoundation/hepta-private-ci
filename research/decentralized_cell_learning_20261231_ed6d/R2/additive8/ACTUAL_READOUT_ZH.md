# 直接仿射八组：原CI实际读出

固定source 4e92960317ec8499e994da4d99f7ea12fc239522，run53053205769、job164280278094、attempt1，原一次科学正常exit0，8/8组、203断言。原zip45545B，SHA256 8f2ca68aa26364fced94a3b78b5eb236a02c24d9759676f0e25ab33eedd661b3，21成员/20payload逐字节核对。

RESULTS.json 73658B，SHA256 aea426f12af61e06b0a2983a29daefa060a558f02923d51fc5a94429f5d3c7a0。CPU12515887ns、wall13234729ns、RSS23380KiB；wrapper wall115896345ns。原源前后相同，自动重试0。每组断言数16、7、7、24、36、43、31、39，合计203。

原计数：557仿射评价、627矩阵向量乘、32线性系统（状态5、灵敏度列7、ridge正规13、伴随5、参考KKT2），14非线性评价、162界迭代。584个合成边标量贡献不是实际网络消息。模型、训练、原生编译、真实用户和网络调用均0。

source/内完整原源与冻结协议、science/内各组和完整RESULT、STARTED/WRAPPER_STATUS/输出清单/stdout/stderr均保留在original目录。恢复与整理不重跑科学。它与内部rank-one九组和Markov七组是不同对象，不合并通过数。

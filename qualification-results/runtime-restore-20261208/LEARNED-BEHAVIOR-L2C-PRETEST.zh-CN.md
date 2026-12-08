# L2c：实际 source-session + Decision ModelUse 到新行为提案，PRETEST

新 `score_research_decision` 把 L2b 独立真实 ModelUse 接到原完整 cold consumer与 opaque issued session；没有绕回 `Shadow` 或旧 ranking scope。真实 full Dataset/Memory/Artifact/两logit及全部 postcheck沿用原路径，最后 source protected time检查仍在实际 Registry consumer内。完整旧分数即使后续 proposal/current/archive失败也留在 attempt，create-only SCORING-INTENT 阻止第二次重算。

两实际未校准分数才能生成 L1 原 `.75/.25/0` 提案；其完整公开输入、feature与model/source-session绑定保留。新数值报告使用独立 decision-scores schema，旧 shadow schema与行为不变。这个phase没有抽随机、Generator签Decision、FinalUse或程序；返回原提案只代表历史计算，下一使用必须重新进原 source/ModelUse 当前门。

状态PRETEST，只做diff检查；没有新增数值调用或任务。源码 gate与真正普通入口仍由父线在新冻结 epoch 执行，旧测试／原失败成本不重算为新结果。

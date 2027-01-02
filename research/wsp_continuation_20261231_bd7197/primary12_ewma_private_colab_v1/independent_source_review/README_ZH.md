# EWMA 余项源码独立审查

结论：源码与元数据准备资格通过，尚不表示实际科学已获准或成功。绑定新 science freeze eaeba1eb47f2a22bacb6a31c7499d04a883a9e11dac57b752c5b88e29ea11f18；完整审查见 INDEPENDENT_SOURCE_REVIEW.json。

本次只读新入口、物化器、协议、模板与精确源差异。39 个清单成员逐字核回，38 控制绑定核定，九个数学/输入模块保持原字。原两个 HCSN 提案和20个固定病例不重跑；原 EWMA 域构造已发生而提案未进入，新任务会重新构造并单独计账。原失败不改写。

两次余项最多各64轮、原预算与4 MiB总产物门均不放宽。容量或期限失败仍须保留。QP 的 physical posterior weighted L2 squared 是2*objective_value，连续最优不等于F32或收益资格。

本审查没有导入或执行目标源码，没有新H/云进程、数组、Fraction、优化、评分或RNG调用。Root仍独占metadata与真实派发，并须绑定实际正常路由、输入、运行时及外层终态。源码属于既有Git研究项目；本独审将存为不可变Git对象，未移动任何ref。

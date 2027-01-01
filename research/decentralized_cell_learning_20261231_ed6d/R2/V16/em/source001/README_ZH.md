# HMM constrained EM candidate001

此目录只冻结推导、405行主原型和8组独立参考计划。0AST、0import、0样本、0fit、0actor；没有新实验结果或执行器。原source-score native门在独立P4树运行，与本科学源码没有互借资格。

## 文件

- THEORY_ZH.md：tied两态 observed-NLL 与原12假设actor的条件对应；scaled E步、box M步、精确EM证明、浮点/编码反例、成本和新比较建议。
- em_baseline.py：Python标准库主实现。expectation_stats / observed_nll / m_step / auxiliary / fit_em。完整fit需要调用方durable sink；没有文件或网络入口，不导入BP或参考。
- INDEPENDENT_REFERENCE_PLAN.json：13个E步案例、4个辅助函数边界、Q16门和严格似然退化反例。参考实现尚未编写/执行，路径预算624为静态计划。
- PROTOCOL.json：固定箱、初值、32轮、数值门、语义计数、失败规则、源上限以及另需冻结的新完整比较。
- SOURCE_MANIFEST.json：精确字节、SHA256和上游Git pins。

## 接口与独立性

主函数 fit_em(sequences, counts, sink) 只接 list[list[int]] 的64×64观测，counts由new_counts()提供。sink(event,envelope)必须durable或抛错。结果包含continuous和Q16参数、每round统计/有符号目标差/残差、成本和错误前缀。E步测试接口include_trace仅允许≤4条×≤6步。

独立参考不能导入主实现、BP或复用其scaled recurrence。它应逐隐藏路径求exact joint mass，并给posterior、F/C及new likelihood。新对照外层由root另冻，不在这里再造第二执行runner。

标准EM是无参数梯度的优化，不是无后向推断、无迭代或一般权重合并。32轮同迭代上限不能冒称同compute；最后Q16可能使NLL退化。归一化/微小容差不构成严格证书。

## 后续必须完成但当前未声称完成

1. root与peer完整源码审阅，独立参考源码冻结；之后仅按另立唯一执行协议验证。
2. 新完整比较若获准，需新的明确数据生成源/seed名册、全部家族训练候选在任何test前封存、真实12块actor和原F32序列化读回。
3. 原actor的总初态sign marginal与共同T/E/规范化必须从实际数组核对；当前纯推导不是checkpoint前置门实际通过。
4. 保存原矩法/BP已曝光panel、全部失败、不利成本及最终量化退化；不以此定义真实用户utility/PoUW采用。

原实验包ad22f117306c1a6ef66f491a84ff9f8c91850367保持不变。新的连续prior joint-count工程另有目标，不在本候选。

# 新根 NDU bias：固定 USPS 复验与全局根 CE

本目录完整保存 15 个科学核心原件和 5 个根聚合原件，分为五份归档；所有归档已逐成员完整回读。
CORE_COMMON 含 outer/science/driver RESULT、INPUT_ORDER 和两个完整库存清单。
三个 CORE_SEED 各含原 SUMMARY、完整 ROLE_OBSERVATIONS 与全部 2007 对 CE_INTERVALS。
ROOT_AGGREGATION 含三个完整 CONTEXT_CE、RESULT 和 MANIFEST，覆盖全部 6021 对上下文。
生产输出共 401 件、1420650314 B；大型原 NPZ 与 TRACE 保留在 SUMMARY 指定原目录，不冒称这五份归档包含全部生产字节。

| seed | 固定上下文 root CE 增益（近似展示） | 原三门 | 三门且 root 严增 |
|---|---:|---|---|
| 7103 | 2.4838574388575753e-14 | true | true |
| 8207 | 3.892174205790736e-14 | true | true |
| 9301 | 1.1239389438930397e-14 | false | false |

严格符号判断采用原 160-bit 包含区间，小数只用于展示。三个 root 增益都严格正，但幅度很小，不能据此声称实用收益。
mean conditional CE 与 root CE 分别保留；所有逐样本负例以及9301原约束失败不改。
本域已被此前评估观察，故角色为 fixed_external_distribution_retest，real_holdout_qualified=false；没有本域拟合或候选选择。

原科学：12042 次端点，4624128 Dense，7784334144 前向 MAC；0新 fit。
科学 RESULT 写入前 CPU 825.993527162 秒、墙钟830.768684115秒。
外层 closed-artifact 墙钟881.326702255秒、CPU47.543626476秒只属于collector父进程。
child driver 的 CPU828.665485583秒包含科学计算，不与其重复相加。
根聚合另为 CPU0.876381416秒、墙钟0.896963544秒；仅重组保存区间，0模型/新叶子分数/训练。

ACTUAL_EXECUTION 保存两次真实 H 终态及完整双流。PACKAGING 独立记录纯字节归档费用。
RAW_IDENTITIES、ARCHIVE_READBACK、MANIFEST 给原件与归档身份；package_saved_usps.py 是该归档操作的原始执行源码。

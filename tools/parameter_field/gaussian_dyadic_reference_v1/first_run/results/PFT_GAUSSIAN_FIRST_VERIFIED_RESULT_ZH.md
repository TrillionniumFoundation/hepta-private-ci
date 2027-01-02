# Gaussian 参数场严格区间参考：首次冻结运行结果

## 结论

固定 192-bit dyadic Gaussian reference 的首次执行通过原定 37/37 个用例，
实际 68 次目标 API 调用包括 46 次返回与 22 次预期拒绝。
输入、规范、runner 和 oracle 精度在运行前冻结，没有根据结果调参或重跑科学任务。
独立保留证据检查器已核对全部源身份、212 条调用记录、38 个预算对象和 1970 个已声明工作单位。

这些用例验证具体实现和预定拒绝行为；Decimal 120 位的比较是数值交叉检查，
不是所有输入的数学包含性证明。包含性依据另见参考模块配套推导。
本运行没有训练大模型、评价质量或产生 PoN 计分。

## 冻结与实际后端

目标源码来自 hepta-private-ci 提交 518e1e99783b8d4770d27a8b5b3647bbdd71316d。
gaussian_dyadic_reference.py 的 SHA256：
8d5ea677bb5702757ca280c67c0668d3a067557803f972ab89ff263f57c1433c。
包括文件末端字节，不能用去除末端空行后的另一个身份代替。

全部首跑规范/fixture/runner 冻结于 68eb2c52b6d7ae5d89f6ba07d8ac99d367696f06；
manifest SHA256 为 6523590d827479d611a7a88af7e289413ae06f3d25bc084e859eab9077696cb3。
实际 source ZIP 与外层 launcher 预先提交 bd788d43345595b67391c70c24a292e21667a2eb。

HeptaRuntime 的 ROG job 为 1a2d5d8596b-2493-1206，
幂等键为 pft-gaussian-dyadic-reference-first-20270102-05110-v1。
实际 Python 3.14.4，标准库执行；科学 worker 限制 120 秒墙钟、60/65 秒 CPU、
512 MiB address space，声明工作预算 2000000。
Colab 未确认分配、Kaggle 401 的状态继续保留，本结果归属于 ROG。

## 用例与结果

| 组别 | 用例数 | 内容 |
| --- | ---: | --- |
| 指数包含 | 9 | 0、1/2 两侧极近值、1/2、1/3、1、17/3、64、65536 |
| 指数拒绝 | 7 | 负数、域外、非 Fraction 类型、位数、部分预算耗尽 |
| probability row | 3 | 重复中心精确值、非单位行质量的实际归一化、混合 Decimal 比较 |
| raw counts | 3 | 精确重复场、两分片统计、W=0 |
| record | 1 | 递归结果表示 |
| 场/查询拒绝 | 11 | 非正或非 dyadic 质量、位数、零系数、形状、标签、嵌套预算 |
| count 拒绝 | 3 | 负权重、样本形状、空输入 |

重复中心用例的精确 gates 为 1/3、2/3，输出为 5/12、7/12，
标签 0 posterior 为 3/5、2/5。
非单位 coefficient 行用例实际重新归一化后输出为 3/8、5/8；
不能把未经归一化的 pB 当 categorical probability。
权重 2、1 的 raw counts 为 [[6/5,1/7],[4/5,6/7]]，全局 W=3；
分片合并后才除以同一 W。W=0 的 mean 明确为 null。

| API | 调用 | 返回 | 预期抛出 |
| --- | ---: | ---: | ---: |
| exp_negative_bounds | 41 | 33 | 8 |
| reference_row | 14 | 3 | 11 |
| reference_counts | 8 | 5 | 3 |
| to_record | 5 | 5 | 0 |
| 合计 | 68 | 46 | 22 |

全部计数闭合；blocked_before_original=0，evidence_failures=0。
失败前已完成的预算操作仍计入 1970 个工作单位。
这些单位由源码定义，不能解释为 CPU 指令、FLOP、有效训练收益或跨机器同价的 PoN 单位。

## 成本与证据

完整 controller 进程墙钟 0.865321046 秒，
OS 回收子进程 user+system CPU 为 0.095859 秒，RSS 为 23908 KiB；
outer 最终编码前墙钟 0.881790542 秒。
包含关系内的 worker、controller 和 OS 子进程时间不得再次相加。

原始 ZIP 为 51753 B、12 个唯一成员，SHA256：
049db8d675abe596a1f547630e3c443675d091720b5a4a6ca7fedfd167f8920b。
外层 JSON 为 89971 B，SHA256：
dc4a0d5930ae9710de39dce9233a050c156feda6601d001a30005fcf81ed40ed。

CALLS.jsonl 为 127519 B、212 条记录，SHA256：
a74dd31b470bb78d6c16f814ae7be133d14f097ce0880d7ff210d842c5743a73。
FINAL.json、STATE.json 以预留大小保存；科学源码前后 SHA256 一致。

独立检查器最终 SHA256：
4bca7729f35a038791638d3e7f18cdac1beed46970089ffc0231224fe1a1a904。
最终复核约 0.022465080 秒墙钟、0.022467325 秒 CPU；
科学函数执行数为零。第一次元数据检查将 runner 的 passed_fixed_suite
误写为 passed 而拒绝；按已经冻结的 runner 字面状态修正后通过，
原拒绝记录保留，没有重新执行科学任务。

## 能连接与尚不能连接的部分

现在可对合格、固定、已保存的 Gaussian 场，构造 gates、输出、标签 posterior 及 C 的可信包含区间。
真实 C 与保存的近似 C 之间的误差可以由端点推导，不必由生产者自行声称。

接下来的完整训练循环仍须同时实现：精确/受控 water-filling、
满足旧值下界的 dyadic simplex 保存、实际保存值的 inner gap、当前模型的停止 gap、
有限预算拒绝，以及严格条件似然接受。
固定 53-bit 保存网格或 192-bit reference 都不保证任意小 ε 可达。
移动中心还需要一、二阶矩或新的 affine-logit profile；
仅有 C 区间不能声称所有 joint/conditional 更新已被覆盖。

# 固定向量批量成本扩展：独立补充审查

本补充仅审读 benchmark_batches.py、冻结协议、新回执及原单次回执，不运行数据或测试，不修改原 peer、kernel 或历史回执。源码与所读回执一致，未发现阻断已声明局部成本结论的问题。

## 双方计时均包括返回结果检查

batch 的计时从循环前开始，到 64 次调用完成后结束。每次 probe 返回后在区间内检查 arithmetic_pass；direct 返回后在区间内检查重算 tuple 与原 upper 相等。这样闭合了原单次基准“direct 相等检查位于计时外”的范围差异。

两种方法仍有各自真实的算法工作：probe 内部比较 33 个坐标，direct 返回 561 项再作相等检查。这是同一正确声明、同一已准入整数、同一进程下的两种复核路径，不声称内部指令相同或计时纯粹不含 Python 计数开销。

每父三组样本，每组每方法 64 次；两父合计 probe 384 次、direct 384 次。回执 attempts 与 returns 均为 384，成功分支要求所有逐次返回检查通过。returns 在函数返回后增加，不是独立的 validated 计数；任何相等失败都会使本批失败。

## 无新随机准入

扩展读取原完成回执中保存的向量，验证原结果、payload、kernel 和 checker 身份，重新 prepare 后要求 claim hash 与原 fresh 记录一致。原向量长度为每列 16 字节，直接解码为 tuple。调用路径只使用 _probe_prepared 和 _recompute_prepared，没有调用 fresh_check 或 os.urandom。

因此 384 次 probe 是固定向量成本样本，不是 384 次新概率准入，不增加已证明独立挑战次数，也不能用于估计误接收概率。原 Typed/V3、模型、HIA 和物理 worker 均未进入本扩展。

## 实际回执及解释

| 父版本 | probe 每 64 次 CPU 中位数 | direct 每 64 次 CPU 中位数 | direct/probe |
|---|---:|---:|---:|
| configured_parent | 0.066088361 秒 | 0.631912715 秒 | 9.561633931 |
| latest_retained | 0.051913973 秒 | 0.213519988 秒 | 4.112957951 |

比率是两个“三样本 CPU 中位数”的比值，不是逐样本比率的中位数。三个样本有明显波动，两个父版本的比例也不同；该结果只支持本次同进程、固定数据、固定向量、重复热点调用下的窄范围观察，不支持稳定通用加速、网络收益或 native/HIA 速度。

本次记录 CPU 3.194138243 秒、wall 3.751421045 秒、RSS 15,466,496 字节；CPU 15/16 秒、AS 512 MiB、单 affinity CPU，源码设置内部 60 秒；外部 65 秒是协议声明，此结果文件不单独证明外部监督方式。报告的每调用时间由每批中位数除以 64 得到，不是另测的 64 个单次中位数。

原单次回执仍保持两父 probe CPU 中位数 0.0、CPU ratio 为 null；它的 wall 比例不能替代缺失的单次 CPU 分辨率。新结果是独立扩展，没有回写历史数值。

## 冻结身份

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| benchmark_batches.py | 6,437 | f2ee7e8e13bede323822ed321b73c7e326b782816d7845ecd20830937ef11dbf |
| batch_protocol.private.json | 1,596 | 6d7d706fe9957f90cfac856fd2936d3b7fd856c8c6b0ee2111caeb8bc9ff134a |
| 批量 RESULT.private.json | 5,860 | 25e43d00e3eb234d4896924275f87f2a4b83ecbb982b8c6105779b668684e711 |
| 原单次 RESULT.private.json | 29,688 | 1780506fcb23c96437c67fec1f930b31d5482c00b53bf363bc7664ed824e240e |

本 peer 新执行的矩阵、测试、随机抽样、模型与云请求均为零。

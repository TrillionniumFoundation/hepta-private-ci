# 一维联合概率收紧：实际结果与完整回收

## 固定目标与真实运行

源提交fc7c4e77e6c2658d3b664ecc6089ac7412a70dfa；
stage job1a286550ce8-774e-36fb，calculation job1a286558fde-774e-3701，
request digest603f50ef23bbed6c1a2588be03592a7930710661716e8bf1b665adf6dd4747f5。
两者均在普通Mac HeptaRuntime路径实际exit0。stage耗时0.051098333秒；计算whole0.713528166秒。
没有调用新的CDF、RNG、actor或训练，没有改变原lambda500候选、16个提示、粗网格、物理law、原0D或已收紧TTT结果。

真实工作量：16个提示，1024个一维atom/512terminal pairs，64个共享正算子，608个LP。
每提示4组共享算子、38 LP。上一轮464个TTT LP直接复用原结果，没有重跑。

| 同一固定目标 | 严格下界 | 严格上界 |
| --- | ---: | ---: |
| 原粗分区 finite lambda500 | .8515552139486043 | 1.148536366167588 |
| TTT共同count质量收紧 | .8762187484059124 | 1.1101054735013063 |
| 本次一维联合质量收紧 | .9630522141612397 | 1.0232720077403801 |
| 本次CE增益 | -.0328647769225049 | .0537823547729511 |

表中为便于阅读的近似数；result.json保存80位有向边界，判定使用原精确字符串。
相对TTT结果宽度约再减74%，相对原coarse约减80%。区间仍跨判定阈值1，CE仍跨0：
verdict=inconclusive，accepted=false，statistical_acceptance=false。
F64_sampler_error_verified=false。不能把区间中点或变窄当作正收益。

一次全局尾项118747308534183/10995116277760000000000和一次finite-lambda log-ratio界9/2^55保持；
不重复加尾项，不重归一化不完整条件质量，不把加权子系数误夹到概率1内。

## 资源与原始证据

真实child CPU为0.564779秒，峰值RSS37502976字节；
parent CPU截至receipt为0.129466秒，观察parent+child RSS峰值和72646656字节。
parent whole60秒，child CPU30/31、CORE0、nice15、清理2秒；实际清理约6.041微秒、child已回收且进程组不存在。
Mac没有硬AS/cgroup或affinity约束，原回执明确false，未借用Linux限制名称。

全部新文件含staging/source/log/JSON/manifest/receipt共1372539字节，低于原2MiB上限。
原17个coarse文件加上一轮TTT结果共5218212字节另计，实际保留input_snapshot并由父子before/after核验。
root本次没有重复下载这18个已经归档的旧输入。

本目录33件原文件共1067213字节均直接完整取回并独立核bytes/SHA256/Git：
16 prompt、result、parent/child回执、manifest、started、stage receipt、2空日志、9份实际source_snapshot。
31件由原运行inventory绑定；最终parent receipt与inventory本身由完整读取身份单独绑定。
余14件305326字节是已推送的输入bundle/manifest、stage源码及staged源副本；
只按原inventory与既有Git源对账，不声称本次又下载它们。
六份原H launch/status/read响应按原文本保留，避免改变uint64 fingerprint。
root_recovery.json列出每件实际取回路径、大小和哈希。

本结果关闭固定一维收紧程序的实际执行与证据取回；受限候选正收益、F64程序与理想law的统一误差、自然媒体和一般全局最优仍开放。

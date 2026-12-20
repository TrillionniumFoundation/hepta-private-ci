# B49 固定候选：SAME50 真实 Colab 头验证

## 实际结论

固定候选 b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb 在冻结的原50个状态上完成一次真实 Colab 头计算：50/50 合法 argmax 等于原目标，190 项目标比较全部通过。保存基线记录为46/50，本次没有重算基线。候选 Q0 至 Q3 的200个实际输出字与保存基线全部相同。

这仅关闭 SAME50 的真实头验证缺口。完整2288、NDU、未见世界、生产部署仍未合格。当前数值平台与旧基线不同，因此不把两个匹配数升级为同平台因果对照。

## 执行与资源

科学 key 为 wsp601614-belief49-head50-colab-20261220-v1；准备为v2，科学身份不变。普通 Colab/qiqian/CPU，唯一 adapter ab80efec-96c6-4b2a-9c42-36138ec86ce6，submit_attempts=1。未重投旧 single-unit 或 joint-Q+B 未知任务。

worker CPU 0.667644304秒，wall 2.587531490999936秒，maxrss 60528KiB；封套 wall 2.840322671000081秒。实际回执保留 CPU45/46秒、wall60秒、AS1GiB、FSIZE4MiB、NOFILE64、affinity[0]、nice15。普通runner90秒与controller600秒覆盖封套和云I/O，不是追加科学CPU预算。

| 操作 | 完成数 |
| --- | ---: |
| row head / clip / exp / sigmoid | 各50 |
| terminal表达式 | 100 |
| argmax | 50 |
| argmax内部比较 / 独立目标比较 | 各190 |
| 实际F32→F64参数存储字检查 | 196 |
| 完整196维R4精确范数门 | 1 |
| 基线重算、新LP、候选、梯度、训练、H、tanh、完整Actor、DP、标签、世界 | 各0 |

## 参数与数值证据

全checkpoint非B字节及Q147保持原字。实际W2/b2全部196个F64字与原F32位字的纯整数exact-lift一致，覆盖转换路径的±0与次正规；这不证明全计算图的FTZ/DAZ或全域误差界。

完整196维（包括四个偏置）到原R的平方距离为
653841012268334516341 / 295147905179352825856 < 16，
原R4通过。原理想后验在此没有重算。

前后observed profile逐字相同：CPython3.13.18、NumPy2.4.6、OpenBLAS0.3.31.188.0/Haswell、真实线程数1、FE_TONEAREST。原profile完整记录实际Python、NumPy core、BLAS、libc/libm映像SHA。旧基线与当前的c_runtime_images、numpy、numpy_core、python、python_executable、threadpool_images不同；未宣称历史平台等价。ROW_READBACKS和原始OUT4/p/Q6保留全部50项、mask、target、实际选择与比较。

## 运行前修订与调度历史

未执行的v1 worker的ROWS字面tuple误写49项，遗漏2131；协议和原HEAD_ROWS始终为原50项。root静态AST审查发现后，v2恢复正确原顺序并加入196字exact-lift门。v1缺陷和原Library保留，不能记为已执行的科学失败。跨v1/v2科学执行总数1。

首次h controller返回launch_unknown，随后只追原durable job，确认running和exit0/output_complete。normal execute回执run=confirmed/succeeded/cloud_execution_stopped，但一次观察为RECONCILIATION_REQUIRED/DISPATCH_LEDGER_INVALID。随后同身份normal inspect为REMOTE_TERMINAL，normal collect校验所有产物并释放拥有的runtime/kernel，最终COLLECTED，release_submit_attempts=1。没有改账本、换key、重投或直接unassign。错误名不足以断言数据库损坏。

## 关键原件

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| worker | 23329 | c3866a7194f7a7bbf80eca936cd4e0243980aceed088eda76c0cd1d061fd4ae3 |
| protocol | 6576 | e77d762e06f7def538d7551855b328c0756dad110f229e6a8a7395ff54408f93 |
| inline | 248409 | 7922038bedba2337527c83bdae665bd76a3301ed39f6c9f70024065527fad459 |
| 原16件输入/源码ZIP | 176129 | b3109ec76583fd33c4fa1bc7ae8275ddd9ce79606adfeb1878ce1270910c476f |
| 科学RESULT | 4200 | 311ef89549f231ba1978e8076b7eaff260338cd45d55c8f3f9b14ecc29d60669 |
| SUPERVISOR_RESULT | 5520 | a148ad21ad147eed19055e23a8ea802ee4e271917147201de0b3f6e0dbcedd21 |
| OUTPUTS.zip | 38987 | 042cea04f3e75e7b35724a2cc92f2c509d4e405d5960fe0c0c995bce353114d8 |
| OUT4 | 1600 | 8dffefd8e6da3c55bf0ef84c2779678c22a4281bd5f11467bf3c72363e5946f6 |
| p | 400 | dfd9b85bc8bc493095ec16f255f12ee297308c9d0c8997458a029fd33a8350f8 |
| Q6 | 2400 | 370fd2036b94fffb4680ea6eae7cb42e5f2ffc2b3ba73bd22da55c467d22eed8 |
| ROW_READBACKS | 76973 | 3631358cb269541bd680ef4e1d0e1d342b0620275a0a4c62584fa2508e3c5c10 |
| 调用journal | 314355 | d4f7f86d6dab60612e89b1370aa4395fb7e3021dcb6797de9fa2c2cbf65487bd |
| 前/后profile | 各1910 | 8ec5ff87e9e506154805dc288ade03e462eeaa1cf10572f9a053ab7e2468c4e3 |

20个输出成员完整回收且逐字核SHA。私有完整归档含16件原输入/源码、inline、准备修订与全部正常controller回执；source_only_public仅含源码、数值环境和准确结果摘要。

## 下一门

原X85输入1555840字节，SHA68a8ce70ef1aaf8937c26ba4182b24fb57bb50563756d7a3b381458867539abe。旧运输测量已记录gzip579603/base64772804，完整inline812668超过262144；无需重复压缩计算。下一方案先核当前普通private-input通道，冻结同平台BP4与同候选的全2288验证、原law/价值合同及准确调用预算，尚未执行。传统训练对照须独立冻结同一可行域、原50目标、loss与计算预算，不复用不同合同的历史训练结果冒充新对照。

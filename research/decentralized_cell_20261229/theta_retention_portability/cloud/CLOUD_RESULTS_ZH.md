# 冻结 Theta 控制修复：真实双环境结果

## 结果

冻结提交58e545e0aa52c799369487b066f6c796d5164d30的45项资格，
在同一新建Colab运行时的两套依赖环境中均通过；每套环境的六项
独立单测也通过。两个环境都实际复现旧源码39/42、退出码1。
三个旧负例均产生实际浮点读出漂移0，完整失败没有被删除或改写。

| 环境 | Python | NumPy | SciPy | 旧基线 | 冻结修复 | 单测 |
|---|---|---|---|---|---|---|
| Colab既有依赖 | 3.13.18 | 2.4.6 | 1.16.3 | 39/42，exit1 | 45/45，exit0 | 6通过 |
| 私有CI版本依赖 | 3.13.18 | 2.2.6 | 1.15.3 | 39/42，exit1 | 45/45，exit0 | 6通过 |

第二套依赖只装入本任务私有目录，使用全新子进程和PYTHONPATH。
这匹配失败CI的NumPy/SciPy版本；Python和机器环境并非原GitHub
runner。本报告不把它们称为两台独立机器，也不增加任何训练样本。

## 实际数值见证

新负例在m=40、48、50的精确materialized漂移分别为
-1/4096、-1/16、-1/4。云端实际NumPy读出漂移绝对值分别为
1/2048、1/8、1/2，属于已证明的两种RNE运算顺序结果。
三个正例的实际漂移均为0，并由默认严格API接受。

旧十进制控制的三项结果在两套环境里都继续记为false的legacy
observations；它们不是新资格的有效负例。原39/42 CI完整artifact
和未改的基线源码仍被保留。memory.py、生产默认允差和原workflow
在此次冻结修复中未改变。

这组结果支持具体数值控制的可移植性。后续与main新增三项负例
合并的revision6/48checks属于不同源码，需要独立资格；
本报告的45项回执不能证明新版48项已经通过。

## 冻结身份与完整产物

- stable request：ce99-theta-retention-portability-20261229-v1
- 冻结Git提交：58e545e0aa52c799369487b066f6c796d5164d30
- qualifier SHA256：
  33598723c60a1cdd8c25d87c483d137b76510a41dad1c40e7e14eea2b179b0d3
- memory SHA256：
  e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b
- 执行包装器SHA256：
  2386d31992306594e36b0d3c0ceb295b5da4fcbd40f08387038f3ba0039c17d2
- 完整原ZIP：theta-portability-evidence.zip，67602bytes，32成员
- ZIP SHA256：
  7a419cd19b6f09c4ecd9bc9986eee18c81d0d7668daae3b9d49505bdee366235

计划中的source hash、路由保留的冻结源、实际executed_wrapper和
Git取回的对应源对象均匹配。完整ZIP已从ROG按固定文件版本取回；
本地校验全ZIP摘要、CRC、32个成员摘要和内嵌冻结源码清单。
ARTIFACT_MANIFEST.json逐项记录所有成员；collected/保留完整内容。

## 执行与回收

计划、执行和收集始终使用同一请求身份。实际控制器阶段分别为
PLANNED、REMOTE_TERMINAL、COLLECTED。计算回执compute_succeeded=true。

源程序记录总耗时17.693195秒，包含私有依赖安装13.197580秒。
外层execute控制器用时83.469552秒，包含运行时准备和通信；
两者不能互换，也不构成速度优势的对照实验。

本次原始collect record明确包含：

- receipts.release.phase = released；
- effects.release.status = confirmed；
- 回收key与原始provision key相同；
- release_submit_attempts = 1。

完整计划/执行/收集原回执以0600保留在ROG任务目录；
公开报告只保留去标识状态、摘要和文件身份。保留回执未提供
货币账单金额，因此费用记为未知，不记为零。

## 控制器的一次结构修正

第一次只读evaluate调用成功返回六个候选项，但本地协调器把
result.candidates误当成旧缓存的readiness.candidates，解析断言失败。
原始evaluate回执未修改，随后只把原result包在readiness字段下；
候选与ready标志均未变化。科学包装器和冻结源码未改变，
当时尚未plan或execute。

当前有多个合格候选时，协调器把首次选中的候选私密固定，
计划重试不轮换账号。本文不公开账号、runtime handle或凭据。

## 范围

此次执行是标量记忆与合成冻结特征读出控制的CPU资格；
没有新theta选择、holdout、模型训练、生产采用、HIA证明或PoUW
结算。源码版本、环境和实际失败被分别记录。

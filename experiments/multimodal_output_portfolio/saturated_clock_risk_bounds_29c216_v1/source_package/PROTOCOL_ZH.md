# 单次严格风险与全局界资格协议（待实际）

## 固定入口

在完整原字包根下，未来由根唯一执行：

```text
python3 source/run_once.py --output /actual/parent/first_qualification_v1 --expected-manifest-sha <actual SOURCE_MANIFEST SHA256>
```

没有默认实际host或cloudjob；此次作者没有远端、Git、候选import或数学执行。输出父目录必须存在，输出目录、同级ZIP和receipt必须均不存在。不能覆盖或恢复到旧失败目录。

## 固定科学矩阵

| 组 | 固定问题/关系 | 实际新增原QP调用计划 |
|---|---|---:|
| R01 | A=0；a=(1/2,1/3)，d=k=u=v=(1,1)，B=1，K=0；解析退化，跳过冗余网格 | 1 |
| R02 | 同a/d/k/u/B；v=(0,0)，A=1/8，K=0；零能量解析退化 | 1 |
| R03 | a=(1/2,1/3)，d=k=u=(1,1)，v=(1/4,1/2)，B=1，A=1/8，K=0；固定33节点，chi=91/96 | 33 |
| R04 | a=1023/4096，d=A=1/4，v=k=u=B=1，K=1/65536；固定65节点，chi=-1/3；另固定可行r=1/16风险见证 | 65 |
| R05 | R03结构，a=(-1/4,-1/8)，K=1/100；固定33节点 | 33 |
| R06 | 已证粗界[3/65536,1/8]的三K分支；s=2^-386,A=1/4的固定sqrt下界0拒绝 | 0 |

总计133原QP。零A/零能量各一次risk；三完整网格共有131节点，各节点一次grid-risk和一次candidate-risk；R04额外见证一次risk：合计265个成功路径risk返回，另R06一个预期拒绝，共266请求。最多260个正能量正A风险成功返回，各恰两个exp端点调用；故exp<=520。sqrt成功返回最多261，包括随后被risk拒绝的一个完整sqrt返回。startup8次（前5case各一次，R06三次），matrix1次，case6次，named总请求<=1195。

这些是固定完整矩阵的预期/上限，不是实际成功预报。任何首错停止，不改节点/参数/位数，不补第二次数学运行。普通Fraction组合、序列化、typed读回和原函数内部递推不另伪装为独立实验。

## 一次进程资源合同

- 单一Python进程，无child、无worker、无模型；固定一颗已允许CPU。
- RLIMIT_CPU soft100/hard120秒；包含该进程的资格、I/O和归档，不能另加第二个子进程预算。
- RLIMIT_AS=512MiB；仅标准库，Python>=3.10、Linux resource/affinity接口。
- 数学和同步保全wall110秒；封口最多另30秒，绝对总wall140秒。CPU hard120仍不变。
- 原件总量<=24MiB；journal<=20MiB，单条完整record<=2MiB，record<=5000，named<=1300。
- ZIP_STORED单件上限25MiB；final receipt单件<=1MiB；二者合计artifact仍必须<=25MiB。原件+ZIP+receipt+预留2MiB正常两流+1MiB源码/entry<=64MiB。
- 启动前要求输出文件系统至少128MiB可用。只是准入下限与硬门，不承诺真实host耗时已验证。

无缩小记录、静默截断或溢出后重跑。单条超限、资源不兼容、源身份变化、区间矛盾均失败；之前已经ACK的原返回仍留在原目录。极端硬kill或存储失败无法保证完成最终ZIP，只有存在完整最终receipt和真实normal exit0才能称成功。

为根后续选择的正式资源提供单文件entry：它只把固定压缩源包解码到create-only目录，逐成员SHA/长度及manifest核同后，在同一个进程用runpy调用上述原字runner。没有子进程或第二数学预算。准备阶段上限10秒，实际起点传入runner并计入110/140秒wall；CPU100/120与AS512MiB在准备时已生效。单文件entry和解包源码合计保守预留1MiB。此处只是可迁移准备，actual cloud/normal仍为空，不把ready状态写成科学成功。

正式host的artifact收集清单应只选完整 `<output>.original.zip` 与同级 `<output>.RECEIPT.json`；原raw目录已经全量进入ZIP，不能再把raw目录第二次打进25MiB artifact而声称满足本合同。单文件准备回执按同source/manifest/output准入后原字复制进raw与ZIP；根另保留真实normal两流。启动入口是 `python3 single_file_entry.py --work-root <existing-private-work-directory>`；也可在该工作目录下无参数调用。实际provider参数和owned binding由根另审填写，本源没有访问云API。

## 保全和失败顺序

每个数学边界写原请求，flush/fsync并完整回读后才调用函数。实际完整返回按原Fraction/tuple/list/Interval投影写入journal，flush/fsync和全字回读之后才做资格assertion；所有case也遵守这个顺序。sqrt/两个exp端点的返回分别保留，risk还保存完整中间表达和对应receipt。原QP保存完整返回，不只保留最优rate。

原Fraction保留规范分子/分母字符串；tuple/list分别打tag；没有decimal摘要替代值。意外float包括NaN/Inf先按原hex语义保全，然后作为精确数学域错误拒绝。预期ValueError必须发生在函数返回前、错误前缀已保存；一个函数正常返回但未如期拒绝，仍先保存返回，再判失败。

数学结束后，逐条全量SHA+typed投影往返和EOF读回，不重新调用exp/风险/QP。保存CALLS、RECORD_INDEX、READBACK、FULL_RETURN、SOURCE_BEFORE/AFTER和RESULT；源码原字复制也进入输出。完整ZIP逐成员核SHA/CRC/EOF，结果只能由同级最终receipt与实际normal终态共同准入。

`RESULT.json.passed_before_archive`只表示归档之前的状态。最终成功字段是同级 `<output>.RECEIPT.json.passed`，且必须同时有实际normal exit0。最终receipt不放进自身哈希的ZIP，避免自引用；正常stdout给其完整文件身份。失败原件和部分ZIP不改标成功。

## 仍不涵盖的内容

这不是旧36例QP资格的重跑：只调用新饱和网格需要的原内层问题。没有固定点迭代、稳定面VJP或NN训练，也没有七视频/任何目标、codec、原C0/native。R06中间K的unresolved只属于事前粗界，不能用作部署/实际全局最优的结论。所有实际host、normal、时长、原件大小与结果待根执行后填真实值。

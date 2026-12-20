# Colab 私有输入、同kernel进程与结果回收：实际通路已完成

本次原请求ndu-colab-private-roundtrip-v1经HeptaRuntime正常接口完成：账号sunfo就绪，独占分配并绑定一个CPU runtime/kernel，私有4096B输入上传，子进程成功运行，全部结果收取，所属runtime释放。最终状态COLLECTED，compute_succeeded=true，release.phase=released。没有转公开数据或复用其它任务的运行环境。

## 真实步骤与版本

原completion任务b56d补齐46个release文件，最终namespace通过。随后用原completion renderer ee24039acbe5d55f35e18156d3d4d76635ab7cd5及binding83f5331236f0859ba4849fa6ba014175aa5b9ac2，对三项正常file_info的原版本生成expected_version写请求。三个入口均正常写成功，并全文读回精确新字节：

| 入口 | 字节 | 新SHA256 |
|---|---:|---|
| hepta-colab-account | 1025 | 783869c4188386b38a798d1eadf37dfb55fd56a921cb154934ae91592849d95a |
| release-map.json | 14565 | 65f82444a9db032f46ed329b7c1c2bfe61afe5992bff5b2151bbb2aba0174491 |
| hepta-compute | 468 | 0bef35e8979494b225d2524eb262d3768e8377b33eea10d20bce80c996eedefe |

这些是三个独立正常版本写入，不声称多文件原子事务。原af35 failed124、SDK只读观察器源码写入的SSH失败各自保留。SDK观察器进程从未启动；ROOT通过正常read_multiple_files取得真实contents.py3026B及pyvenv.cfg222B，读审原接口，继而由本次实际往返检验互操作。

正常H过程分别是plan 1a2921143df-774e-b765、execute 1a29212223a-774e-b773、collect 1a292196cb9-774e-b7d9，均正常succeeded/exit0、日志完整持久，无自动重试。实际source为5312B、SHA bd94e335dafd132edfa9413d74714473b4ca43b602dbd5479cfa2a304acd94fb。整个云任务只有一次runtime提交、一次kernel提交和一次run提交；release也只有一次提交。

## 实际输出和交叉核对

| 原件 | 字节 | 作用 |
|---|---:|---|
| PROBE.json | 1562 | 子进程内的输入、输出与资源身份 |
| hepta-input-attestation.json | 957 | 正常carrier确认运行前核全字、运行后未改变 |
| hepta-process-resources.json | 1060 | 真实子进程PID及限制 |
| roundtrip.bin | 4096 | 与上传文件逐字相同 |
| stdout.log | 112 | 正常短成功输出 |
| stderr.log | 0 | 空 |

六原件共7787B，全部通过正常H接口完整取得。roundtrip与已读上传原件的base64完整相同，SHA均319f1409f4c7645a2f72cde2b6c0945ef42f8fa65f201d853ef95404338d8733。三个JSON的job/kernel/session/payload/endpoint身份一致；实际PID31506在probe和resource receipt中一致。before记录的hash还与将after文档中唯一运行后字段还原为null后的规范字节吻合；这是保存字节重建核对，不冒称另外下载了before原文件。

当前真实子进程为Python3.13.18，单CPU affinity[0]、nice15；实际RLIMIT CPU45/46秒、AS1GiB、FSIZE4MiB、NOFILE64、CORE0。carrier报告来源代码在限额前未导入。所有资源声明限于该子进程，cgroup_enforced=false；上传、kernel和parent不在该子进程的AS/CPU限额内。

## 闭合与保留的范围

本次闭合了私有文件传输、绑定kernel执行、运行前后输入校验、资源身份关联、完整结果收取和所属资源释放。四个声明输出无缺失，子进程已停止，状态不是release-pending。

本次probe不调用Torch或模型，accelerator为CPU/NONE。因此GPU训练、Torch实际导入/运行、较大数据包和较长科学任务仍需按相应任务验证。新的计算任务优先使用此已实际验证的正常通路，不能把4KiB往返扩大成所有资源配置都已可用。

正常请求、完整collect结果、三个H终态及接收关系见ROOT_RECEPTION.json；三入口切换前像/后像及逐次回执见相邻ACTIVATION_NORMAL.json。原失败不被后来的成功重分类。

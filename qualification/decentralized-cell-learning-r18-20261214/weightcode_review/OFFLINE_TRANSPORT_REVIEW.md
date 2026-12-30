# WeightCode V4 离线运输与科学协议独立静态审阅

本附页不修改原七文件数学评审包，也不把旧预测重新命名为新样本。
审阅依据是固定源码、公开输入缓存的逐字节验证，以及另外冻结的
Supervisor V3 四项非模型控制。这里没有导入模型、没有运行 NumPy 推理、
没有调用语言模型，也没有提交云端请求。

## 1. 结论与版本身份

缓存复制修订保持原 replay 的科学判据。删去唯一的缓存复制代码块和
`--prepared-downloads` 参数后，恢复原 `replay.py` 的全部字节，而非仅
函数名称或部分逻辑相同：

| 对象 | SHA256 |
| --- | --- |
| 原 replay.py | 7d60067acfb257ae8ec6308cd7cda5a44ac109c75d1e8ffc2c44fe34f1191939 |
| replay_cached.py | bfc77d4d42ed70c7b360c1dd3aaf4542cd0db8e26f7489d1e06e07f6d8ae5573 |
| 原科学 PROTOCOL.md | 137da8a20dba63e499d954925a366b6cc543a776a84cab2483c9671f04fc75b1 |
| 初始 V4 TRANSPORT_PROTOCOL.md | 0d30a3d12c9e0f2a4fb67ee0ab8081a2b664f30dac74ff9513d32b6ef196a018 |
| 初始 V4 cloud_task.py | 2eec25c1c6cb6a851fdd218c771a7af1e43021ec0828a5ebc4bb7537e3aabe4d |
| 初始 V4 cloud_template.py.txt | 21f0ef5050165275ad6ee1c0ccaa3c43471b544766fbca8ad97ec2486368cfd3 |

初始 V4 入口的 DRIVER、MANIFEST、PROTOCOL、OFFLINE_PROTOCOL 四个嵌入值
均与各自固定文件的全部字节一致；把它们还原成占位符后，入口与模板的 AST
相同。直接用 Python repr 重建文本会因引号转义方式产生不同源码字节，故
不能把 repr 文本不等误报为科学程序不同。原检查保存在
`OFFLINE_TRANSPORT_INPUTS.json`，四个上游源码的压缩原件在
`OFFLINE_SOURCE_READ.json`。

初始 V4 的进程清理和失败产物收集确有两个缺口，本次静态评审发现后已阻止
当时的 dispatch。父代理正在用独立 V3 supervisor 和新的归档规则修订外层。
本附页对初始版本、已完成控制、尚待最终封装的身份作分别记录；不把初始
入口的哈希冒充为修订后入口。

## 2. 缓存布局与真实输入覆盖

固定输入 ZIP 为 21,662,163 B，SHA256
`0f431599fdcdac95d58e2230892694c7cc5368c6d46a4f4f3c77dd1fb5871bad`；
内部 INPUTS.json 为
`0500241a9debc61bbda5ce576e1fb8b553c71bd0784cc9a6bf18ce7e96f3b78f`。
264 个声明文件加 INPUTS.json 共 265 个 ZIP 成员，声明文件展开总计
37,439,018 B。原固定 242 个 Git blob、模型输入、SCAN 输入、wheel 与
许可证均属输入，不可为压小体积删除未使用的声明项而保持旧身份。

对 ROG 已存在的缓存进行只读核对，未重新下载。上游
`weightcode/examples/scan.py` 的固定实例和 session 前缀经固定
SHA256SUMS 选择得到 12 个 Hugging Face 文件；加 SUMS 本身及 7 个 SCAN
原文件，共 20 个缓存文件，全部逐一匹配大小与 SHA。只读检查 job
`1a273f10867-10ced-17d57` exit 0，输出 complete/durable；
结果保存在 `OFFLINE_CACHE_READ.json`。

`replay_cached.py` 将已验证下载目录复制至
`result/upstream/downloads`。上游 `scan.run` 恰好从其下的
`hf` 与 `scan` 目录读取；它没有与这次预创建目录相冲突的
`out.mkdir(exist_ok=False)`。上游 `fetch.download` 在文件存在且 SHA
正确时直接返回，因此对该完整固定缓存不需要网络补充。

这是基于完整、未改变缓存的条件性结论。原上游下载函数仍保留缓存缺失或
错误时的网络分支；本审阅没有声称所有异常路径都被改造成绝不发出网络请求。
云包装器在解压前核对整个 ZIP、成员集合、大小和 SHA；正常路径不靠下载
来弥补未知输入。缓存复制记录中的 `verified_by_upstream_on_use=true`
表达随后读取时的验证约定，本身不是“上游验证已经完成”的事件证据。
最终成功记录仍须来自实际上游读取及其哈希检查。

固定 wheel 是
`numpy-2.3.5-cp313-cp313-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl`，
16,597,430 B，SHA256
`11e06aa0af8c0f05104d56450d6093ee639e15f24ecf62d417329d06e522e017`。
初始包装器用 Python 3.13 前置检查、私有 venv 和
`pip --no-index --no-deps`。venv 继承系统 site-packages，因此单凭 wheel
文件哈希不能证明最后 import 的二进制一定由该文件安装；仍须保留实际 pip
日志、解释器和 NumPy 版本。原 driver 只要求 NumPy >= 2.3，环境记录会
给出实际版本。此处没有静态捏造环境已满足。

## 3. 上游科学程序与独立判据

审阅的上游 `scan.py` 为 8,286 B，SHA256
`a6590ddb909dbe26b414a3321651dfdf247730bf39d5ab48aa39feadeaff11bd`；
`fetch.py` 为 5,106 B，SHA256
`097c377599673444c545428a62f4c807888af2f2e11f4f8f6ecc0995fcc03694`。
这两份是原 Git blob 的原始字节，未改模型或评价函数。

上游顺序是：固定输入读取，重建拆分并核选择集与测试集哈希，核对原 session
experience，执行唯一固定程序，核实际 child 参数身份，再读取新旧任务。
原程序 SHA、实例、session、300 秒程序上限及 child/test SHA 均保留。
2,568 条 new 和 1,000 条 old 的拆分大小、顺序与内容身份未因运输而改变。

缓存 driver 额外独立检查：

1. 从实际保存的 delta 重建 child，核对完整参数哈希与上游实际结果。
2. 变化 tensor 集必须恰为输入 embedding、最后输出权重和 bias；变化行必须
   恰为 jump 输入行和 jump 输出行。逐元素计数、形状、dtype 和行号均保存。
3. 五臂固定为 base、full、embedding-only、head-only，以及
   embedding+weight+原 bias。没有根据本次测试结果选择参数或新增第六臂。
4. 每臂保存完整 new/old 预测数组，忽略位一致处理，逐命令 exact match。
   base/full 独立预测比例必须与上游 summary 相符，容差仍为原 1e-12。
5. 对固定 old 行，显式检查输入没有 jump token；计算完整原/新 logits，
   核对所有非 jump logits 在标注位置逐值相等，再用原 tie 规则重建赢家。
   公式先取非 jump 类最大值，若新 jump logit 更大，或相等且 jump 类索引
   更小，则 jump 获胜。它也覆盖旧赢家本来是 jump 的情况。
6. old 保留条件保存每个位置的旧赢家、新 jump logit、最大其他 logit、
   其首索引、实际新赢家和标注 mask，非 jump logit 差异或赢家重建差异都会拒绝。

这些检查针对实际有限行，不是所有可达命令上的机器证明。浮点比较使用实际
环境中的值；本附页没有把实数层面的函数共轭自动变为浮点保证。源码装饰器
只给原 hf_files、checked_files、test_rows、replay_session 和 readout
增加计时及异常记录，不改变其返回值或判据。

上游 `matches_paper` 同时要求 child exact 和原 gain/clean 数值判据。
driver 的 `complete.json` 在最后 paper mismatch 检查之前写入，所以该文件
中的 `complete=true` 不能单独作通过条件；还必须读 `paper_match`、原 child
身份、driver 退出码、监督记录和外层完整状态。包装器也可能在记录失败后以
正常 Python 退出，故 provider COMPLETE 同样不能代替这些数值判据。

本次在静态层面没有发现缓存修订改变上述科学协议的具体差异。V4 数值结果
在这份评审时尚未读取；没有预先认定原论文复现成功。

## 4. 已发现的运行缺口与独立修订

初始包装器只终止 replay 的 process group。原
`weightcode/sandbox/program.py` 启动 program driver 时使用
`start_new_session=True`，因此该 group kill 不足以证明原程序终止。
此外，初始归档只收 wrapper 和 result/artifacts；driver 仅在上游
`example.run` 完成后才复制部分原 run 记录，提前失败时原 stdout/stderr、
result 或部分 delta 可能留在 `result/upstream/runs` 而未被收集。

V1/V2 的 proc children 接口尝试与失败原件保留。实际 CaaS 自观测为
getpid=Pid=Tgid=5、NSpid=[5]；已知事实是两个 children 接口缺失，而不是
已证实 PID namespace 不一致。

Supervisor V3 已在独立目录冻结并完成四项控制，各一次：
正常 exit 0、原 exit 7、跨 session 超时、正常退出遗留跨 session 子进程。
后两项均验证了收养、真实信号、waitpid 回收、原身份消失与最终 ECHILD。
timeout 和 leak 仍是任务失败，未因为成功清理而转为任务成功。
完整 V3 manifest：
`4f11550689c8da410496022cbf57ab8aba77f5b7a0059c7af348fafd5fe7c6a3`。
这是有限 Linux 控制，不是针对任意恶意代码或 provider SIGKILL 的隔离证明。

已读 pending 包装模板
`399ceb88121f65eb662523809ac75d7e926416ddb027fc45275375452faf8b56`
增加 result/upstream/runs 原件归档，127 MiB payload 加 1 MiB metadata，
明确遗漏清单；出现遗漏必须 complete=false。正常子命令预算先扣六秒，
为五秒清理留出空间；最终无子进程收据缺失则拒绝成功。

该 pending 模板另有一处记录问题已经报告父代理：outer timeout 应在 kill/wait
之前立即标记 descendant_cleanup_unconfirmed，否则后续的一秒 wait 再次
超时会跳过稍后的标记。此路径仍 complete=false，没有数值误通过。
最终修订及嵌入入口的准确身份由父代理另行冻结，本附页不覆盖未读新字节。

## 5. 成本与结论范围

输入准备的首次 MappingProxyType 读取失败、后续恢复、下载、上传、挂载、
解压、文件验证、venv/pip、缓存复制、固定程序、重复诊断、归档与收集均是
完整任务的一部分。内部 phase、父进程 CPU 和 RUSAGE_CHILDREN 是嵌套计数，
不能逐栏相加重复收费；先前 BP 预训练与发现编辑程序的成本也不因此为零。

固定公开测试重读、五个臂共享的测试行、额外 retention 检查都不增加独立
样本数。原作者的 held-out 标签描述原研究拆分；对已经读过它们的本研究，
这些仍是公开开发/复现实例。一个既有模型上的结构化局部编辑可以检验特定
机制，但不足以证明无 BP 的通用训练、真实用户净收益、Cell 自发组织或
foundation model 综合所有教师长处。本包没有同等质量/完整成本的 BP
对照，故不作总体速度优势结论。

## 6. 后续读取结果的固定条件

只读取原请求回收的完整产物，核入口、协议、缓存/测试/参数/预测身份。
同时读成功与失败状态、原程序记录、变化 tensor/行、五臂完整预测、old
首索引 tie 证据、成本和遗漏清单。任一预测或 child 不符时保留不符，不从
旧公开作者数值补齐实际结果；不重跑挑选成功，不改变评价或数值容差。


# robust96 端点已闭合结果的限定独立审阅

## 结论

实际 H 1a2a94d607c-d253-1f273 已 exit 0；output_complete、output_durable、terminal_publication_confirmed 为 true，stdout 833 B、stderr 0 B，均完整 EOF，无超时、取消或自动重试。
SEARCH、10 组 DECISION/SUMMARY、父端复核与该终态一致：3 个接受、7 个 cheap 拒绝、14 个首过后未运行。三个首次接受点为 7103/k2、8207/k2、9301/k3。
这只确认原固定训练域五门及首过策略。没有由此推断逐输入改善、固定 epsilon 鲁棒性、外部分布收益或生产采用。

本轮完整读回 28 个原始 JSON 文件，共 1,592,107 B，均与原 MANIFEST 的字节数/SHA256 相等；原 MANIFEST 首末全文同一。大 JSON 以固定 version 的有界二进制块完整重组并核整文件 SHA256，没有截取代替全文。
没有下载或解码 NPZ/gzip 数组、重跑原端点/模型/AD/LP/exp-log、执行新诊断 capsule、启动 H 或写 Git。另对既有 H 作了一次 status 与一次完整 read。
本轮 280 项保存标量/状态/身份/整数交叉乘法核对均通过；详细条目及原标量在 SCALAR_CHECKS.json。它不是重新运行原科学验收器。

## 固定原件

| 原件 | 字节 | SHA256 |
|---|---:|---|
| RESULT.json | 817616 | 2854f3a5129aaf18b092364986efe2043be72ca0ce3236846956ee31631d6a10 |
| MANIFEST.json | 62090 | 7537333756e3dd7cc2731844eca0feb7f4ee2edecdfa6065da261569eb53831d |
| science/SEARCH_RESULT.json | 15717 | 7f82ac7c54f7fcf084380efa1aeb8df75eb7d42324ff9714b8ab0dda2a017a1a |
| WORK_COMPARISON.json | 13513 | 735f5a790893a2c14ea35aef5b2616fad4cf0c51b5d888b3d44334fe49cf717f |

固定根为 /home/qian-qi/.cache/ndu-e96-robust-endpoint-runtime-282018167c22-v2/science_run_v1。所有 28 个准确相对路径和读取身份列于 READ_IDENTITIES.json；两次原工具 H 回包另保存在 ACTUAL_H.private.json，不作为公开文件列入清单。

## 搜索与未评估状态

全 24 槽按 k-major、每 k 的 seed 顺序 7103/8207/9301 保留，cursor=24、active=null、failed=null、complete=true。每个 seed 的 8 槽都保存 word_reference_qualified，没有伪造未决或删除不利候选。
10 个已试验槽的 DECISION 与 SEARCH 内完整 decision 对象相等，且父端 trial_checks 中同一对象/负行计数/CE 行数一致。
7 次 cheap 拒绝没有 CE_TRACE 文件，root/Armijo 值为 null，check_evaluation 为 not_evaluated，SUMMARY 的 CE 两类负行与计数也为 null。
三个接受槽各保留 16 卷 CE_TRACE，共 48 卷；其他 14 槽 decision=null、physical_attempted=false、not_run_after_first_accept，未伪称它们通过五门或运行失败。
每个接受点之前所有 k 都已实际 cheap 拒绝；接受之后没有额外 DECISION/SUMMARY 原件，首过顺序未被新评分替换。

| seed / k | 保存结果 | 实际拒绝门 |
|---|---|---|
| 7103 / 0、1 | cheap_rejected | pixel |
| 7103 / 2 | accepted | 五门全部 true |
| 8207 / 0、1 | cheap_rejected | pixel、期望路径 MAC |
| 8207 / 2 | accepted | 五门全部 true |
| 9301 / 0 | cheap_rejected | pixel、期望路径 MAC |
| 9301 / 1、2 | cheap_rejected | pixel |
| 9301 / 3 | accepted | 五门全部 true |

## 保存均值与严格根增益

每份 SUMMARY 都是同一完整 512 ID 顺序；五个保存 mean_delta 与 mean_after−mean_before 作了整数交叉乘法一致性核对。cheap 三门与这些精确差值符号一致。
三个接受槽的根 gain 区间与原两端 root CE 的向外减法完全一致，lo>0；保存 p/4 与 p 的四倍关系精确一致，gain.lo 对 p/4 的交叉乘法满足原 Armijo 门。
SUMMARY 的旧三门与 DECISION 的五门分别检查，没有用三门字段冒充五门。

以下均为原保存整数端点，整段区间共同除以 2^160；未新增 CE/log 计算：

| 首次接受槽 | gain.lo | gain.hi |
|---|---|---|
| 7103/k2 | 2530539914539159145492475055509698119819 | 2530539914539159145492475055509698140319 |
| 8207/k2 | 1974343414470519491241716666335492752837 | 1974343414470519491241716666335492773337 |
| 9301/k3 | 1238864390818035592364025936166922296136 | 1238864390818035592364025936166922316635 |

所有接受槽的 pointwise_quality_nondecrease 与 pointwise_pixel_error_nonincrease 仍为 false。全部负行列表已完整读取并核其索引顺序、唯一性、ID 及保存计数；没有删除均值相抵的输入。

| 接受槽 | conditional CE 严格负行 | quality 下降行 | pixel 上升行 | 路径 MAC 上升行 |
|---|---:|---:|---:|---:|
| 7103/k2 | 351 | 331 | 266 | 131 |
| 8207/k2 | 287 | 260 | 276 | 236 |
| 9301/k3 | 290 | 277 | 273 | 222 |

这些原负项使“原均匀均值五门通过”不能替代新的同权重 epsilon 顶点诊断。后者仍待独立源码、完整来源和真实派发。

## 父子与完整收尾

父 RESULT 的 actual_child_exit=0、passed=true、output_complete=true，first_error=null、errors/io_errors 均为空；descendant_cleanup.complete=true、final_waitid=ECHILD、observed=[]。
leader 的 PID 来自原 Popen，终止组前的未回收 leader、group 与 session 相符；此处仅核保存事件，不操作任何旧 PID。
identity_before 与 identity_after 的原 JSON 文本完整相同，225,916 B/份；使用原整数文本比较，未让 JavaScript number 的大整数舍入掩盖差异。保存源包含 110 件，publication=19d2aa765540ce92cd06c66f525884e97acc7973。
完整期望集合为 468 个 science 文件、10 个额外 parent 文件、6 个外层基本文件；与 MANIFEST 的 483 成员加清单自身恰 484 完全相同。所有声明的 science pin 与外层 MANIFEST 对应相同。
关闭后 stdout 报总 1,142,392,552 B，与清单字节加清单自身一致。本审未重新读取其中的数组/trace 全字节，不能称为独立重验这 1.14 GB。
父工具门与 H 最终门分别保留：原 RESULT.tool_terminal_observed_here=false 合理，随后真实 H status/read 才给终态与双 EOF。

## 成本与缓存

WORK_COMPARISON 保存 110 项检查全部 equal，differences=[]；其预期/观察字段逐项相等。父端报告 complete、5120 pairs、160 volumes；本审只读取该完整报告，没有再次计算数组。
baseline 3 个 origin 共 1536 行，7 个 hit trial 共 3584 行；首个 k0 均为 origin，后续已运行槽均为复用。parent_first_error=null、cleanup_failures=[]，两端角色和完整96预测保存检查均闭合。
实际注册 evaluator 工作为 6756 次完整调用、2556724 Dense、4303770112 forward MAC、938836 节点；这是本轮完整端点评价的计算账，不是单次生成路径的期望 MAC，也不是 GPU 吞吐或端到端模型延迟。
原上游 reverse API 共 9216（旧64参考4608 + E96参考4608）仍计入；本轮新 reverse=0，不能宣传 BP-free。
实际已评 exp keys=43008、CE interval calls=6150；7 个 cheap 拒绝的 CE 未计算。父端保存检查自身不新增这些科学运算。
最终 collector wall=651271734286 ns，collector process CPU=73613492443 ns；wall 包含等待子进程，CPU 字段不冒充父子总 CPU。原 RESULT 另有写最后产物前的两个时点，未与最终值混用。
父角色记录列 role_calls=13522、parameter_copies=27044、copy payload=10384896 B，复制计费与 forward MAC 分列。

## 尚不覆盖

没有重做完整数值 TRACE/CE_TRACE join、原模型/数据完整物理读回、264/484大档归档或新的鲁棒/误差分解运算。原父端已保存的这些检查是本审消费的证据，不冒称由本审重新执行。
没有新的 USPS/外部分布结果，没有生产采用；real_holdout_qualified=false、production_adopted=false、actual_qplus_gradient_claimed=false 均原样保留。
本次未发现这些完整保存标量与实际终态之间的确定不一致。后继诊断仍须单独固定读取/解压/算术/输出帽及完整原件身份。

# R18：精确更新优化、完整成本与真实权重回放

本轮接续固定 R17 提交 `3dad9d9e41a6a80ea1a029e268b8bb7141061d41`。
截至 2026-12-14 10:51 UTC，两种更新优化保留了固定历史语义，但都没有建立
预先要求的完整流程稳定提速。真实 WeightCode 回放的数学和执行源已经独立审阅；
V3 在下载前置阶段失败，V4 尚未通过私有输入清单准入，不能声称模型复现成功。

## 1. 已经实际完成什么

| 工作 | 真实证据 | 可支持的结论 |
|---|---|---|
| 共享列范数与保守快速门 | 29,605 次查询、60,517 对比较；108 个 Fraction 小系统；124,877 次完整 Decision 比较 | 冻结历史与明确整数域内保持完整决定及拒绝语义 |
| sparse v2 的状态资格 | 35,945 个版本、440 次重建，原始状态核验和拒绝控制 | 固定有界记录上的统计增量正确；不证明并发事务、OOM 或外部身份 |
| sparse v2 完整 Direct | Colab 上 12 次完整调用、36 个数组、1,123,704 个元素，0 差异，1,056 次重建 | 更新组件的局部收益没有转成稳定完整成本优势 |
| gate 完整 Direct | 独立 Colab 请求，12 次调用、36 个数组、1,123,704 个元素，0 差异 | 完整成本和所有配对均保留；预定的稳定优势条件未成立 |
| WeightCode 数学复核 | 4,914 个精确 argmax 案例、含 1,638 个 ties；语法计数、反例与模型源检查 | 支持固定源码的局部理论；未执行模型时不生成准确率结论 |
| 进程监督 V3 | 正常、exit 7、独立 session 超时、正常退出遗留后代，四控制各一次 | 固定 Linux 关系下监督/回收行为通过；原失败和环境解释更正保留 |

源和结果分别见 [gate](gate/)、[sparse](sparse/)、[gate_performance](gate_performance/)、
[gate_review](gate_review/)、[sparse_review](sparse_review/)、
[gate_transport](gate_transport/)、[weightcode](weightcode/) 和 [weightcode_review](weightcode_review/)。

## 2. 完整计时结果

下表比值均为同一实际环境内 comparator / candidate，超过 1 才表示候选更快。
不同主机和不同运行的绝对时间不拼接成一个加速比。

| 候选与指标 | width 8 | width 256 | 结论 |
|---|---:|---:|---|
| sparse v2，Direct core 的臂中位 CPU 比 | 0.901998 | 0.713203 | 两者均未加速 |
| sparse v2，完整 outer 调用 CPU 比 | 0.949336 | 0.956745 | 两个宽度的三个配对都小于 1 |
| gate，完整 outer 调用 CPU 比 | 0.970830 | 0.959456 | 没有全部配对一致改善 |
| gate，在线 core CPU 比 | 0.979035 | 0.694171 | 没有全部配对一致改善 |

sparse v2 的完整入口 CPU 为 258.523342808 s、wall 261.203647497 s。
gate 完整入口所在 child CPU 为 240.655876 s，外层 self CPU 0.966149925 s；
二者相加 241.622025925 s。包装器内部的嵌套 CPU 不能再次相加。
其余源重建、准备、诊断、输出和归档费用均保留于各自原件。

这些是与原 dense/Direct 数值路径的比较；其中没有 BP 臂，不生成 BP 加速结论。
原 R17 与 R15 的已存在 BP/float/RLS 证据继续按各自模型、环境和合同解释，
不把“本次没有 BP 臂”误写成此前从未测过 BP。

## 3. WeightCode：理论、输入与执行状态分别记录

固定公开上游为 Gen-Verse/WeightCode 提交
`297c24db4b63c09a78d3552ac5f90865eaf95c9a`。原作者程序、
checkpoint 修订、2,568 条新命令与 1,000 条旧命令、五组消融、参数身份和评分
条件均提前固定。上述命令属于已公开测试材料，不是新收集的盲测用户样本。

[理论](weightcode/THEORY.zh-CN.md)推导了实际 first-index argmax 保留条件、
新头 bias 的严格可行区间、只用 primitive 激活下界的反例以及完整坐标共轭的
适用前提。独立 [review](weightcode_review/REVIEW.zh-CN.md)核对了原模型、程序
和有限代数；[prepare_weightcode_review.py](prepare_weightcode_review.py)
提供发布目录与原冻结目录的无改源重建。

原程序不是一次参数写入的全部成本。固定语法路径包含 15,131 加旧命令数量个
内部逻辑前向行；64 条旧命令时为 15,195 行。这是源码路径计数，不能直接换算成
每行一次调用，也不是已测得的训练时长。没有同质量完整 BP 对照时不能报告
“取代 BP”的速度倍数。

| 身份 | 实际状态 | 模型结果 |
|---|---|---|
| V1/V2 Colab plan | 分别因选项/预算拒绝，无执行 | 无 |
| V3 Kaggle | 原请求已 COLLECTED；下载源码 DNS 失败 | 无模型调用 |
| V4 Kaggle / sunfo | 原私有输入上传返回 INPUT_REMOTE_MANIFEST_MISMATCH；首次 inspect 仍为 RECONCILIATION_REQUIRED | 尚未进入模型提交；不据 provider 或上传状态宣称成功 |

V4 的固定公开输入为 21,662,163 字节，SHA256
`0f431599fdcdac95d58e2230892694c7cc5368c6d46a4f4f3c77dd1fb5871bad`。
原生输入门、所有文件身份和完整挂载校验保持启用；没有改权限、认证或绕过清单。
后续只能在明确的新运输修订或原身份已核实的恢复规则下继续，原状态不得抹掉。

最终 V4 入口 SHA256
`851d26d755d725017bd1a5c483f8bf872133058f4e7b25d568a882e25e15c6a7`，
冻结源见 [offline_v4](weightcode/offline_v4/)。
[最终独立审阅](weightcode_review/OFFLINE_FINAL_REVIEW.md)确认原科学协议未变。
[supervisor_v3](weightcode/supervisor_v3/)保留四控制原件；
[supervisor_history](weightcode/supervisor_history/)保留 V1/V2 失败，明确撤回
未经观察证实的 PID namespace 解释。超时回收只处理该监督器自己的后代，
外层终止而无最终 ECHILD 时明确保持清理未确认。

## 4. 已进入下一轮的实质问题

R18 的负结果要求进一步区分状态更新、证书、保护与诊断的费用。R19 已推进
[完整成本与复用](../decentralized-cell-learning-r19-20261214/cost/)、
[同时编辑交互预算](../decentralized-cell-learning-r19-20261214/parallel/)、
以及后续原生统计与解析 ridge 交互界。单个阶段快或单个 cell 变好，都不能跳过
整批质量、共同版本、完整成本与保护域的条件。

原 57 项总目标账本的闭合口径保持：16 项历史 CLOSED_LOCAL，其他 41 项是
不同程度的组件、协议、接入或科学义务。这不是否认已完成代码，而是防止把有限
资格重复算成未来用户收益、跨节点唯一采用、新 foundation model 或通用 BP 优势。
本轮未凭这些有限试验修改原 broader obligation 状态。

## 5. 发布核验

在提交 `cc9d6201258e81f0e27fc25c1b503f3c1dc56a76`，R18 的 263 个 blob 与
R19 的 37 个 blob 已逐路径、mode 和 Git SHA 回读一致；其余 55 个根项目、
67 个先前 qualification 项及 R17 固定树均未变化。
该回读针对上述固定提交，不声称包含之后新增的本索引和状态文件。

# 原 finite NDU 的联合参数一步：实际资格结果

唯一固定请求实际完成：**17 个案例、193 项命名检查、210 行原始账本全部通过**。三个预先固定的独立初值均产生一次可接受的更新；它们不是同一共享参数对多个输入的训练批次。

实际控制作业为 `1a2a4017f5e-d253-14ac2`，H 终态 `succeeded / exit 0`，输出完整、持久且终态确认；控制 stdout 87 B、stderr 0 B，双 EOF。内层实际 `Popen.wait = 0`，Owner 最后观察 `ECHILD`、无剩余子进程、无日志错误。完整来源见 [ACTUAL_EXIT.json](ACTUAL_EXIT.json)、[SOURCE_BINDINGS.json](SOURCE_BINDINGS.json) 和原始 stdout 文件。

## 三个固定案例

主接受门预先固定为实际坐标发生变化且 `LB − δ0 − δ1 > 0`。全七坐标参与梯度误差与共同邻域界；实际步只允许前四坐标，后三个偏好参数逐位不变。半径为 `1/64`，没有回溯、重新挑初值或修改精度。

| 案例 | 唯一 dyadic 步长 λ | 主增益下界（显示值） | 独立新策略减旧最优区间的下端（显示值） | 实际接受 |
|---|---:|---:|---:|---|
| case_1 | 1/64 | 0.000325401360214 | 0.000367031824938 | 是 |
| case_2 | 1/32 | 0.000556648116909 | 0.000587496105664 | 是 |
| case_3 | 1/32 | 0.000416176258813 | 0.000542587686917 | 是 |

表中小数仅用于展示。两端在普通浮点显示下可能相同，但原区间并非零宽；[CASES.csv](CASES.csv) 保留 48 位科学计数显示、区间宽度以及精确十六进制有理数。原始 [SCIENCE_RESULT.json.gz](SCIENCE_RESULT.json.gz) 和 [RECORDS.jsonl.gz](RECORDS.jsonl.gz) 保留所有严格比较使用的 exact hex 分子、分母。

旧 π0 来自原 Float 求解器和反向伴随；区间图在固定 π0 上包围值与七梯度，最优值区间给出 δ0。共同盒内的固定策略 Hessian 上界给出 L。实际存入的 binary64 新参数决定真实位移 s，再计算 LB。新 Float 求解器的 π1 另有 δ1；主下界扣除这两项。相对旧实际选中策略的 `LB − δ1` 另列，不能替代主接受门。

独立固定 π0 新旧区间、独立新 π1 减旧最优区间与新旧最优值区间均原样保留。这些结果验证固定有限图的实数扩展及 Float 提案传递；没有把浮点程序的离散位映射当作处处可微函数。

## 全部正反项均保留

八个 primitive 案例包含解析根、七坐标链、共享 alias 二阶项，以及零事件概率、过短事件时长、越出共同盒、零半径的预期拒绝。六个 envelope 案例保留大盒不闭合、全域物理排序、独立 36 项二阶矩阵、跨策略切换、分别遗漏 δ0 或 δ1 的反例，以及只改变偏好而输出不变的假改善。

通过资格表示预声明预期得到满足，不表示反例被接受为有效更新。本次三个主案例都产生正 margin，未出现主案例 NULL 或非正提案；协议中这些路径仍存在，但不能把未发生的运行分支写成实际覆盖。完整 17 行案例索引与每例检查数见 [QUALIFICATION_CASES.csv](QUALIFICATION_CASES.csv)。

首次 static review 发现的“解析根为零不等于区间两端必须同时为零”已在任何数值运行前修正为包含零且新下端严格大于旧上端；原旧版和最小差分留在源码审阅历史。没有因本次实际结果调整案例、精度或阈值。

## 实际费用和范围

科学入口到保存 RESULT 前：wall **1.8414501149673015 s**，CPU **1.547953066 s**。外层到最终文件之前的窗口为 **2.616624081041664 s**。这些窗口互相包含或重叠，不可相加，也不是单个算子的内核基准。

三个主案例合计原 Float solve 6 次、原 reverse 3 次、point graph 6 次、domain graph 3 次、fixed-policy point fold 9 次、optimal value-only fold 6 次、domain fold 3 次。每例实际 Float nodes/events/stops 为 50/24/190，图 nodes/edges/stops 为 75/36/285；reverse visits 分别 5/3/5。原语和 interval 整数操作计数、每阶段 wall/CPU 全部保存在 [COST.json](COST.json)。

没有 FD、RNG、模型 forward、训练器、回溯或重试。完整资格成本包含区间计算和来源核验；不能据此声称大模型训练加速、BP 被免费替代或全局最优训练已经完成。下一实质问题是同一共享参数上多个输入的固定权重聚合更新，本次三个独立初值没有完成该目标。

## 来源、运行与封存

科学源先发布于 [66f6d3b1](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/66f6d3b1f8a3b35c37bd25a89ba196a27d255790/research/ndu_completion_20261219/joint_tanh_parameter_step_20261222/v1/qualification)，执行冻结先发布于 [c34d2b24](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c34d2b247666432c844cb37c47e9e1bf181d83da/research/ndu_completion_20261219/joint_tanh_parameter_step_20261222/v1/qualification/execution)。两者都有实际全文 / Git blob 回读和真实 Git ref 退出 0；之后才启动唯一科学请求。

源冻结 SHA256：
`26790f10dd98f3ad6fbf0c382ecc4abb7772f13bb2454c054772872f6ea1fe35`。

执行冻结 SHA256：
`ca977ab018fd066ac121aa2bc6b9ad18efef8f782afed5e25dfb7449b29aba31`。

原始有限原型 `finite_ndu.py` 为固定 `ffd10b2e…` 字节。正式运行使用已绑定 Python 3.14.4 / NumPy 2.3.5，隔离参数 `-I -S -B` 和新空 pycache；H 180 秒、内层绝对 120 秒、实际工作预留 115 秒、512 MiB、CPU100、nice10。所有源码、输入和运行时首末身份一致；这里的运行时闭包不扩大成整个操作系统的证明。

本次后处理只读已保存字节和账本：核全 **25 个原运行文件**、两层 manifest、全部 210 行、193 个唯一命名检查、实际 H / Owner 终态，并回读压缩成员。没有重新导入候选、求解、求梯度或生成模型输出。详细结果见 [VERIFICATION.json](VERIFICATION.json)。

公开保存原科学 RESULT 与 210 行账本的无损 gzip，及 [PHASES.tar.xz](PHASES.tar.xz) 中 12 个完整阶段原件；原两层 manifest 仍原字节。原始身份表和私有控制绑定没有在公开投影中泄漏，完整原件继续留在 ROG。

完整私有包 `Joint_NDU_Parameter_Step_Originals_v1.private.tar.xz` 为 **384376 B**，SHA256 **9d1389e1b032889c533d1ac60a20093756b5cf50b355c68f61fc9e03c632f368**。它含原运行目录、完整源与执行闭包、运行时元数据、真实发布收据、原工具对象和精确执行请求；每个 tar 成员已与保存字节回读比较。公开投影不是原私有控制回包；原件没有被覆写。公开目录的完整文件身份见 [PUBLIC_MANIFEST.json](PUBLIC_MANIFEST.json)。

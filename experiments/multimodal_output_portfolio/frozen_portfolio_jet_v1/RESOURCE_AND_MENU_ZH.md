# 固定菜单与有限资源

状态 SOURCE_ONLY，任何数值值/运行时长/实际成功都未观察。

## 菜单

8 个正例依次为 Q0 interior、Q1 budget active、Q2 flat、Q3 rank-one、N0 shared-noise cancellation、N1 wrong diagonal countermodel、N2 two active norm、N3 nonzero sigma0/full covariance。
7 个拒绝依次为 exact R non-PSD、asymmetric H、forecast promoted to truth、changed clock/context、negative cost domain、same-account precharge budget、certificate 已保留后的固定 journal callback 失败。
最后一项是 Python caller fault fixture，不是真 OS 故障；不修改共享文件/全局环境，不调用实际 native failure。

正常完整菜单有 14 次 admit 调用（预算例在其前拒绝），10 次 assembly 尝试/9 完成，9 solver/9 certificate（含最后故障前缀），其中 5 QP、4 AFW；仅 8 动作发布。
8 个正例各做 3 个独立原数组收缩，合计 24；N2 有固定 64 次 exact Fraction 多项式二分 oracle。没有 SciPy/SLSQP 或复制 evaluator 作为唯一真值。
16 actual native intents/returns：8 residual、8 division；slope/scale7 0；MXCSR shim 操作另实计。
0 NodeOwner forward/backward、0 implicit root、0 模型、0 encoder、0 训练、0 编译、0 旧科学菜单。
每例只 1 owner attempt，报告最多 2 次，深副本污染检查不再调用数值。

## 硬界

- 每例 absolute 45s，main 科学 480s；模块导入及所有准备/收口计外层 H600s。
- 2 控制、2 状态、2 噪声列、1 资源约束；输入 packet <=32768B、context <=8192B。
- 每 AFW 最多 256 更新、257 outer observations，每线最多 1 endpoint+32 midpoints；由循环推至多 8705 host value/gradient queries，额外硬帽 10000。
- P48 真实可行动作；输入分母 <=2^32，系数组装 exact Fraction。P160 certificate 每例最多 100000 显式 checkpoint，整数参数 <=4096bit。
- 每 case 序列化完整记录 <=3000000B，所有 science IO 总写 <=16MiB、读 <=512MiB，journal <=4096 events；不截断来声称成功。
- 全 15 episode 的结构报价总帽 200000000，每普通 episode 20000000；预算负例 6249999。
- setup 2000000；每 owner construct 50000、bounded retention/report reserve 6000000；admission 200000、assembly 200000、QP 100000；每 host query 256、每 outer observation 1024；certificate 2000000、每 native leaf 100000、每 independent check 200000。

报价覆盖有限 phase 的结构步骤和受界限 copy/report，不把单位说成一字节或一CPU指令。固定尺寸、有限循环、IO byte caps 与 H 内存帽共同给实际有界性。
单个最宽 AFW episode 的硬报价不超过 6050000+200000+200000+257*1024+10000*256+2000000+300000+200000=11773168；QP episode 不超过 8850000。
完整固定菜单的保守 aggregate 报价：setup 2M；4 AFW 各11773168；4成功QP各8850000；R0 6450000；R1-R4各6250000；R5 6050000；R6 8550000。总额在 200M 内，失败按已发生实际费用保留，不自动重置。

## 输出与失败

20 个固定 science 文件：15 case JSON、INPUT_MENU.json、INPUT_BINDING.json、NATIVE.json、JOURNAL.jsonl、RESULT.json。
INPUT_MENU 包含全部原始 packet/context hex，因此包括 admission 前预算拒绝的输入。
case 保 solver queries/iterations、最新提案、已经完成的 certificate、实际 native return/page/MXCSR、work、首错和清理错误。
不能声称尚未返回的局部 assembly/series 中间值已全部持久保存；这些失败保 phase、已返回字段及实际 checkpoint counts。
任何未声明失败中止后继病例，不填充缺失数值。原 native port 污染或 IO 首错不继续；固定预期拒绝有独立 episode，可进入下一固定例。
所有旧 qualification 原件保持，new branch/ref/production caller 均未创建。

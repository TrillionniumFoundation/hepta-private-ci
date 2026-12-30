# R359 两状态全梯度实际：独立保存数据同行复核

## 结论与执行范围

本次独立复核没有发现 R359 固定菜单的数值、解析梯度、伴随方程、误差界或原件接合错误。五个自编 reviewer 模块在原件完整冻结后，本地单次执行成功：**2029 项检查全部通过，exit 0，first_error=null，later_errors=[]**。报告用时 0.11230526000144891 秒；这是保存数据复核时间，不是原实验时间。

本次只读取 ACTUAL 和 SOURCE 两个原 JSON 包；没有导入原候选，没有新 H/provider 请求，没有新模型、隐式根、sqrt、优化、采样或 native 调用。精确有理算术只检查原菜单保存的点、表达式和残差，不新增差分点。原 Colab 科学入口依然只有一次。

原始科学记录的 **123 claims、Work 5643、maxbits 34** 与固定菜单及实际产物一致。这些是原程序计数。2029 是独立 reviewer 的检查数，二者不合并冒称新科学验证规模。

## 1. 原件、源码和审阅器身份

| 对象 | Git blob | 字节 | SHA256 |
|---|---|---:|---|
| 原 ACTUAL | 086504bf6b174f7234954a435314cedb1018ae0d | 1694015 | c372c08ab870e3f89d48748fd7e1a8bd4645b23513ddeb672c241f566a762207 |
| 原 SOURCE | bbc82eb0b47e95f8a9cbd89446c510d5187e4bfd | 279384 | 0314960dfb9ccfd6ccf026b9bdf78073742c3b0d3b6bf88aa79f040e176733cc |
| 执行前冻结 reviewer 包 | f3ca79d97de5c8559dbab751bbe01ec3a6cf515b | 61456 | bc477756aa826e2f5fe2db473963da0f5e1c181664ed45973107291a03c2e47e |
| 原科学 RESULT | 原 ACTUAL 内完整成员 | 92929 | 0a6d030d21f01338c14e2b793a82327adf04385ffba0d2004ae7ea7f81f8a03e |
| 原科学 OWNER | 原 ACTUAL 内完整成员 | 15954 | 94d8fb3ab310e870598a52949db81ea431bb77d3f0aa5a8855be3f2f30cac695 |
| 独立 REPORT | 本包 REPORT.json | 288932 | a71bf530244f7065e1bc9dfe783bee8acaa9876c31d008801509ba46750db1c0 |

审阅目录为 /tmp/ndu_r359_saved_peer_282018_mm_gsbii。执行前 reviewer 完整 Git 全文回读相同；五文件 AST-only 通过。执行后两个输入与五 reviewer 文件的完整字节及九字段 metadata 均与开始相同。此次 reviewer 没有失败后重跑、格式补门或候选修补。

源包全部 20 成员 pin 逐一检查。ENTRY 中仅以 AST 提取八个部署文件的 JSON 字面量，与 SOURCE 原字逐件相等；不执行 ENTRY。FROZEN 的七个科学输入、实际 source_before/source_after、实际 FROZEN 首末、实际解释器首末全部接合。

原科学解释器为 /usr/bin/python3.13，3.13.18，6536120 字节，SHA256 dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f。独立 reviewer 使用本地 Python 3.12.16 做标准库整数/Fraction 检查；不把它当原云环境。原 complete_dynamic_runtime_closure=false 保留，不能把单解释器及被记录源码相等扩大为完整动态库闭包相等。

## 2. 原 H / 正常云链与恢复范围

原任务 ndu-r359-two-state-gradient-colab-282018-v1，Colab sunfo，adapter 73d596d7-1b46-42e5-be83-a6ae4873e22d。四个原 H：

| 阶段 | 原 job ID | 原 stdout 字节 | 首次 START MCP 是否保留 |
|---|---|---:|---|
| stage | 1a2c5ef54f6-49c7-1efad | 542 | 否 |
| plan | 1a2c5f032a7-49c7-1efd7 | 3780 | 否 |
| execute | 1a2c5f1362c-49c7-1f016 | 12995 | 否 |
| collect | 1a2c5f3cbef-49c7-1f0b9 | 22777 | 是 |

四阶段原权威终态均 H0、无 timeout/cancel/automatic retry，日志完整耐久、已同步、双 EOF，stderr 均为空。四个持久 request/started/exit/exit.witness 的 job、nonce、时间次序、exit SHA 和 publication protocol 完整核同；stage 另保留 launch/child，共 18 个原持久文件。collect 的原 START fingerprint 由原 text 用 Python 整数解析，精确为 **16633991554465058872**，对应 digest 前 16 个十六进制字符，不经过 JS Number。

必须保留范围缺口：Root 工具 store 在 execute START 后重置，stage/plan/execute 三份初始 START MCP 原响应没有恢复。本次审阅没有重建这些响应，也没有把后来读取的 request/start/exit/witness 或日志冒称初始 START。持久 request 的 request_fingerprint 字段在这个 schema 中是完整十六进制 digest 字符串；它与 START 返回的 u64 不是同一序列化形状，不强行转换或补造。

原 stage stdin 六页、ENTRY 两页、RESULT 两页均核固定 version、连续 offset、base64 原字节、chunk SHA、文件全 SHA、完整 EOF。原三件部署输入 ENTRY.py、SOURCE_BUNDLE.original.json、ADMISSION.json 全部逐字接合。正常 plan 精确声明全部 20 产物，source hash、cpu、timeout 120、public-ml-600s-work1g-art32m-v1 在 plan/execute/collect 相同。provider submit_attempts=1、cloud_execution_stopped=true、COLLECTED，正常 owned release confirmed；未使用新 runtime 或新执行填补原件。

全部 20 科学输出及原双流共 22 成员完整 hash、物理路径、version 接合。其中文本组读取 21 件，另 RESULT 两页；不存在缺件补造。原 stdout 三行分别是单 child 开始、科学 summary、child exit；子进程原 stdout 2843 字节 SHA31e607b5c0c9339bbb301f48624372b6bd6a115fe90355364237d79e149cec51 独立接合，子 stderr 为空。

## 3. 数学目标与完整梯度

原例是自编有限两状态目标，不是经验训练数据。B=1、beta=lambda=c=0、delta=rho=1；状态 1 的交付值为 -1，状态 2 为固定终端 0；唯一继续行动概率行为 (theta,1-theta)。对于本菜单 0<theta<1，令 a=2-theta。严格继续分支满足

\[
V_1=-1+\frac{\theta V_1+1}{2}
    =-\frac1a,\qquad V_2=0,
\quad A_1=\frac{1-\theta}{a}>0.
\]

真实值依赖矩阵和直接参数项为

\[
M=\begin{pmatrix}\theta/2&(1-\theta)/2\\0&0\end{pmatrix},
\quad C=\binom{-1/(2a)}0,\quad
D=(I-M)^{-1}C=\binom{-1/a^2}0.
\]

真实 M 非负且无穷范数为 1/2。给定初始分布 q，伴随满足 (I-M^T)ell=q，完整梯度是

\[
J'=(Dq)^T V+C^T\ell.
\]

对固定 q=(1,0)，ell=(2/a,(1-theta)/a)，J=-1/a，J'=-1/a^2。对光滑 q=(theta,1-theta)，ell=(2theta/a,2(1-theta)/a)，J=-theta/a，J'=-2/a^2。此时初始分布项不能遗漏。

| 原例 | J | 初始分布贡献 | 递归贡献 | 完整梯度 |
|---|---:|---:|---:|---:|
| theta=1/4，固定 q | -4/7 | 0 | -16/49 | -16/49 |
| theta=1/2，固定 q | -2/3 | 0 | -4/9 | -4/9 |
| theta=3/4，固定 q | -4/5 | 0 | -16/25 | -16/25 |
| theta=1/2，光滑 q | -1/3 | -2/3 | -2/9 | -8/9 |

四行全量解析数据、保存的 fixed expected fractions、严格分支、q 的 simplex、ell 非负与范数界、Bellman/导数/伴随残差均以独立 Fraction 算式核对。三类精确残差都为零。只比较总梯度可能掩盖初态贡献；此处两部分逐项核过。

## 4. 残差与扰动误差界

令 alpha=1/2。保存的 vhat 仍在真实不变盒内，因此

\[
\|vhat-V\|_\infty\le2\|vhat-Tvhat\|_\infty.
\]

保存的 dhat 使用真实 M,C，故

\[
\|dhat-D\|_\infty
 \le2\|dhat-Mdhat-C\|_\infty.
\]

对保存的 Mhat,Chat,ellhat，定义
s=q-(I-Mhat^T)ellhat，
epsilon_M=||Mhat-M||infinity，
epsilon_C=||Chat-C||infinity。
由真实 M 的收缩，

\[
\|\ellhat-\ell\|_1
 \le2(\|s\|_1+\epsilon_M\|\ellhat\|_1).
\]

原 Mhat 第一行和确实大于 1/2。证明与实际检查都没有从 Mhat 重新推断真实 alpha，也没有要求 Mhat 满足原 alpha 来跳过误差项。

保存的近似全梯度是 ghat=(Dq)^T vhat+Chat^T ellhat，其误差逐项核对

\[
|ghat-J'|
\le \|Dq\|_1 E_V+\|C\|_\infty E_\ell
   +\epsilon_C\|\ellhat\|_1.
\]

| 例 | 保存的实际梯度误差 | 保存的上界 |
|---|---:|---:|
| THETA_QUARTER | 1031/917504 | 13753/1605632 |
| THETA_HALF | 515/393216 | 5245/589824 |
| THETA_THREE_QUARTERS | 1029/655360 | 8517/819200 |
| SMOOTH_INITIAL_HALF | 1025/131072 | 18941/589824 |

上表每个分子/分母及对应 vhat,dhat,Mhat,Chat,ellhat,s 的全部分量均独立核对；不是只检查 error<=bound 的最终布尔值。

## 5. 原有限差分与固定半径接纳

四个例每个保留 h=1/32、1/64，两端都在合法严格分支。记固定 q 的因子 k=1，光滑 q 的因子 k=2，已保存中心差分满足

\[
FD_h=-\frac{k}{a^2-h^2},\qquad
|FD_h-J'|=\frac{k h^2}{a^2(a^2-h^2)}>0.
\]

八对保存的 left/right/fleft/fright、差商、解析导数和误差恒等式逐项相等；有限差分并不等于精确导数。h 减半后误差严格小于原误差的 1/4。没有新增 h 或调用原标量求值函数。

固定半径原例从 theta=1/2 出发，正确梯度 -4/9，单位方向 -1，半径 1/32，误差 0。整个实际参数段内二阶导数绝对值上界为 16/27。保存的结果满足

\[
\theta_{\rm new}=15/32,\quad
J_{\rm old}=-2/3,\quad J_{\rm new}=-32/49,
\]

\[
J_{\rm new}-J_{\rm old}=2/147
 \ge \frac{1}{32}\frac49-\frac12\frac{16}{27}\frac1{32^2}
 =47/3456>0.
\]

这里验证的是一个固定解析目标、一个预先声明方向/半径的严格提升；没有从它推出任意学习率、多步训练或一般网络的收益。

## 6. 拒绝前件

四个原拒绝均保留完整 traceback、原异常类型 gap_rational.InputRejected 及消息。它们是域资格拒绝，原 RETURN complete=true 表示预期拒绝被完整记录，C1_qualification=false 不被改写成光滑性通过。

- ZERO_DIRECTION：保存的方向严格为 0，零方向在除以方向长度之前拒绝。整个菜单两次 normalization entry 只有一次 normalization division。
- STOP_TIE：保存的分段函数 -1+max(0,t/2)，左右导数分别 0、1/2。
- ACTION_TIE：保存的分段函数 -3/4+|t|/2，左右导数分别 -1/2、1/2。
- NONDIFF_Q：保存的 q=(1/2+|t|/4,1/2-|t|/4)，J=-1/2-|t|/4，左右导数分别 1/4、-1/4。

三个非光滑例都只核保存的 -1/32、0、1/32 原点和明确分段公式，不把有限点观测单独当成一般 C1 检验。全部原 ordinary_node_count_unchanged、work 与最终五个解析节点计数接合。

## 7. 计数、保存完整性和限制

固定产物对应五次解析节点、四个完整梯度例、一次 ascent、各四组残差/伴随/梯度误差审计、八对原中心差分（16 标量值）、两次 ascent 标量值、三个分段边界审计（九标量值）及四次拒绝。原 interval_operations、sqrt_calls、implicit_roots、iterative_solvers、optimizers、sampling、native_calls、neural_forward/backward、old_menus_replayed 均为 0。

完整 intent→returned 与 RESULT.state 一一对应；原 RESULT 的 18 件先行产物、OWNER 的 19 件先行产物和 stdout 中最终 RESULT/OWNER 的 pin/fsync/close/readback 标记均核同。OWNER 明确不包含自身写入与之后错误；本审阅没有要求它自我包含或补写原文件。

单文件 4 MiB、原输出总 8 MiB、原共同读取 80 MiB、原 CPU/AS 上限均接合。独立 reviewer 只声明此次保存数据算术检查，没有完整 syscall 级追踪，不将 JSON 中“零调用”字段当成系统级不可能性证明。

最终结论适用于本次固定 authored 两状态目标与九个原 case、真实保存的来源链。R359 数学主文中的一般条件仍须各具体应用满足；本次结果不自动资格化非唯一最坏律的可微性、任意 STOP/action 切换、一般连续状态梯度、真实 encoder/body/decoder 训练、跨分布收益或完整 HIA 数值闭包。

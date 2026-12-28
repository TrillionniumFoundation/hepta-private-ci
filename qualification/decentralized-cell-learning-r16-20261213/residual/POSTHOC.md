# 事后诊断：用查询方向的残差证书处理原36次拒绝

## 结果与选择方式

原始八组合的产物、代码和协议保持原样。`q24_exact`的36次原拒绝全部被逐条重现；第二层证书接受36次，剩余0次。新证书没有改变这些候选的量化系数或拟议动作。四个批量的新增认证数分别为8、15、7、6。`binary64_exact`原本没有拒绝，未进入这次诊断。

该面板在看到width1的8次拒绝后选定，并在其余原始组合完成后扩展到全部36次拒绝。这是明确的事后开发诊断。36是跨配置的决策事件数，不是36名独立用户或36个新任务。更高的证书覆盖不能当作泛化、训练质量或有用工作的增加。

`posthoc_refine.py`只对记录为`-1`的行构造证书。它使用同一继承stream维护live行集合，在加入前和撤回后分别重建精确`G,T`。原Cholesky回退候选经重建后仍被第一层证书拒绝，才尝试第二层；重现失败、非有限或数值proposal失败均保留显式拒绝和原因。没有重跑所有31,214条查询的原始认证程序。

## 为什么这是更紧的证书

第一层使用全局下界`G >= lambda I`。它忽略查询`x`的具体方向，因此可能把真实很小的误差放大成保守拒绝。

令原候选为`Q/D`，原残差为`R=GQ-DT`。近似解`G^-1 x`表示为精确dyadic向量`S/E`，其中`E>0`，并计算它的精确整数残差：

\[
e=GS-Ex.
\]

对于拟议动作`a`和对手`b`，令`r=R_a-R_b`、`m=x^T(Q_a-Q_b)`和`c=Em-S^T r`。由同一个精确Gram矩阵得到

\[
DE\,x^T(W_{*,a}-W_{*,b})=c+e^TG^{-1}r,
\qquad |e^TG^{-1}r|\leq\frac{\|e\|_2\|r\|_2}{\lambda}.
\]

因此对每个对手，只要

\[
c>0,\qquad c^2\lambda^2>\left(\sum_i e_i^2\right)\left(\sum_i r_i^2\right),
\]

就能证明理想岭回归下的严格次序。中心为0且误差界为0时是可证明的并列，继续使用较小index。所有参与接受判断的量都是整数；浮点dual求解只是待检查的proposal，其精度不直接构成接受依据。

该参考调用要求整个调用期间state不变，当前driver是单线程的。这里没有实现并发原子快照协议，也没有提供来源授权、跨进程新鲜度或共识凭证。

## 实测成本

| 部分 | CPU秒 |
|---|---:|
| 独立重建精确live状态 | 9.589391 |
| 原浮点回退候选 | 0.012990 |
| 重现第一层拒绝 | 0.104729 |
| dual残差认证 | 0.148201 |
| 其他选择和记账开销 | 0.392685 |
| 选中面板计时总计 | 10.247996 |

整体wall为10.341101秒。这个诊断为独立复核重建了状态，成本不能替换原始全量程序的成本，也不是已集成两层在线实现的性能测量。原始八个配置共耗417.364841 CPU秒；其19.58–165.08倍于浮点岭回归求解的负面计时结果保持不变。

### 执行相对协议的偏差与排除项

`POSTHOC_PROTOCOL.md`要求报告各部分的CPU/wall。实际driver只记录了分项CPU和整体wall，没有分项wall。该偏差在结果之后明确披露，原协议不回写。

输入读取、固定源/输入hash检查和测试结果检查发生在计时起点之前；最终JSON序列化及写入发生在终点之后。计时包含选择stream生成、live集合维护、独立状态重建、实际原回退、拒绝重现、dual认证和记录准备。表中总计应按此边界解释，不能称为含进程启动和所有I/O的端到端时间。

## 独立检查与仍会拒绝的情形

独立Fraction Gaussian-elimination oracle覆盖75个小系统、三个撤回阶段、正确/错位/扰动的primal候选、准确/扰动/全零dual候选及两个数值配置。64,800次候选决策中43,105次接受、21,695次拒绝，未出现错误认证；其中4,822次由dual新增认证。另检查了精确dual可消除的并列、错误first-index候选、6次数值proposal异常拒绝，以及平方界恰好相等仍必须拒绝的案例。

这些检查支持实现，代数关系给出接受规则的依据。算法仍可能拒绝某些真实并列或量化后错误排序的未来候选；本次36/36不证明普适覆盖。未来生产接入还要满足原生数值语义、绑定同一不可变状态和来源授权等条件。

## 重现

先执行`test_dual_guard.py`及`test_posthoc_contract.py`。保留原八组合结果后，从仓库根目录运行：

```sh
python3 qualification/decentralized-cell-learning-r16-20261213/residual/test_dual_guard.py
python3 -m unittest discover -s qualification/decentralized-cell-learning-r16-20261213/residual -p test_posthoc_contract.py -v
python3 qualification/decentralized-cell-learning-r16-20261213/residual/posthoc_refine.py \
  --data qualification/decentralized-cell-learning-r13-20261212/wsp/cases.npz \
  --baseline qualification/decentralized-cell-learning-r15-20261213/recursive/replay.py \
  --original qualification/decentralized-cell-learning-r16-20261213/residual/results \
  --output /tmp/hepta-r16-posthoc-results.json
```

原始结果SHA256为`aad1b56d52838ca22ac2e55b37f811516ca84936e60dec7a5956dde9d800484e`。事后结果SHA256为`38182c144fee0d3b622f74068de48ef4149cde63595a3e3c0d101e6968741efd`。源、协议和runner的对应hash同时记录在结果与manifest中。

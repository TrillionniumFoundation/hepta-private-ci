# 前瞻实验方法与执行边界

## 状态

本目录是四个预定线性头的完整已知-law 实验。
源码编写和 AST 检查不执行 loss 验证、Fraction 曲线区间、拟合或策略评分。
发布本稿时仍未科学执行；实际结果必须由独立 once wrapper、执行绑定和完整 ledger 证明。

## 固定数据和拟合

| Profile | 风险 | 每动作特征 | rows | 参数 | ridge |
|---|---|---|---:|---:|---:|
| neutral_r64 | 0 | one-hot 常数 | 3 | 2 | 1/64 |
| neutral_r256 | 0 | one-hot 常数 | 3 | 2 | 1/256 |
| entropic_r64 | (2j+1)/32，j=0..31 | 1,x,x²,x³，x=eta/2 | 96 | 8 | 1/64 |
| entropic_r256 | 同上 | 同上 | 96 | 8 | 1/256 |

safe 为常量 1/2；risky 为 -1 和 5/2 的等概率 law。
设计分布在每个风险点与两个动作之间均匀，完整原子 weights 为精确 Fraction。
neutral 只调用一次 augmented least-squares。
entropic 每个 profile 从全零执行一次固定 damped Newton，绝不以另一个 ridge 的解热启动。
参考求解也是全零独立启动；不接收生产系数作为初值。
四个 profile 都保留，不按结果选最好的模型替换其他记录。

## 独立参考与计数

| kind | records | numeric | Boolean |
|---|---:|---:|---:|
| h | 15 | 15 | 15 |
| loss | 42 | 126 | 84 |
| offset | 12 | 36 | 12 |
| interval | 32 | 32 | 32 |
| refusal | 12 | 0 | 12 |
| data | 4 | 0 | 12 |
| fit | 4 | 110 | 20 |
| prediction | 68 | 136 | 68 |
| policy | 136 | 136 | 408 |
| envelope | 4 | 8 | 12 |
| 合计 | 329 | 599 | 675 |

h 的 15 点覆盖零、tiny z、两侧 1/2 分支相邻 binary64、正负 64。
loss 为六个风险乘七个差值，独立 mp.diff 检查 loss/gradient/curvature。
offset 是 0、65、2^60 乘四个风险；只检查同 offset 的代数不变性和先加后减的浮点丢失，
不宣称这些数字构成实际 owner 预算。
Fraction 区间用解析 Taylor/atanh 尾和向外量化，mpmath 只作附加有限点检查。

reference.py 不导入生产 loss、特征或 Newton 模块。
它独立逐行构造 law、风险、权重、特征和费用，输入必须全部相同。
终点 objective/gradient/Hessian 来自独立直接高精度目标与 mp.diff。
两个 eta>0 动作块各自独立求根，70 位精度、tol=1e-45、最多 50 步。
参考也可能失败；失败保留，不改精度、初值、迭代上限或容差再试。

## 验证风险与实际策略

entropic 的 33 个 j/16 风险与 32 个训练风险无交集，含 0 与 2。
这是独立风险坐标，不是新内容或独立随机训练样本。
每点保留两个真实 CE、实际浮点分数、预测误差和两个预算的选择。
B=1 只允许费用 1 的 safe；B=2 允许两动作。
实际分数严格大于才替换当前动作，因此同分保留 safe。
参考只评价实际选择，绝不按参考最优动作修正策略。
所有正 regret 记录完整保留；本协议没有“regret 必须为零”的成功标准。

整区间实数多项式误差界与条件 binary64 舍入界另列，
不能用生产梯度门槛或 33 点结果代替。
neutral 的误差声明只在 eta=0，不外推到正风险。

## 失败与持久化

每条 CASES 和 TRACE 记录立即 append/flush/fsync。
生产系数在独立参考开始之前先单独保存，避免参考失败遗失实际拟合结果。
一个 profile 的异常只标记该 profile，随后最多执行其余预定 profile 各一次；
不能重试失败 profile。任何异常、比较失败、缺少记录或数量不符使总 RESULT 为失败。
保留全部 stdout/stderr、资源终态、版本/BLAS、源码 before/after、部分文件和负结果。

## 环境与发布

前瞻运行目标为已实际探测的 Colab Python 3.13.18、mpmath 1.3.0。
NumPy 的兼容合同固定为 2.x 正式版本及 float64/lstsq/solve API。
唯一运行在任何 fit 前持久记录实际版本、已加载 NumPy/BLAS 二进制 SHA 与配置，
匹配前瞻合同才继续；不另等补丁号、不安装。科学 commit/protocol 另由执行绑定固定。
不能把原 872 的 Python 3.12.16 执行身份套到此实验。
科学代码不安装包、修改账号、改变额度或自行切换运行环境。
外层需在任何科学 import 前设置 BLAS=1、CPU 60 秒、地址空间 512 MiB、墙钟 90 秒，
使用一次 create-only execution/results 命名空间；未冻结外层和执行绑定时不运行。

已在隔离工作树实际执行仓根未改的 just fmt（其默认范围不选择 experiments），
再用同仓 frozen scripts 项目的 Ruff 0.15.13 显式格式化这 12 个 Python 文件。
全部格式化前后 AST 相同；原始输出与工具二进制身份另存 FORMATTING_RECEIPT.json。
wrapper 的 protocol SHA 随源码格式化后身份更新；科学参数和容差不变。

建议按各阶段少于 500 行发布：
1. proper_loss/problem/fit_model；
2. reference/curve_bounds/records；
3. verify_components/verify_fit/verify_policy；
4. runtime_info/verify/DERIVATION/METHOD；
5. PROTOCOL；
6. SOURCE_MANIFEST/once wrapper/binding；格式化原件与 peer 可另阶段发布。

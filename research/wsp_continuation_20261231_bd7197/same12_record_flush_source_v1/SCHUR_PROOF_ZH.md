# 同域精确投影：单工作集 Schur / LDL 复用

状态：仅源码与静态推导。新身份是 wsp-bd719729-same12-matched-execution-v5-schur-tokens-r1。没有执行新 QP、反向图、候选生成或消费者。原 cold 与 strict-warm 身份及失败记录不可覆盖、不可重放。

## 1. 原问题和不变边界

沿用固定 n=12、379 个精确行 c_j+A_j x≥0 的多面体 P。DIRECT 的一般 SPD 二次规划保持原默认实现。这里只替换 BP 每次 Q=I 欧氏投影内部的等式约束方向求解；目标、步长、128 个 scalar-F64 反向图、诊断时刻、64 次工作集迭代上限、drop/blocker 次序、原 parent 预算、F32 路径和全部独立 KKT 检查不变。

对一次当前可行点 x，g=x+f。工作集 W 中行恰有零 slack 且线性无关。原求解器解
  p − A_Wᵀ λ = −g,   A_W p=0.
此 λ 与采用 p+g+A_Wᵀ μ=0 记号的 μ 互为相反数。必须沿用原 λ：p=0 时负 λ 被 drop，返回点的非负 λ 交给原独立 KKT。

## 2. Schur 公式和唯一性

S=A_W A_Wᵀ。满行秩给 yᵀSy=||A_Wᵀy||²>0（y≠0），故 S 为 SPD。解 Sλ=A_Wg，定义 p=−g+A_Wᵀλ，直接得到 A_Wp=0 和 p+g−A_Wᵀλ=0。反之原方程推出同一 Schur 系统。因此方向与乘子都唯一，等于原精确 saddle 系统的解。

W=∅ 单独解释为零维 Gram、零维 LDL、空乘子与 p=−g；代码中的空元组/空循环实现这个分支，没有调用零维除法或假造正枢轴。非空 S 的无主元 LDL 分解存在且正对角。若实际计算未通过正 D、位宽或独立验算，立即拒绝/停止；不把奇异或不完整结果当可行解，也不悄悄改求解器。

## 3. 可复用对象和逐次新算对象

缓存只有一个槽，包含 W、选中行、S、unit lower L、positive diagonal D、完整 canonical bytes 与 generation。完整 379 行的 name/constant/coefficients 在路径开始固定，逐方向重新构造不可变数值元组并比较；origin 不作为数值系数。每次逐项核 Q=I、W 为有界 exact-int 的有序无重复元组，以及 Arithmetic 对象身份。

W 改变就丢弃旧槽并重新构造；不保留多面缓存。新因素发布前，独立 schur_factor_check.py 不调用生成器，以反向列积重新计算 S 的全部 k² 项，并对全部 k² 项核 L D Lᵀ；还核形状、unit L、上三角零、D>0 和原有位宽。完整因素事件先成功 fsync，随后才安装缓存。每次使用前再次编码全部缓存因素，要求与已核不可变 bytes 完全相等，不只比较摘要。

每次当前 g、rhs=A_Wg、两次三角解、D 除法、λ、p 都新算。没有复用旧目标、梯度、rhs、λ、p 或旧稀疏 dual。独立方向验算以反向求和逐行核 A_Wp=0，逐分量核 p+g−A_Wᵀλ=0。摘要用于定位；原字和精确等式决定接受。

## 4. 原工作集边界与完整终点验收

首个 BP 投影仍冷启动。其余最多 127 次只消费上一次“完整 KKT 返回→投影保存返回→capture”的 strict-warm seed；原当前零 slack 与精确行 rank 检查保留。原算法加入 blocker 时 A_blocker p<0 而全部旧 A_Wp=0，证明新行不在旧行张成空间；drop 保持独立。Schur 的正 D/全项核验是附加检查，不能代替这些原边界。

原 independent_dense_check.py 完全不改：每一个返回的 BP 投影都重新检查全部 379 个 primal/complementarity 项、12 个 stationarity 项、dual exact-int/唯一性/非负性和 SPD 身份。原 128 次验收、最终 full slacks、数据角色及测试封存顺序均保留。

## 5. 共同完成前缀的等价范围

比较原 strict-warm 路径与新路径，限定在相同冻结输入、实际 F64 后端和两者均完成的前缀。归纳：
1. 初始点与第一组参数视图相同；
2. 同一源反向图在相同 F64 参数/常量上产生相同 gradient words；
3. 原同一 exact conversion 和 eta 得到相同投影目标；
4. 本节唯一性给每个相同 W 的 p、λ 相同；所有零判断、drop 最小行号、blocker 比值和 tie 次序因而相同；
5. 原完整 KKT 后的点相同，下一视图、反向图和目标继续相同。

这是共同完成前缀等价，不是有限时间/位宽/64 轮/20 MiB 内完成的保证。新运算序列的中间数可以不同；原 INPUT=32768、STATE=65536、WORK=131073 bit 限和所有 CPU/墙钟仍可能先阻断。不能根据新方向解法预报加速或贬低旧 BP，也不能由精确连续端点推断更好的 F32 落地。原 τ=1/2 粗 halving 差距是另外的问题。

## 6. 独立、可核的新增运算上界

仅计该模块通过原 Arithmetic._op 的 add/sub/mul/div，不把比较、JSON、哈希、文件 IO 或图运算伪算成零成本：
- k≤12 时 Gram 构造最多 78×24=1872 次二元运算；
- LDL 对角部分 210、严格下三角部分 792，共 1002；
- 独立重算 Gram 最多 144×24=3456；
- 全部 LDL 项重建使用 Σ(i,j)(min(i,j)+1)=650 项，每项 2 mul+1 add，共 1950；
- 新建并验因子最多 8280 次；
- 新 rhs、forward solve、D 除法、back solve、p 与两种方向残差最多 1488 次/方向；
- 即使每次都重建，新增路径最多 9768×(128×64)=80,019,456 次。其余原循环/检查另计，所有运算仍共享原 300,000,000 总 cap，并非另加预算。

newbuild≤8192、direction≤8192；每个 direction 还核 144 个 identity 项与 379 个行身份。所有 attempts 先记，completed 只在对应返回后记；“linear_system_calls”仍含 DIRECT 的原调用和 BP 的 Schur 调用，不冒称都是原 Gaussian elimination。

## 7. 实际前史与当前证据限制

原 cold r1：Root 实际记录 DIRECT 完成，BP 在原 240s 臂期限终止；35 个投影完整通过，不能作最终质量排序。只读保存日志显示 35 个返回投影共 391 次 QP 迭代、33/34 相邻 working/active 相同，提示可研究固定面复用；事件间隔包含 IO/调度，不能当独占求解 CPU。

原 strict-warm r1：Root 报告外层 exit1、247.446493829s，worker post_identity=true，96 backward 与 96 KKT 已返回，95 个 BP_PROJECTION 完整保存；第 96 个保存触 SCIENCE_TOTAL_BYTES。科学目录 20,898,874 B，完整 run 148 文件/21,042,774 B。不是先碰 240s。reset4 后两组 R34 实际目录与 ZIP 丢失；Root 的原 terminal/control/counters 保存事实与已失原件分别记录，不重造没有读到的质量标量。

新 128 步未运行；当前源码不能声称已完成、提速、预算通过、真实 NDU 改善或新泛化。原 64 流仍只是已经暴露的诊断。

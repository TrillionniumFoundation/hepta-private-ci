# 终端平方损失受保护编辑：冻结前独立静态审查

## 1. 结论与实际覆盖

当前候选已具备进入所声明固定面板冻结的条件；本审查未发现需要继续修改的阻断项。先前发现的谱增益溢出、异常路径丢失汇总，以及随后发现的原数组可重建性缺口，均已在下列精确身份中修复。

本轮审查完整阅读新增 solver、driver、protocol、README、controller，并核对保留依赖的身份和相关前向/guard/编辑函数。这里只做源码、JSON、字节身份与手工代数复核；未导入生产核心，未调用 SVD、求解器、网络前向、有限差分、训练或科学 driver。预期调用计数不是已观测运行结果。源码发布、唯一正式运行及原数组独立复核仍由各自负责人完成。

候选读取位置为 /dev/shm/hcsn-b963-terminal-square-v1；本审阅报告独立保存于 workspace 的恢复目录。旧多层依赖保持其已冻结字节，原 1706 项实验不在本轮重跑范围。

## 2. 精确内容身份

下表为最后一次只读计算的文件字节数及 SHA256。八件候选文件全部与重建后的 STATIC_PREPARATION.json 一致。

| 文件 | 字节 | SHA256 |
|---|---:|---|
| README_ZH.md | 3584 | 4188a205832fbcc2dc82d8134cf214e67c099733e484a23132cea4642dbf17df |
| log_chart.py | 6857 | fe063d7de888080de211a63a7e31e001482233b89c6ff52294ce0975450d081a |
| multilayer_edit.py | 10624 | ecf03629d59eb62efe256c3e5ec9f84434a3e3e2e53d17b6aabafae49ed97d97 |
| original_multilayer_protocol.json | 11925 | 3961c19924c7ba646c8c452703754e4b62a8d004834a8159ac05bbe30f965d80 |
| protocol.json | 4617 | e3f503e751453884b03d77331961383438851278fded504776116f2154875b4b |
| qualify_terminal_square.py | 16546 | 57da3510df763d6bf96e8d8d527afa768e8d25c0a1e17157a9c6df86041c1aa9 |
| run_once.py | 3648 | 4137a0762d3113fd1ee71787c2dc1d7ef8f2bce18c10317bea06b1f1e7e0c963 |
| terminal_square.py | 6165 | 4a5ec4ca35ff132db951c6f79143b4a42ea41ce56ea841a3409ba959cde51841 |
| STATIC_PREPARATION.json | 2303 | 2f15cae3840422dfc93574b5f8576971ee59affa01d1259bcf38633f82f6649e |

STATIC_PREPARATION.json 中还保留八件候选各自的 immutable Git blob；本报告不修改任何 tree、commit 或 ref。

## 3. 方程、谱解与零维情形

令完整 guard 为 \(A_g\)，\(U\) 为其声明数值截断下的零空间正交基，\(V\) 为正交保护基 \(Q\) 的正交补。约束内编辑为
\[
R=UZV^\top,\qquad A=MU,\qquad S=V^\top X.
\]
代码求解
\[
\min_Z \|AZS-Y\|_F^2+\gamma\|Z\|_F^2,
\]
其正规方程确为
\[
A^\top(AZS-Y)S^\top+\gamma Z=0.
\]
因为 \(U,V\) 正交，\(\|R\|_F=\|Z\|_F\)，所以该正则项与实际首层参数编辑的 Frobenius 正则一致。

薄 SVD 给出
\(A=U_A\Sigma_A V_A^\top\)、
\(S=U_S\Sigma_S V_S^\top\)。
代码的 transformed_target 为 \(U_A^\top YV_S\)，复原式为
\[
Z=V_A\left[G\odot(U_A^\top YV_S)\right]U_S^\top.
\]
当 \(\gamma>0\)，
\(G_{ij}=d_{ij}/(d_{ij}^2+\gamma)\)、
\(d_{ij}=(\Sigma_A)_{ii}(\Sigma_S)_{jj}\)，并未使用 rcond 删去 A/S 的方向。缺失于薄分解的零作用方向取零，正好是严格凸目标的唯一解。其增益上界给出
\[
\|R\|_F\le\frac{\|Y\|_F}{2\sqrt\gamma}.
\]

当 \(\gamma=0\)，只有声明双侧 cutoff 保留的方向使用 \(1/d_{ij}\)，其余设为零。这是该 TSVD 模型的最小范数解；如果截断丢掉原矩阵的非零方向，不能称为原未截断问题的完整最优解或几何不可达性证明。协议已将本轮限制为分离良好的谱，保留完整原始残差、奇异值及 cutoffs。

full guard 产生 \(U\) 的零列数，full Q 产生 \(V\) 的零列数。_compact_svd 对这两种形状显式返回正确尺寸的空因子；后续矩阵乘法形成 \(R=0\)，目标残差为 \(-Y\)。没有把空数组残差误当成目标已被满足。零可达输出 \(A=0\) 同样返回零编辑并保留非零目标。

## 4. 真实终端目标及反例构造

固定网络中，风险 guard 加旧 head 的约束使一般案例只允许第四个首层 Call 方向，保护 \(Q=e_4\) 使编辑第四列为零。末层 Call 传播给出
\[
a=M e_4=(3/2,3/4)^\top,\qquad \|a\|^2=45/16.
\]
训练输入为正负标准基，故未保护三维的输入 Gram 为 \(2I\)。首例直接保存固定 one-hot 绝对终端目标及实际原网络 logits，令 \(Y=L_{\rm target}-L_0\)；独立 ambient 参考为
\[
R_{4,1:3}
=\frac{(a^\top YX^\top)_{1:3}}{2\|a\|^2+\gamma},
\]
在 \(\gamma=1/4\) 时分母为 \(47/8\)。这没有先给中间神经元制造目标，也没有在 driver 中另调一次求解器。

其余解析对照也与构造吻合：

- 可达零正则例的显式第四行为 \((3/4,1/2,-1/4,0)\)；\(\|R\|_F^2=7/8\)，目标变化平方范数为 \(315/64\)。
- 输出冲突的方向 \((1,-2)^\top\) 与 \(a\) 正交；零解的残差平方范数为 \(25/8\)。
- 受保护输入冲突只要求改变正负 \(e_4\) 的输出，且 \(RQ=0\) 强制这些变化为零；残差平方范数为 \(45/8\)。
- 同一旧 head 已被 guard 保护时，新任务若也使用该 head，则 \(MU=0\)，不可能产生非零终端变化。
- full guard 和 full Q 两例分别检查左、右零空间为空的不同机制。

这些常数为手工精确代数核对，不是新数值运行。正式独立审核应以实际送入 solver 的保存 Y 为求解参考，不用另算的高精度基线偷偷替换它。对通过 \(L_{\rm target}=L_0+Y\) 构造的控制，浮点加法可能产生少量重建残差，应从保存数组报告。

## 5. 前向接线与持久化

apply_first_layer_edit 只令首层 \(D_0\) 减去 \(tR\)，复制其余参数。driver 对每个案例的 train、probe、protected 输入，在 \(t=0,1/2,1\) 真正调用原三层 forward，所有下游 q 从编辑后的网络重新计算，没有缓存 q 来强制风险不变。

新 logits 从实际末层 log-Call 和 risk-logit 计算。driver 同时核对其与 \(L_0+tMRX\) 的关系、旧 head、每层 q/risk、每层 Call 变化及受保护输入的全部通道。实际终端平方损失使用保存的绝对目标重新计算，并与预测目标加同一正则比较。非零正例在 train/probe 的正步长还必须出现可观测终端信号和严格目标下降。

预期面板为七个成功求解案例与五次明确拒绝调用；guard 7 次，基线 forward 21 次，路径 forward 63 次，共 84 次实际 forward。全局计数不符会形成失败项；本审查的实际科学调用仍为零。

求解前保存 case、网络/head 与 solve_inputs；成功返回后保存解、全部诊断、四个 SVD 基、各路径原状态及目标。四个基的保存尤其必要：重复奇异值允许旋转，不能仅由 A/S 和奇异谱唯一恢复 transformed_target。现有字段足以让后续审核只用保存的因子进行乘法重建，避免再次求 SVD。

五个拒绝控制在调用前保存原数组及标量；NaN 保留在 NPZ。预期 DomainError 保存实际类型和消息；非预期异常保存 traceback、形成失败并继续最终汇总。各科学案例也保留已写出的数组与异常，不通过重跑覆盖。

## 6. 已解决的静态发现

**谱增益数值缺陷。** 初稿直接计算 \(d/(d^2+\gamma)\)。有限 \(d\) 的平方可以溢出为无穷而使增益静默变成零，其他数组和目标仍可能有限。修订以 \(\sqrt\gamma\) 分两支：
\[
d\le\sqrt\gamma:\quad
\frac{d/\gamma}{1+(d/\sqrt\gamma)^2},\qquad
d>\sqrt\gamma:\quad
\frac{1/d}{1+(\sqrt\gamma/d)^2}.
\]
两式在精确算术等价，平方的比值均不超过 1。奇异值乘积本身非有限，或两个正因子的乘积下溢为零时，明确拒绝。该修正未增加科学面板。

**拒绝路径汇总丢失。** 初稿对负控只捕获预期 DomainError，其他异常会跳过最终 all_checks/summary。修订已增加非预期异常记录和失败门。

**原数组可重建性与调用前证据。** 与 hx_math 交叉审阅后，补存四个 SVD 因子、solve 前输入和五个拒绝的完整原输入/实际结果。原先只存奇异谱不足以审核重根下的谱坐标。

**控制器启动异常。** run_once 已捕获启动/preexec 异常，记录 launch_exception 和实际耗时，返回失败且不重试。超时、信号退出和正常退出仍分别保留。

## 7. 控制器、成本与资源解释

controller 拒绝已有 execution 目录；运行前验证全部冻结文件 SHA256，只启动一次 producer，运行后重新记录来源身份。子进程地址空间限制为 1 GiB，CPU 时间限制 60 秒，wall timeout 为 120 秒。stdout/stderr、退出状态、超时、启动异常、wall/子进程 user/system CPU 时间及 Linux max RSS 均进入 receipt。

六个常见线程环境变量均请求值 1。receipt 已明确这只是环境请求，未进行 native BLAS getter 或 CPU affinity 观测，不能把它写成“已实测单线程/单核”。driver 的科学 wall 与 controller 包含启动的 wall 属于不同计时范围，不可相加。

控制器返回值不替代科学结论；正式结论仍须读取全部门、case 异常、计数及独立原数组审核。

## 8. 范围边界

这次实现补的是固定受保护特征子空间内、直接终端标签平方损失的闭式编辑块。它不是交叉熵优化资格，没有留出质量或等质量速度比较，没有解锁一般多层特征变化，也没有资格秩阈值邻域或任意极端浮点输入。

保护同一旧 head 的反例仍明确保留；全层风险冻结对可改变函数族的限制没有因增加终端目标而消失。只有在正式运行和独立原数组复核完成后，才能报告该小面板的实际通过与成本。

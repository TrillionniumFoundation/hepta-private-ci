# 未修正 renewal 聚合递推的独立理论与静态审阅

## 1. 结论与范围

对固定均匀时间网格、固定整数步不应期、共同的逐段吸收核和固定空间求积，原 cohort 加 Volterra 的事件强度 J 可以精确改写为一个聚合密度递推，固定梯形 mean_count 也随之相同。这里“精确”指有限求积映射在实数算术中的恒等；不承诺浮点逐位相同或连续极限误差。

本审阅针对原未修正权重 h。cusp 的权重随群龄变化，不能直接套用这个单状态闭合。旧逐 cohort 的概率/尾部拒绝门、旧 active_mass 等诊断也不自动继承。

证明基于实际读取的 renewal_transport.py；随后完成的新 aggregate_renewal 源码静态对照与身份见第 9 节。没有执行数值实验、性能测量或旧源修改。

## 2. 网格、核与状态的精确定义

记 N 为时间区间数，M 为空间节点数，t_n=nh，h>0。不应期 r=dh，固定整数 d>=1。空间节点 y_l>0 和权重 w_l 固定；相对漂移 a_n=mu-(b_{n+1}-b_n)/h。所有 cohort 在同一日历段使用相同的 a_n、sigma 和吸收核。

定义 K_n[l,k]=killed_kernel(y_l,y_k,a_n,sigma,h)，向量 k_{xr,n} 和 k_{x0,n} 分别从新释放点 xr 或初始点 x0 传播到空间节点。局部首达密度为

\[
f_n(x)=\frac{x}{\sigma\sqrt{2\pi h^3}}
\exp\!\left[-\frac{(x+a_nh)^2}{2\sigma^2h}\right].
\]

f_grid,n 在网格上取值；f_xr,n、f_x0,n 在两个原子位置取值。它是段起点给定位置时，恰在段末的首达时间密度，单位为 1/时间；不是本段累计吸收概率，也不能替换成该概率除以 h。

p_n 是 t_n 时刻已经传播到网格的存活混合密度，**不包含恰在 t_n 新释放的点质量**。令

\[
p_0=0,\quad J_0=0,\quad m_n=p_n\odot w,\qquad
e_n=\begin{cases}hJ_{n-d},&n\ge d,\\0,&n<d.\end{cases}
\]

e_n 为 t_n 释放的重置点质量。J 是强度，故 hJ 才具有质量单位。初始单位点质量另由 delta_{n0} 处理，不能把 x0 当作网格插值或提前并入 p_0。

聚合递推为

\[
J_{n+1}=m_n\cdot f_{\rm grid,n}+e_nf_{xr,n}
 +\delta_{n0}f_{x0,n},
\]

\[
p_{n+1}=m_nK_n+e_nk_{xr,n}+\delta_{n0}k_{x0,n},
\qquad n=0,\ldots,N-1.
\]

网格密度转成质量只在源端乘 w；核输出已经是目标端密度，不能再乘一次目标权重。

## 3. 与旧 cohort/Volterra 的有限维恒等证明

设 rho^0_n 为旧初始群在 t_n 的网格存活密度，rho^{(k)}_n 为旧释放时刻 t_k 的重置群在 t_n 的网格密度，n>k。每一群的传播是相同线性映射 T_n(u)=(u odot w)K_n。新群满足 rho^{(k)}_{k+1}=k_xr,k，随后逐段传播。

旧首达密度表 R_{k,i} 在 i=k+1 等于 f_xr,k，在 i>k+1 等于 (rho^{(k)}_{i-1} odot w) dot f_grid,i-1；初始群的 f^0_i 同理。由于 xr>0，释放当刻的 R_{i,i}=0。

对 n>=1，归纳假设为

\[
p_n=\rho^0_n+\sum_{k=d}^{n-1}hJ_{k-d}\rho^{(k)}_n.
\]

n=1 时 p_1=k_x0,0，且尚无非零释放，假设成立。在下一步代入聚合通量，再加当前释放的 e_n f_xr,n，得到

\[
J_{n+1}=f^0_{n+1}
 +h\sum_{k=d}^{n}J_{k-d}R_{k,n+1}.
\]

令 i=n+1、j=k-d，便是旧实现

\[
J_i=f^0_i+h\sum_{j=0}^{i-d-1}J_jR_{j+d,i}.
\]

聚合状态更新的线性性同时给出下一时刻的归纳式，故整个 J_0,...,J_N 相同。h 权重不需另减半：旧 Volterra 梯形的两个端点分别有 J_0=0 与 R_{i,i}=0，非零的内部节点均取完整 h。

因此固定梯形计数

\[
C=h\left(\frac{J_0}{2}+\sum_{i=1}^{N-1}J_i+\frac{J_N}{2}\right)
\]

也完全相同。这不是把首达密度当累计概率；旧 initial_first_hit_density 与 first_hit_probability 是不同输出，证明只使用前者。

条件是每群共享同一日历段传播算子，且参数和求积配置相同。若核依赖 cohort 年龄、个别群的适应状态，或随群分别变化，线性求和不能这样穿过传播。此恒等式本身也不是原非线性内生反馈 SDE 的闭合证明。

## 4. 释放索引、无重置及末步

J_j 的事件在 t_{j+d} 释放；新释放点在该时刻尚无首达通量，首次贡献是 J_{j+d+1}。因为 J_0=0，最早非零重置反馈为 J_{d+2}，来源是 J_1。把 e_n 错写为 hJ_{n+1-d} 会提早一段。

若 d>=N，所有前向段的 e_n 均为零，强度退化为初始群首达密度，与 reset_margin 无关。更精细地，d=N-1 时直到 J_N 也没有非零重置反馈；首个由 J_1 产生的释放恰在终点，零年龄通量为零。

若接口返回 p_N，最后 n=N-1 段也必须执行 K_{N-1} 传播。旧 cohort 前向为只生成通量/CDF表而跳过最后一次网格传播；不能据此省略新返回状态的末步。

p_N 仍不包括恰在终点 t_N 释放的原子 e_N。其网格积分 p_N dot w 只是离散末态量，不等于旧 active_mass。旧 active_mass 使用末段解析 survival，并对释放时间积分取梯形；在可达终点释放时还包含 hJ_{N-d}/2 的端点原子贡献。即使没有该端点贡献，空间求积的核积分也不等同解析 survival。若要恢复这些输出，应按其原定义单独推导和验证，不能把一个求和重命名为旧诊断。

## 5. 复杂度与拒绝域不能混为等价结论

原 forward 同时保存当前各 cohort 密度 O(NM) 及通量/CDF表 O(N²)，再加核工作区 O(M²)。不能把这个前向内存直接写成 O(N²M)。**O(N²M) 是旧 manual VJP 保存每个时刻全部 cohort masses 的磁带成本**，因为保存行数随时间累计。

新前向只需一个聚合密度；若为反向保存 p_0,...,p_N，状态历史为 O(NM)，核/partials工作区 O(M²)，故总量 O(NM+M²)。若只求前向且不保存历史，还可逐步滚动状态，但不是当前保留完整磁带 API 的存储口径。

密集传播时，旧逐群更新的算术量约为 sum_n nM²=O(N²M²)，新聚合为 O(NM²)。两者仍需构造逐段核，且实际速度受内存布局、BLAS、N/M和实现常数影响。本推导不构成实测加速、峰值 RSS 或端到端训练时间证据。

旧 forward 逐一检查每个 cohort 的累计概率、剩余 survival、未分配质量及 tail；包括当前再生系数为零、未被使用的群。单个聚合状态不保存这些个体量，不能自动复现同一拒绝门。强度/计数的代数等价，不等于整个旧 API 的诊断或接受域等价。

所以数值比较应在两种实现共有、可计算且通过旧门的输入上逐值验证；新接口需如实标明自己的局部/总态数值检查。不能删去旧门后宣称无条件替代，也不能用总态质量正常证明每群概率误差都受控。

## 6. 一阶反向的独立结构核对

对只依赖 J 和固定梯形计数的损失，初始化各 J 的上游，并取 bar p_N=0。从 n=N-1 逆序到 0，固定 w 时有

\[
\bar m_n=\bar J_{n+1}f_{\rm grid,n}+\bar p_{n+1}K_n^\top,
\qquad \bar p_n\mathrel{+}=\bar m_n\odot w,
\]

\[
\bar e_n=\bar J_{n+1}f_{xr,n}+\bar p_{n+1}\cdot k_{xr,n},\qquad
\bar J_{n-d}\mathrel{+}=h\bar e_n\quad(n\ge d).
\]

每段还需将同一上游传给 f 与 K 的 a/sigma 导数；x0 的点源链仅在 n=0，xr 的点源链带 e_n。a 到边界与 mu 的映射仍为相邻节点加减 bar a_n/h、mu 累加各段 bar a。J_0 和 p_0 为常数，最终对它们的伴随丢弃。

即使 bar p_N=0，最后一段的首达密度 f 仍决定 J_N，末段 flux 参数导数不能跳过。若未来接口支持终态密度上游，则 bar p_N 不再为零，还必须包含末段 K 的导数；仅将 p_N 作为数值诊断的当前接口不应暗示已经支持这一扩展。

## 7. 为什么 cusp 权重不能直接套用

cusp 修正中，释放群 k=j+d 在评价时刻 i 的系数为

\[
[h+\beta_{k-d}E_{i-k}]J_{k-d}.
\]

它随评价时刻与群龄改变，而上面的 e_k=hJ_{k-d} 在释放时只注入一次。将 e_k 改成某个固定标量，不能使同一群在所有未来 i 都带上不同 E_{i-k}。若要进一步闭合，需要保留年龄信息、证明某个额外状态表示，或明示近似及其误差；当前单个聚合密度没有完成这件事。

即使平直路径上 beta=0，使未修正与 cusp 前向值暂时相同，也不能借此把未修正 VJP 当作 cusp VJP。对边界曲率的扰动会改变 beta；此前独立 cusp 审阅已证明平直无重置计数仍有直接 beta 边界链。

## 8. 后续静态对照与资格边界

源码静态核对重点为：e_n 的 n-d 索引、初始点源仅注入一次、源端权重、末段 p_N、明确不同的概率拒绝语义，以及不输出伪装成旧诊断的量。反向重点为 delayed bar J 链、最后一段 flux 链、初始/reset点源链及固定配置。

数值资格需要新聚合实现与旧未修正算子的同参数逐值比较，并独立检查全部物理坐标的一阶导数；不能只凭两条接口共用同一反向而相等就宣布梯度正确。无重置、最早可达重置、较长历史及末步均需覆盖。该审阅只提出核对标准，不替开发者执行实验或扩大其冻结协议。

本证明对应的旧源身份可由提交 99f0a760369c1c2ee6ff5f20cec59918e070008c 下的 [renewal_transport.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99f0a760369c1c2ee6ff5f20cec59918e070008c/research/hcsn_moving_boundary_20261218/renewal_transport.py) 复核；已冻结 SHA-256 为 18129521aafd041b8988bbc0cc84861dd0ae88ab61f0e880f57d5ab3645e2484。新的准备阶段源码身份与实际静态检查见第 9 节，不能以理论稿代替新实现数值资格。

## 9. 已读取的新理论和源码

随后实际读取了 root 的 [THEORY_ZH.md](../../aggregate_renewal/THEORY_ZH.md)，SHA-256 为 b63dfbdc90da282cb613e02e8d8ffc11fa7cbd79123c0e527d1596ee5ce7190b。其列向量记号中的 K_n*v，与本报告行向量伴随的 bar_p*K_n^T 完全一致；局部参数导数中固定 e_n、再由 lambda 传播其间接依赖，避免重复计数。完整归纳、点源距离导数、边界映射、末态限制和新旧复杂度均核对通过。

已实际读取 aggregate_renewal/forward.py、manual.py、torch_bridge.py。此时仍处于源码准备阶段，未运行数值资格；读取身份及 AST 摘要保存在 [static_identity.json](static_identity.json)，后续冻结版本须另记，不能沿用准备阶段 SHA。

前向检查未发现索引或权重遗漏：n-d 决定释放，n=0 只注入初始点，源端乘空间权重，最后一段也生成 p_N，计数仍为固定梯形。返回终态网格质量时明确不称作旧 active_mass。

新增局部门把段起点的聚合网格质量、释放原子及初始原子组成一个非负离散测度。解析 H+S 应等于该入质量。截断外的 killed 密度由相同起点的自由 Gaussian 末点尾概率控制，因此代码使用的加权 ndtr((x+a*h-cutoff)/(sigma*sqrt(h))) 是合法上界。检查 survival 与下一步网格积分之差是否落在 [-allowance, tail_bound+allowance]，与代码声称的局部总态门相符。这个上界可能宽松，不是全部连续误差小于 mass_tolerance 的证明，也不是旧逐 cohort 或全局守恒证书。

反向检查未发现全参数链遗漏：historical=index-d，historical>=1 时传播 bar_e 回旧 J；J_0 固定为零而忽略。即使 released=0，代码仍计算 bar_e 的间接链；直接 xr/kernel 参数贡献才带 released。末段 flux 链保留，n=0 归到唯一初始点源。矩阵反向按向量收缩，不构造 bar_K 外积。

Torch bridge 只暴露 J，并由固定梯形权重构造 count；终态 density 不作为 autograd 输出。保存原输入张量供版本检查，once_differentiable 限定一阶，CPU/FP64、相对 margin、固定 profile 和独立 checkpoint 配置的语义清楚。上述静态检查不替代即将冻结的新有限差分、接口及数值比较面板。

## 10. VJP 协议与证据保存的静态核对

已读取 qualify_vjp.py、vjp_protocol_v1.json 和 VJP_THEORY_ZH.md。两条路径、两个目标、13 个坐标、两个差分步长确为 104 项比较。新旧 J/count 与新旧 VJP 在相同配置的基准点比较；有限差分重新调用新聚合前向，可提供独立于手工段导数的链式检查，但不是独立连续模型真值。

协议另检查无重置的 xr 梯度、J[d+1] 与 J[d+2] 的首次重置链、纯 J0 上游为零、两项平移不变性、混合上游线性及方向差分。Torch 对照使用全参数梯度；一次 SGD 只测试固定模型族中的重置 margin 更新，不作为泛化或速度证据。

runner 要求显式 --output-dir，并在读取测试配置前用 mkdir(exist_ok=False) 预约新目录，已有目录或文件均拒绝；后续 partial 与 summary 仅在本次新目录内保存。每个差分模板、路径完成、拒绝检查和单次更新均有阶段记录，避免将数量不同的进度记录混称为独立科学检验。

静态审阅发现的一个具体问题是：末尾 source_after 散列读取原先在异常捕获之外，冻结源缺失时可能再次抛错、漏存最终失败 summary。实现者已在冻结前修复，实际源码将 OSError 保存为 source_after_error，source_unchanged 保持 False，随后仍写失败 summary。此项是证据保存修复，不改变数值算子；审查者只读核对，没有执行 I/O 或数值面板。

## 11. 最终冻结身份附录

已发布核心提交为 90a8f9a6c83bde36027e4f705048921a72ef2be8，VJP 冻结提交为 b36744266795e7a258275f5f9b17cca365d717a1；审查者实际读取后者的 Git commit 对象，确认其第一父提交为前者。

已独立读取 vjp_frozen_sources.json 并逐个核对其 11 个文件，当前 SHA 全部匹配；同时用标准库 AST 解析保存当前 Python 身份。完整结果见 static_identity.json，准备阶段记录仍保留，没有覆盖成最终身份。

冻结清单 SHA-256：372ab8535f1cf3991c904330e8dcc2bfafb4c4e7146aa1299c19da5599b72977。

| 文件 | 最终 SHA-256 |
|---|---|
| forward.py | 497028382e2e3e868ee9e7e5274ec90aefaba05cae581fa360f299ef5aeb6056 |
| manual.py | d0590fa51f4969b7223acc92cf2e859a06f1ae5919171f2be90f41e6f1f8c81a |
| torch_bridge.py | 2bbfff5e0b8c72371496d9bd798d349a5ca6380e0fdc92ee45dbbfc2787eb0ab |
| qualify_vjp.py | 0261773041d45a4d930458617c3461f6310f7be3428a68ecc2f00db8cd3dc51c |
| vjp_protocol_v1.json | 9722c8d3d55e22e26ecf7f78305c0430ef27b6979cd563e3bf3c7f4c7643f82c |

最终 manual 显式释放每段矩阵与偏导，限制跨迭代保留的工作区；新旧公式不变。vjp_format_identity.json 记录加入资源生命周期编辑之后的纯格式化 AST 一致性；vjp_review_fix_identity.json 则单独记录 runner 异常保存修复及其后格式化，不能把两次实际源码编辑说成只有空白变化。

原 renewal_transport.py 与 renewal_vjp/manual.py 字节仍分别为 18129521...、7d0083...，没有修改。以上是理论、静态代码和身份审查结论，正式值/梯度资格及计时结果须由独立冻结运行另行提供。

## 12. 已保存 VJP 资格结果的独立核读

正式运行结束后，本审查者只读取 aggregate_renewal/results/vjp_v1 的 JSON，使用标准库重算已保存标量的差分、误差和计数；没有重新调用数值算子。机器记录见 [VJP_RUN_V1_REVIEW.json](VJP_RUN_V1_REVIEW.json)。summary.json 的 SHA-256 为 ebcb7ecf3b61a94397c49e9cd115afb912650605cd24a17d8c62e3eab7e935d3，源提交为 b36744266795e7a258275f5f9b17cca365d717a1。

104 项坐标比较的差分均能由保存的正负扰动标量重建，最大绝对误差为 6.379137218459618e-10；混合方向比较最大误差为 6.610146874308498e-10。由基准点数组重算，新旧 J/count 最大差为 2.220446049250313e-16，新旧梯度最大差为 1.7763568394002505e-15，Torch 包装与手工 VJP 的保存梯度完全相同。

61 条阶段记录分别为目录预约 1 条、基准点 2 条、有限差分模板 52 条、路径完成 2 条、方向检查 2 条、拒绝检查完成 1 条、单步更新完成 1 条。52 个模板各包含两个目标，构成 104 项比较。5 项契约拒绝均报告通过；11 个源文件运行前、运行后与本次核读时的 SHA 一致。

在 d=2 的重置案例，J3 对 reset margin 的梯度为 0，J4 的梯度为 -1.9515317275683186，符合首次影响为 J[d+2] 的时序。保存的单次 SGD 参数更新及前后损失可由记录标量重算一致。纯 J0 上游、平移不变性等检查的通过状态来自保存结果；本次核读没有再次执行这些科学检查。

每个案例报告的新密度历史为 9216 字节，旧保存 masses 为 35840 字节；相应完整命名数组估计分别为 2140288 与 2212784 字节。前一局部数组比值不能解释为进程内存或实际速度比。这个结果只确认冻结有限求积映射的值与一阶反向资格，不构成连续方程精度、cusp 校正、跨窗状态、终态梯度或性能结论。

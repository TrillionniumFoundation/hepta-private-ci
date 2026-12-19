# Cusp renewal 一阶 VJP 独立审查

## 1. 结论与证据范围

独立审查者：learning_review。静态审查对象为不可变提交
[6c857206c3a5b08b9be8607f6676d424008d4283](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/6c857206c3a5b08b9be8607f6676d424008d4283/research/hcsn_moving_boundary_20261218/renewal_cusp_vjp)。

已通过 GitHub 文件接口实际读取 manual.py、cohort.py、torch_bridge.py、verify_extraction.py、__init__.py，并读取原始提交及此提交下的旧 renewal_vjp/manual.py。此报告包含独立推导、远端正文静态检查和文本身份检查。恢复的执行环境也已读回新 manual.py，SHA-256 与远端正文相同。本报告不把旧模块的数值资格转移到新模块；新有限差分、Torch 和拒绝案例尚待执行。

在严格正权重、有限数值的固定配置内部，所读实现包含正确的一阶链条，未发现实质代数遗漏。正式资格仍需对最终冻结源码执行新协议。若格式化改变字节，应另记身份，不能沿用本次 SHA 冒充新的运行源。

## 2. 实际求导对象

固定时间 t_i=ih，i=0,...,M，固定 r=dh，整数 d>=1；固定空间节点、权重、截断及预算。可微输入是边界 b、独立相对 margin x0/xr、漂移 mu 和 sigma>0。令

\[
a_k=\mu-\frac{b_{k+1}-b_k}{h},\qquad
\gamma=2\sqrt{\frac2\pi},\qquad
\beta_j=\frac{\gamma}{\sigma}(a_{j-1}-a_j),\quad 1\le j<M,
\]

并固定 beta_0=beta_M=0。E_m 是固定 h 下 sqrt(t) 的积分与梯形求积之差，本接口不传播 E、h 或 d 的导数。记 R_{k,i} 为时刻 k 释放的重置群在 i 的首达密度，f_i 为初始群首达密度。前向为

\[
W_{ji}=h+\beta_jE_{i-d-j},\qquad
J_i=f_i+\sum_{j=0}^{i-d-1}W_{ji}R_{j+d,i}J_j,\qquad J_0=0.
\]

beta 的索引是事件时刻 j，R 的索引是释放时刻 j+d，两者不能互换。修正计数为

\[
C=\sum_{i=0}^{M}c_iJ_i,\qquad
c_i=h+\beta_iE_{M-i}\ (0<i<M),\qquad c_0=c_M=h/2.
\]

这是接受域内有限求积映射的导数，不是针对重置时刻选择、延迟索引或连续时间极限的求导。新 evaluate 拒绝零权重，限定在严格正权重内部；比旧 cusp 前向允许非负权重的域略窄，接口已明确这一限制。

## 3. 两条 beta 反向链

对固定上游向量 g 和计数上游 eta，令 L=g^T J+eta C。初始化

\[
\bar J_i=g_i+\eta c_i,\qquad
\bar\beta_j^{\rm count}=\eta J_jE_{M-j},\quad 1\le j<M.
\]

第二式是计数权重对 beta 的直接链，不能仅通过把 g+eta*c 交给强度 VJP 来获得；两端 beta 为常数，直接伴随置零。

按 i=M,...,1 逆序，对 j=0,...,i-d-1 累加

\[
\begin{aligned}
\bar f_i&\mathrel{+}=\bar J_i,\\
\bar R_{j+d,i}&\mathrel{+}=\bar J_iW_{ji}J_j,\\
\bar J_j&\mathrel{+}=\bar J_iW_{ji}R_{j+d,i},\\
\bar\beta_j^{\rm rec}&\mathrel{+}=\bar J_iE_{i-d-j}R_{j+d,i}J_j.
\end{aligned}
\]

最后一行不再乘 W。逆序先汇合未来对 J_i 的贡献，再传向较早事件；J_0 固定为零，最终对它的伴随不传播。

所读 manual.vjp 正确初始化 bar_j、beta_direct，分别填入 bar_initial/bar_reset 并累计 bar_beta，再调用一次 cohort_vjp；没有再次调用旧 h 权重递归。输出的 beta_adjoint、beta_direct_count_adjoint 和 beta_recursive_adjoint 可分别检查两条链。

## 4. beta 到物理输入的链条

保留 cohort 对 a、sigma、x0/xr 的全部导数，再加

\[
\bar a_{j-1}\mathrel{+}=\frac{\gamma}{\sigma}\bar\beta_j,\qquad
\bar a_j\mathrel{-}=\frac{\gamma}{\sigma}\bar\beta_j,\qquad
\bar\sigma\mathrel{-}=\frac{\beta_j}{\sigma}\bar\beta_j.
\]

最后按 a_k=mu-(b_{k+1}-b_k)/h 映射：边界两端分别加减 bar_a_k/h，mu 的导数是各 bar_a_k 之和。beta 的直接 mu 导数精确为零，相邻漂移中的 mu 抵消。实现不加此项，避免人为留下浮点求和残差。等价形式

\[
\beta_j=\frac{\gamma}{\sigma h}(b_{j-1}-2b_j+b_{j+1})
\]

给出三点边界模板 [+1,-2,+1] 乘 gamma*bar_beta_j/(sigma*h)。所读实现的邻 a 累加和边界映射与此一致；sigma 加上 -beta^T*bar_beta/sigma，没有漏掉或重复 cohort 的 sigma 项。

x0/xr 是独立相对安全距离。若外层由绝对状态减 b_0 构造 x0，还须由外层传播该减法；本模块不猜测或重复加入。

## 5. 容易遗漏但必须保留的退化案例

**平直路径 beta=0 不等于 beta 的参数导数为零。** 此点前向修正消失，边界曲率扰动仍给出非零 d beta。beta 对 mu 的直接导数为零，对 sigma 的直接项在此点也为零，但边界二阶差分项不能删去。

**没有可达重置时仍须处理计数的直接链。** 若 d>=M，J=f，bar_reset=0，reset_margin 梯度为零。强度目标不需要额外 beta 链；计数目标仍含 eta*J_j*E_{M-j}。只验证强度或只验证非平直重置路径，均可能漏掉这一错误。

还有一个可直接核对的恒等式：在平直且 d>=M 的路径，令 q_j=J_j E_{M-j}，两端 q_0=q_M=0。修正计数与旧梯形计数的边界梯度差为

\[
\Delta\bar b_k=\frac{\gamma}{\sigma h}(q_{k-1}-2q_k+q_{k+1})\quad(0<k<M),
\]

两端分别为 gamma*q_1/(sigma*h)、gamma*q_{M-1}/(sigma*h)。两种计数对 mu、sigma、x0/xr 的梯度在该点相同。这个恒等式只是辅助结构检查，不能代替新前向的有限差分。

固定独立 margin 时还应满足两个平移不变性：

\[
\sum_k\bar b_k=0,\qquad
\bar\mu+\sum_k t_k\bar b_k=0.
\]

第二式对应同时把 mu 增加常数、把边界增加同斜率直线，所有相对漂移不变。它们能够定位映射符号错误，但不足以单独证明全坐标梯度正确。

## 6. 受控提取、预算及 Torch 接口

旧 RenewalTape.vjp 包含旧强度递归和 cohort 反向，不能整体复用来处理新 W_{ji}。新 helper 只提取从 density 初始化到返回的 cohort 主体；新调用方先生成正确的两张 flux 伴随表，再做一次 cohort 重放。局部 killed kernel 与首达密度的 partial helper 继续来自冻结旧模块。

独立读取原始提交 203ecfe8ef6db7d846639f943c28e548127fd867 及新提交下的旧 manual，Git blob 和全部正文相同。对旧尾段仅做 self→state、移除一层四空格缩进、忽略末尾空白后，与新 cohort.py 的 101 行尾段严格文本相等。此项是实际远端正文检查，恢复后的实际 Python AST 核对见第 9 节。verify_extraction.py 的 AST 比较只归一化状态变量名、忽略位置属性，不把资格转移标志设为真；其 wrapper/setup 不在尾段比较范围，已另行静态检查：profile、n/m、a 来源与旧方法一致，新增形状及有限值检查合理。

新增预算为旧 estimate 加 8*[2*(M+1)^2+20*(M+1)]，在 _weight_plan 和 parent 前检查；不会先分配大前向表再拒绝。cohort 仍受原 saved_mass_bytes 检查，返回新总估计。这个具名数组估计不是进程 RSS 硬上限；本审查没有进行内存测量或性能比较。

Torch bridge 接受 CPU/float64 单路径，保存原输入张量以触发版本检查，返回强度和修正计数两个输出；反向把两路上游同时交给新 VJP，未使用的输出可给 None。once_differentiable 明确只支持一阶；固定 profile 不在优化参数内，也不会自动进入 state_dict，checkpoint 需额外保存配置。没有支持 GPU、批处理、二阶梯度或可训练 refractory 的声明。

## 7. 最小新增资格面板建议

1. 非平直且有可达重复重置的路径：边界全部坐标及 x0/xr/mu/sigma，强度与计数两个目标，两种差分步长。sigma 案例必须有非零 beta，才能观察 -beta*bar_beta/sigma。
2. 完全平直且 r>T：计数目标必须给出非零边界曲率项，同时 reset_margin 梯度为零；强度目标不应出现额外 beta 链。
3. 一个较细固定网格的混合目标方向检查，加两项平移不变性；固定 cutoff、节点、时间和延迟，所有扰动留在严格正权重接受域。
4. Torch 混合输出与手工 VJP、输入版本修改、二阶请求、可训练配置及预算拒绝，另做一次明确目标的优化步。

有限差分必须重新调用修正后的前向，而非旧 h 权重或较细网格的其他模型。前向精度改进、手工反向正确性和全网络训练效果是不同证据。上述是新模块的资格要求；此静态报告未宣称它们已经通过。

## 8. 本次源码身份

以下 SHA-256 在函数执行工具内根据实际取回的 UTF-8 正文计算；所用 SHA-256 实现同时通过空串和 abc 的标准向量，旧 manual 结果与冻结记录一致。Git blob 是接口直接返回值。

| 文件 | Git blob | SHA-256 |
|---|---|---|
| renewal_cusp_vjp/manual.py | 4bd02dec6f1a2969f391278fc36e798dac713a20 | 859c84a2b40285ebad908cc544fab6d2ba457b2e9b2d4a43d2e000427da2c6db |
| renewal_cusp_vjp/cohort.py | b150cebbb516217edb8374598c17eed4ad15006a | 2f7aff34f186e005ee268bcd059dc2930c2c79fbd13c822cca18be3f3e13abe9 |
| renewal_cusp_vjp/torch_bridge.py | 324624f9fa9008d19d1325001758e100b79fae2c | d63ef2e2bd2a031bb6b4b81c894d98a6a2b37d46e7a1895a3e94fd0e4f5513c7 |
| renewal_cusp_vjp/verify_extraction.py | 145227e2a470bef6c3706978d454998a333bef41 | cb3d927046fbd5300ee6d2e8838be870050f0df157b680895e1cf888f35d6acf |
| renewal_cusp_vjp/__init__.py | b95b73e4485b686b8d264d1f2726f3a32a14ce02 | 89a5272538a157ed646139b6f9526ea3c343be96e29a991e11e4567592a4b58b |
| renewal_vjp/manual.py，未修改 | dbb7d7d39af3aa2045e275a17ead54a5e3cbde30 | 7d0083e0c006f39e07b3de5ffa3cb8ab1389030de51850ccca02d52a999e5c1d |

原始来源：[冻结旧 manual.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/203ecfe8ef6db7d846639f943c28e548127fd867/research/hcsn_moving_boundary_20261218/renewal_vjp/manual.py)。前向来源：[cusp.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6c857206c3a5b08b9be8607f6676d424008d4283/research/hcsn_moving_boundary_20261218/renewal_cusp/cusp.py)，SHA-256 为 4b6977d7871fe971131c3e5e8497e6c195f4d797f2c1e19b0b0409385beb2c15。

## 9. 恢复后的 AST 和格式化身份补记

执行环境恢复后，审查者用 Python -B 独立执行 verify_extraction，仅做标准库 AST/字节检查，没有导入 Torch 或运行数值模型。旧源 SHA 仍为 7d0083...，归一化主体 AST SHA 为 cc6a17dfc15829f1df66340f806d82955cd68a9cb7d87cacb46dc742dffb3303，提取检查通过。

已独立计算当前五个核心文件的 SHA 和无位置 AST，均与 format_source_identity.json 的格式化后记录一致，详见 [static_integrity_review.json](static_integrity_review.json)。该记录绑定格式化及协议提交 99f0a760369c1c2ee6ff5f20cec59918e070008c；第 8 节仍明确保留原 6c857 源码身份。

格式化前后 AST 一致的范围，是完成 isort、UTC 别名调整、说明文字等编辑之后的纯格式化步骤；不能说所有新文件 AST 与 6c857 全部相同。受控 cohort 主体的规范化 AST 则由独立提取检查保证。

当前 protocol_v1 与 qualify.py 的静态设计包含：两路径、各 13 个参数坐标、两目标、两差分步长；16 个时间区间和 192 个空间节点上的混合方向；两个不变性；Torch 接口拒绝及一次重置 margin 的 SGD。平直无重置例要求 beta 为零、重置梯度和递归 beta 链为零，同时直接计数边界链大于 1e-6。该面板可以检测本审查指出的关键遗漏，不是全网训练资格。

runner 的通用入口尚不拒绝已存在的输出或 partial 文件，直接重复默认命令可能覆盖先前证据。此问题在首次正式执行前已报告。开发者明确采用外层原子 mkdir 创建全新 results/run_v1 目录、已有即拒绝，并用 --output 指向该目录，冻结 runner 保持不变。本次新命名空间可保护本轮证据；通用入口的重复运行防护仍是后续独立版本任务，不能把外层一次性防护误说成入口已修复。审查者没有修改 runner 或重跑正式任务；实际启动器与执行收据应一同保存。

## 10. 独立 Hopf 审阅

另见 [HOPF_THEORY_REVIEW_ZH.md](HOPF_THEORY_REVIEW_ZH.md)。对新增两状态 ODE，独立消元和多尺度推导确认了原时间下的 1/16 径向系数、沿补偿 I(κ) 分支的横截性 s/2，以及 0<x*/ell<sqrt(2)、eta>κH 时 κ 略大于 κH 一侧的稳定小周期。该证明是纯理论，不涉及跨零重置、不借用旧四状态模型结果，也不声称内生反馈 SDE 的精确闭合或网络性能优势。

# 可训练 finite joint-law NDU：固定实验合同 v1

状态：SOURCE DESIGN / actual null。本合同定义新的有限合成模型，不更改已有 PC、ordinary paid J 或历史运行。这里只准备源码；数学、训练、FD 和平台执行均由后续 root 审阅后另行启动。

## 1. 四个真实联合质量状态与十个 portfolio

状态顺序固定为 `0000, 1010, 0101, 1111`，四个位依次代表 text/audio/image/video 的二值终端质量。状态不是四个互相独立 Bernoulli 的乘积：text 与 image 配对，audio 与 video 配对。一次转移共同产生四位，因此具有明确的联合相关性。这是四状态质量模拟器，没有执行真正文本、声音、图片或视频的 encoder/decoder。

令每个状态对应 `x,y in {-1,1}`，顺序为 `(-1,-1),(1,-1),(-1,1),(1,1)`；第三特征为 `xy`。固定四个 modality kernel 的常数为

| m | a_m | b_m | c_m | sigma_m | tau_m | chi_m |
|---|---:|---:|---:|---:|---:|---:|
| text | 4 | 1 | 1 | 1 | 1 | 1 |
| audio | 1 | 4 | -1 | -1 | 1 | -1 |
| image | -2 | 1 | 2 | 1 | -1 | -1 |
| video | 1 | -2 | -2 | -1 | -1 | 1 |

同一三维参数 `theta in [-1,1]^3` 用于全部 state/rank、全部 kernel 和软初态。对当前状态 s，定义

`A_m=a_m+x_s+theta_0+sigma_m theta_1`，

`B_m=b_m+y_s+theta_1+tau_m theta_2`，

`C_m=c_m+theta_2+chi_m theta_0`，

`K_m(s,theta)_i=1/4+(A_m x_i+B_m y_i+C_m x_i y_i)/64`。

所有概率行精确归一。盒上 `|A_m|+|B_m|+|C_m|<=14`，所以 `K_m>=1/32`；任何合法 portfolio 混合也满足相同正下界。

动作集合取整个 denominator-2 simplex：全部非负整数四元组 `n` 且 `sum(n)=2`，portfolio 为 `a=n/2`。按整数 tuple 的字典序固定十个动作，不能只保留表现好的组合。其真实条件 joint law 为

`p(s,a,theta)_i=sum_m a_m K_m(s,theta)_i`。

其生成解释是先按 a 选择 modality kernel，再由该 kernel 抽取一个联合四位质量状态。portfolio 改变实际转移概率，不是附加标签。程序必须输出每个已评价 theta 的完整 `4 states × 10 portfolios × 4 probabilities`；基线与训练候选另存完整参数 Jacobian。FD 路径使用显式 probability-only 模式，不计算或读取 Jacobian；本模型的 Jacobian 不随 theta 改变，其完整固定系数已由基线来源保留。至少四个顶点 portfolio 的 law 必须不同。

例如在 theta=0、s=0000，四个顶点 law 的分子（统一分母64）依次为 `(14,18,12,20)`、`(12,14,20,18)`、`(21,11,17,15)`、`(17,21,15,11)`。这只是纸面核对向量；实际源仍必须计算和保存所有十个组合。

## 2. 固定软输入、硬终端质量与费用

参考输入标识固定，特征固定；只训练该同一输入上的软初态头：

`nu_theta(i)=1/4+(theta_0 x_i+theta_1 y_i+theta_2 x_i y_i)/32`。

全盒上 `nu>=5/32`，精确归一；其 Jacobian 为固定三个特征除以32。该定义让同一 theta 同时影响初态与所有后续生成 law。它是一个明确的有限软编码模型，不是已证明充分或忠实的真实多模态 encoder。

目标固定为 `J(theta)=nu_theta dot V_K(theta)`：这是定义内初态分布下的外层期望，不对初态随机性另套风险算子。确定 encoder 输出 z0 应对应 `V(z0)`；把随机 encoder 内化到递归 NDU 时应另定义初始 `G+` 步。本轮不改变此目标，也不把 nu 的变化称为已完成真实 encoder 或外层风险训练。

硬终端质量固定为 `Q(b)=(4 b_text+3 b_audio+2 b_image+b_video)/10`，Stop 值 `S=Q-1`，四值为 `(-1,-2/5,-3/5,0)`。后续 proposal 不得修改此读数。

portfolio 的一次 flow 费用固定为 `c_flow(a)=sum_m a_m (51+m)/1000`。固定 `h=1/2,r=-2 c_flow(a)`，所以 `h r=-c_flow(a)`。固定 `rho=1,lambda=0,beta=1/4`，flow 值算子为 `(G+_p(v)-c_flow(a))/(3/2)`。

rank 为剩余 reset 次数 `k=0,1,2`。reset 只在 k>0 合法，目的地依状态固定为 `D=(2,3,0,0)`，费用固定 `1/25`；reset 值为其自身 lower-rank 值减费用，没有 flow 折扣。Stop 在所有状态/rank 合法，flow 保持 rank。每次转移只使用当前 state、rank、固定策略动作和新联合抽样；没有未来信息进入策略。

## 3. 值盒、导数和数值误差

取 `M_k=1+k/25`。Stop、flow 和 reset 将 `[-M_k,0]` 映回合法分层盒。同层 flow 的 sup-norm 收缩常数为 `gamma=2/3`。有限秩控制和每个固定策略各有唯一值。

`beta M_2=27/100<1`，因此本训练模型的 G+ 最优权重始终为正，统一 `q_i>=73/3200`。训练域内可用完整支持的等价 G+ 公式，不依赖未经验证的数值 support mask。另一独立负控制专门覆盖 q=0 的裁剪分支，不能将本训练域的完整支持性质外推到它。

固定策略先得到有理外包值区间。由这些区间对均值、方差、sqrt、q 与 law 梯度传播区间，构造真实 A/B 的包络；保存近似矩阵由区间中点取 dyadic 表示。保存近似系统使用 Fraction 消元，分别计算 forward W 和反向 z。二者针对同一保存线性系统的梯度应精确相同。

真实梯度误差使用已审 `NUMERICAL_GRADIENT_BOUND_ZH.md` 的矩阵误差与精确残差界，而不是单凭消元残差小。N 与 nu 在本模型中精确，最终 Fraction 求和无浮点舍入；A/B 到真实值的误差仍必须保留。范数需要 sqrt 时允许用有效的行1范数上界，不能漏维数因子。

预定 sqrt/值网格精度为72 bit，值区间停止宽度 `2^-48`；每层至多192 sweeps。数学执行阶段有240秒协作工作 guard。所有成功与失败条件及计数必须在输出中保留。正式外层硬资源约束另由审阅后的载体提供。

## 4. 两类策略资格与独立 FD

首先对全部十个 flow portfolio、Stop 和合法 reset 求解旧参数 theta=0 的有限控制问题。由全部选项下界选择确定性表策略，再用该策略自己的 lower-rank 值单独求值。这是主训练基线，不把控制最优值近似直接当作部署值。

另设一个固定 coverage 策略，专门检验跨 rank reset 导数：rank0 的前三状态分别用 text 顶点、audio 顶点、text/audio 各半，第四状态 Stop；rank1/2 的 state0 reset 到 lower state2，state1 用 audio 顶点，state2 用 text/audio 各半，state3 Stop。它保留真实 lower-rank flow 的参数依赖，不能因 reset 直接落到常值 Stop 而让漏 reset 的错误实现无从检验。该策略只用于导数资格，不悄悄替换主训练基线。

两个策略都在 theta=0 上保存完整 A/B/R、forward W、adjoint z、精确残差和真实梯度误差界。独立 FD 分支不调用 Jacobian/adjoint，只对同一固定策略在各参数 `±2^-8` 与 `±2^-10` 重新求值；完整有限差商区间与伴随梯度进行预定 `2^-20` 绝对容差对照。没有三阶导数界时，该对照是有限步长诊断，不是把 FD 当成精确导数。

必须保存两个错误方向：漏掉 reset 下传 R，以及把风险 law 梯度 g 替换为普通期望的 v。以真实梯度误差区间判别这些保存向量是否已被排除，不只报告它们与近似梯度不同。共同 law 基线加 `7/13` 后的参数链式贡献必须精确不变。

## 5. 真实同目标候选与接受门

从主基线固定策略的梯度近似生成正向与反向 proposal：以 `1/(2 max(1,||ghat||_infinity))` 缩放，先投影到参数盒，再按明确的 `floor(x*2^20+1/2)/2^20` 规则量化；保存实际 delta。另保留零更新作为 HOLD 对照。

所有候选都使用同一旧 theta=0、同一参考输入、同一质量读数与费表。分别计算：

1. 保持原部署策略的候选值区间，与原部署值上界比较；
2. 候选参数下重新做完整十动作控制选择，并用候选策略自己的 lower value 求值；
3. 若要声称最优控制值严格提高，候选策略下界必须超过同一个旧控制最优值上界。

每个门均为严格 `L_new>U_old` 才 ACCEPT，否则 HOLD。反向 proposal 的结果不会因不好看而删除；重选控制策略的门也不能覆盖掉固定策略门的失败。暂不宣称一个已知全局 L；smooth-step 下界保持 null，实际严格改善只由有效值区间决定。

另用同一候选固定策略的已保存各状态值，直接计算保持旧初态分布的 `J_held=nu_old dot V_new`，仍与共同旧部署基线比较。用有符号 `delta_nu dot V_new` 区间分解初态重分配贡献，保留恒等式 `J_new-J_old=(J_held-J_old)+delta_nu dot V_new`。有符号区间按正负权重选择端点，不把负贡献截成0；分解包络允许比直接总增益区间宽。该诊断不新增求解或 FD，不改变任何主接受门，也不要求 ACCEPT。nu 是模型定义内的合成初态参数化，真实 encoder 的抽象一致性尚未证明。

## 6. q=0 但 law logit 梯度非零

保留独立固定点例 `h=1,beta=20,v=(-1,0),p=(1/2,1/2)`。真实 `q=(1,0)`，`t^2=399`，高值 logit 的导数为 `1/(2 sqrt(399))>0`。保存 q、原 law 系数、softmax Jacobian 和完整链式结果；错误的“按 q 删除高值 logit 梯度”给0，应被严格正区间排除。

如做该点的 FD，使用明确的概率切向路径 `p(e)=(1/2-e/4,1/2+e/4)`，它在0的导数与高值 logit 方向相同；不能把该有限路径冒称为整个 softmax 曲线。

## 7. 明确未完成的目标

本实验训练三个共享有理参数和一个有限概率软编码头；控制策略是完整有限表，不是 neural actor。它不证明真实输入的 encoder 充分性、学习到的 world law 为真、文字/声音/图片/视频解码质量改善，也不证明非凸 theta 空间的全局最优。它要验证的是实际 portfolio→joint law、共享参数跨 rank 的正确敏感度，以及同一固定 NDU 目标下可审计的训练更新。

# Anchored feedback：数学与后继方法边界

## 共享链和值锚

固定theta_bar与一次捕获的reference s_bar，o_tilde(theta)=o_hard(theta_bar)+s(theta)-s_bar有Do_tilde=Ds。共享J(theta,T_theta(h0(theta),a,o_tilde(theta)))的微分保留直接J_theta，以及J_h[T_theta+T_h Dh0+T_o Ds]全部项。新源码没有detach当前soft；只detach被减的reference。文本分支保持实际常量。此为声明的连续代理，实际F32/hard codec映射不因此取得相同数学导数。

合成共享例J=9theta²/2−3theta/8，在theta=1/4的导数15/8；冻结反馈控制为1，零耦合为1/2。两次FD只forward、步长1/256、同一固定reference，结果不是从autograd答案填入。当前quality_graph每次调用内部捕获reference，真实图FD若后续加入必须显式复用同一reference；不可直接重跑两次quality_graph后把不同函数的差分当验证。当前14请求没有这一错误。

Q_tilde=Q_hard(theta_bar)+J(theta)-J(theta_bar)只作值锚，代码常数是Q_hard的F64表示。原signed RHS与接受门仍须精确有理数。48独特方向不等于96实际质量位置，fine64与文本等式必须完整真实验收。

## 量化界

z=round(s),e=z-s，Q=1-||z-y||²/(nL²)，Qsoft=1-||s-y||²/(nL²)，则
Q-Qsoft=[-2<z-y,e>+||e||²]/(nL²)。
|e_j|≤1/2且没有额外clipping破坏前提时，
|Q-Qsoft|≤Σ|z-y|/(nL²)+1/(4L²)
≤sqrt(1-Q)/L+1/(4L²)。
作者符号及常数正确。这是同raw样本量化界，不含网络曲率或Torch reduction。每bin实数反馈误差image/video≤1/255、audio≤1/65536，锚定差的粗界翻倍；仍不含F32/F64表示误差或后续敏感度。因此不能据此预推实际κ、filter或R残差会改善。

## 原theta0总半径

d²是完整F32词相对原theta0的exact squared norm。令n为n²≥2^20 d²的最小非负整数，rho=(127-n)/1024。n≥127只是这条保守规则无正名义半径，非不可行性定理。

先mask四保护块，再以h_j=min(1,4-|theta_bar_j|)和B=hg/sigma满足sigma≥||g||∞、sigma²rho²≥||hg||²。则||B||2≤rho、|B_j|≤h_j；保存系数的精确L1≤1给||Bc||2≤rho。三lambda≤1使到原theta0距离≤d+rho≤127/1024。box投影相对box内theta0非扩张，不允许把半径中心换成theta_bar。

若逐坐标形成误差≤2^-40、投影后F32 RNE误差≤2^-23，则sqrt(827123)<1024，额外距离
<1024(2^-40+2^-23)=2^-30+2^-13<2^-10，
故实际总距离<1/8。作者常数留有裕量；真实F32 edit²≤1/64仍是最终独立门。

### 后继有限sigma范围不可机械沿用

当0≤n≤126，rho≥2^-10。有限F32梯度|g_j|<2^128且P<2^20，所以||hg||/rho<2^148；2^148是这一闭域可用的预定sigma上界。非零有限F32梯度下界2^-149，因而可固定[-149,148]或先给更紧实际域证明。旧扫描止于142不能无条件沿用更小rho。此建议没有改当前功能合同或任何旧菜单。

充分的2^-40形成误差条件也需要新driver逐字实现：dyadic basis构造精确、represented系数exactL1≤1、48项固定F64非融合mul/add、无autocast/额外运算替换。|B_j|≤1使每坐标绝对项和≤1；保守gamma_100加有限subnormal绝对项、最后theta加法误差远小于2^-40。该条件证明不是当前graph已实现direction构造的证据。mask、fresh48norm及全2304 G^TB仍须新算，旧A不能只换RHS。

## Hamilton与公开信息

作者新cell条件正确：固定floors k_j≤Np_j<k_j+1及winner/nonwinner比较N(p_i-p_j)≥k_i-k_j；tie规则优先j时必须改严格大于。原五动作allocator的quota N=16-5=11，最终每合法动作加1，不能把legacy16名称直接当N=16。实际p须为原F32词的精确legal归一化。只有全catalog实际分配、机会核和STOP拓扑都相同，才推出legacy物理叶概率不变；public分区的NDU效应另验。一个端点留cell不能证明整条射线留cell。

public_skeleton硬要求7个child组，仅适用具体已验证锚点。锚点alias相等不保证各physical分支的off-anchor代理保留公共信息约束。作为提案器可明确这一限制，但要称合法public-policy导数，需额外证明方向保持类等式或重新建立共享约束。实际端点必须完整重建root/child分区，不按便利拆分alias。

当前有限功能请求没有静态阻断。完整实际锚点工厂、8档案/有理质量、fresh48native、2304Gram、solver/cleanup、三checkpoint及96κ闭环仍需新冻结和ROOT唯一执行。没有thetaF不启动双目标臂。负实验不被提升为无解证明，新链存在也不预填改善。

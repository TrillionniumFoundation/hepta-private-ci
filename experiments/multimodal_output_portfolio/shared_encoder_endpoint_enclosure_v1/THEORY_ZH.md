# shared_encoder_joint_v1 全端点的实数值包围与增益门

状态：SOURCE_ONLY。本文和本包程序均未执行新的区间数值入口。原模型前向、反向、训练、控制求解与有限差分结果保持原身份。

## 1. 实际菜单与所包围的对象

输入是已保存的 `ndu.shared-encoder.actual.v1` 完整 RESULT（573706 B，SHA256 `2c7597edf3efe688639c9870dfd25f20b24d5032cb1e8aef7da08fd9f487bce2`），及其完整 collection index（132313 B，SHA256 `681fe6854805c96e291e50cfa05f1c5b4572e1e98dc9b643f9a46043f40a2b40`）。源码父是 `18d37de13bcca35c45d7986def90b80283c7268d`；逐成员身份在本包 authority/SHARED_SOURCE_MEMBERS.json。

实际 RESULT 有两个 seed：34101、34102。每个 seed 有一个共同 initial checkpoint 和四个 final checkpoint，四臂顺序固定为 joint、z_path_only、alpha_path_only、omitted_denominator。每个 checkpoint 对四个固定公开 context 保存各一次端点评估：public_0/public_1 为 train，public_2/public_3 为 eval。因此本菜单有 10 个参数快照、40 个不同的已保存 context 端点及 200 个已保存根中心。共同 initial 不伪造为四次独立前向。

选择菜单只依据原数据结构、阶段和固定枚举；不检查增益符号后删选。恰取 40 solves、40 partials、10 权重 manifest、10 个 80-word 参数文件及原 RESULT，合计 101 个原 output 文件、12235798 B；原 PUBLIC_INPUT 另读。完整 334-row collection index 一并冻结，未选择的中间训练/FD文件不冒称本次重新审阅范围。

每个端点把保存的 binary64 `q,z,alpha` 精确解释为其 dyadic 实数。其他公开数值（dt、rho、lambda、beta、price、length、targets）同样按原保存 binary64 精确解释。law 使用声明整数权重的精确概率 `w_e/20`；原程序的 `probability_f64` 仍保存为有限精度观察。它既不是 full20 的 `w/16`，也不是把八个独立 rounded 概率视为无归一化的新 law。

本次不重算神经网络。所包围的是保存的输出状态和质量参数上的实数控制目标，不是实数 tanh/sigmoid 网络从参数 theta 到状态的舍入误差包围。参数文件、原 RESULT 行、solve、partial 的全文和内容绑定保证所用端点来自同一保存前向；单独的 forward 标签不承担来源认证。

PUBLIC_INPUT 的事件标签为 D0..D3,L0..L3；原 Profile.binding 的标签为 D1..D4,L1..L4。两者数组位置一一对应，位置映射固定为 0..7，不更换或重排 law。根记录顺序明确为 late_0、late_1、late_2、late_3、outer。

## 2. 原固定目标逐式定义

令 q=(x,y_0,y_1,y_2,y_3)，各块为四维，固定可行域为

\[
 Q=\{x\ge0,\ y_j\ge0:\ \mathbf1^Tx+\mathbf1^Ty_j\le1,
       \quad j=0,1,2,3\}.
\]

z 是绝对初态，不暗中从剩余预算扣除；这是原合成剩余预算目标的口径，不表示真实初始化免费。保存点必须精确 dyadic 可行；近似可行、负微量或浮点和接近 1 都不能代替该门。

固定 L_i=3/2，令

\[
 C_i(s)=\frac{1-e^{-\alpha_i s}}{1-e^{-\alpha_i L_i}},\qquad
 H(v)=av+b\log\cosh v,
 \quad a=1+\Delta\rho,\ b=\Delta\lambda.
\]

这里 \(\Delta>0,\rho>\lambda\ge0,\beta\ge0\)。参数已按原公开 context 绑定，不能为了本次增益更改价格、时钟、目标、law 或质量参数。

四个 deadline 值及四个 late 节点为

\[
 D_j=-\sum_i(C_i(z_i+x_i)-T^D_{ji})^2,
 \quad R_j=-\sum_i(C_i(z_i+x_i+y_{ji})-T^L_{ji})^2
              -\sum_i\pi_i y_{ji},\quad L_j=H^{-1}(R_j).
\]

有序八事件向量为 \(Y=(D_0,\ldots,D_3,L_0,\ldots,L_3)\)，

\[
 m=\sum_ep_eY_e,\quad
 W=\sum_{e<f}p_ep_f(Y_e-Y_f)^2,
 \quad S=\sqrt{1+W/\Delta},
 \quad R=m-\beta\Delta(S-1)-\sum_i\pi_i x_i,
 \quad f(q;z,\alpha)=H^{-1}(R).
\]

在精确归一化 law 下，成对差式恰等于完整方差，不是只取八事件的对角项。所有价格费用均只在所属 stage 的 RHS 扣除一次；费用不是临时追加的输出惩罚。原代码 `hypot`/有理化风险写法和以上表达式在实数上等价，具体 binary64 算序的误差不被忽略。

## 3. 固定状态下全可行域凹性

本菜单逐项检查 \(0\le z_i\le1/2\)、\(\alpha_i>0\)、\(\alpha_iL_i\le5/8\)、\(T\in[0,1]\)、非负价格。因此 Q 上所有输入状态在 [0,L]。写 C'=alpha exp(-alpha s)/(1-exp(-alpha L))，C''=-alpha C'，则

\[
 \frac{d^2}{ds^2}[-(C-T)^2]
 =-2C'[C'-\alpha(C-T)],
 \quad C'-\alpha(C-T)
 =\frac{\alpha(2e^{-\alpha s}-1)}{1-e^{-\alpha L}}+\alpha T>0.
\]

最后一步由 \(\alpha s\le5/8<\log2\)。这个严格不等式不依赖浮点 log：对 k>=2 有 k!>=2*3^(k-2)，从而

\[
 e^{5/8}\le1+\frac58+
       \frac{(5/8)^2}{2(1-(5/8)/3)}
       =\frac{569}{304}<\frac{15}{8}<2.
\]

质量目标对状态凹。H'>=a-b=1+Delta(rho-lambda)>0，H''>=0，故其逆递增且凹。固定线性费用不破坏凹性。

风险函数 \(F(Y)=m-\beta\Delta(\sqrt{1+W/\Delta}-1)\) 为凹函数。其边际为

\[
 F_{Y_e}=p_e\left[1-\frac{\beta(Y_e-m)}{S}\right].
\]

完整方差满足 \(W\ge p_e(Y_e-m)^2/(1-p_e)\)，所以对所有 Y，

\[
 |(Y_e-m)/S|\le\sqrt{\Delta(1-p_e)/p_e}.
\]

本四个 profile 中 p_e>=1/20、Delta<=1/2、beta<=1/4，故
\(\beta^2\Delta(1-p_e)/p_e\le19/32<16/25\)，边际严格大于 p_e/5。区间程序同时用各实际 profile 的区间 margins 检查该条件；解析粗界不替代实际输入绑定。

由坐标递增的凹函数与各凹原子合成，整个 f 在固定 z、alpha、公开 profile 下对 Q 凹且连续可微。Q 非空紧凸，最优值存在。这里不需要强凹性常数，不借用其他问题的 mu；不同端点有不同 z、alpha，但每个端点各自在同一个物理预算集合 Q 上成立。

## 4. P160 包围与保存根中心

本包逐字继承 `0e6e54be84514b7046a73884140ed557b58ab2e7` 的四个 runtime core：enclosure/__init__.py、arithmetic.py、transcendental.py、model.py。旧 constants.py、旧 M0–M3 输入、旧 13 组辅助数值入口均不进入新 runner。model.py 原本按任意八个正整数权重除以其和计算概率；新 binder 额外限定本实验的完整 w/20。

所有区间端点是整数乘 2^(-160)。加减精确，乘法四角后 floor/ceil，除法先统一分母正号再四角向外整除；分母跨零拒绝。平方含零时下端取 0；平方根以整数 isqrt 和严格比较获得向外上下端。

指数按原 exp32 方案把 |x| 减半至 <=1/4，正项 Taylor 多项式加几何尾界，再平方返回原尺度；负指数取正数倒数。log1p64 用 atanh 展开，r=x/(2+x)<=1/3，保留原奇次尾界。logcosh 与 tanh 只在已证明非正的根域使用。基础证明和准确源码完整保留，不以有限样本代替尾项证明。

给定保存的根中心 v0、区间 RHS [rL,rU]，计算
\(E=H(v_0)-[r_L,r_U]\)，令 \(c_0=a-b>0\)。均值定理给

\[
 |v^*-v_0|\le \max(|E_L|,|E_U|)/c_0.
\]

对真实非正 RHS，真实根也非正，可与 (-infinity,0] 相交。H' 在根包围上再用原区间 tanh 计算，并与已证明的 [c0,a] 相交。没有新的 Newton、二分或控制求解；200 次保存根的区间重新评价是本次新的数值工作，必须独立计数。

每个根取值和全部下游方差、风险、梯度均使用区间传播。即使同一量多次出现导致依赖膨胀，结果仍是包含关系；不能把重复出现误当独立概率或相互抵销后缩窄。原 saved binary64 偏导在新实数区间外可能是真实舍入偏差，必须保存 strict_membership=false，不能把有限精度原观察硬塞进区间。用作中心的五个保存根值本来就在中心加减半径的区间内，其 membership 不是独立精度检验；真正的包含保证来自残差区间、正斜率下界和均值定理。

## 5. 完整梯度与全域 support gap

令 t_e=F_{Y_e}，h_o=H'(f)，h_j=H'(L_j)。质量状态偏导为 U'=2C'(T-C)。则

\[
 g_{z_i}=\frac{\sum_jt_jU'^D_{ji}+
                     \sum_j(t_{j+4}/h_j)U'^L_{ji}}{h_o},
 \quad g_{x_i}=g_{z_i}-\pi_i/h_o,
 \quad g_{y_{ji}}=\frac{t_{j+4}}{h_oh_j}(U'^L_{ji}-\pi_i).
\]

alpha 偏导保留分母的导数：
\(C_\alpha=sC'/\alpha-L e^{-\alpha L}C/(1-e^{-\alpha L})\)。它不是 omitted_denominator 臂的替代公式。新 core 返回 20 个 q、4 个 z、4 个 alpha 区间；40 点共 1120 个偏导区间。全部服务于保存点的严格审计，不触发网络反向。

对任意 g，固定 S0=sum x 后，early 最大贡献 S0 max_i gx_i，四个 late 最大贡献 (1-S0)sum_j max(0,max_i gy_ji)。再在 S0∈[0,1] 取最大，得到

\[
 h_Q(g)=\max\{\max_i g_{x_i},\ \sum_j\max(0,\max_i g_{y_{ji}})\}.
\]

第二项含 0，故包含零策略。对真正可行的 q，凹性给
\(0\le V^*-f(q)\le\Gamma(q)=h_Q(\nabla f(q))-\nabla f(q)^Tq\)。
若 gL<=gradient<=gU 且 q>=0，则

\[
 \Gamma(q)\le h_Q(g_U)-g_L^Tq=:\Gamma^+.
\]

原 core 对 support 与 dot 做区间运算，其 upper 即上述安全上界；与 [0,infinity) 的相交只利用已证非负性。若上端竟为负，必须拒绝空交，不把它改写为零通过。新输出同时保存全部梯度端点、q 和 support gap 区间，允许独立重建。

## 6. 三种不同的结论

对旧点和新点，真实保存策略值分别在 [Lold,Uold]、[Lnew,Unew]。

1. **保存策略值改善**仅在 Lnew>Uold 时严格成立。完整差值包围为 [Lnew-Uold,Unew-Lold]。
2. **各端点重新优化后的目标改善**：Vold*<=Uold+GammaOld+，Vnew*>=Lnew。因此充分条件是 Lnew>Uold+GammaOld+。不能只比较两个保存值，就声称两个最优值的次序。
3. 如两端都有 gap 上界，完整最优值差包围为 [Lnew-Uold-GammaOld+, Unew+GammaNew+-Lold]。下端>0 为严格正，上端<0 为严格负，其余是不确定；不因不确定而重算、换精度、换样本或调阈值。

缺乏 old gap 的反例：旧目标在 Q=[0,1] 上 f_old(q)=q，保存 qold=0；新目标恒为 1/2。新保存值更高，但新最优值 1/2 低于旧最优值 1。GammaOld=1 恰阻止错误接纳。

每个 seed 的五种状态有全部十个 unordered pair，按固定 state_order 中 old 较早/new 较晚统一方向。四 context 共 80 个比较；每个 train/eval 的两个 context 作精确等权平均，再给 40 个 split 比较。两类差包围都输出，增益门不会筛去负值或重叠。

split 的优化目标是同一 split 的两个公开 context 可分别选 Q 内控制的平均最优值。mean Gamma+ 给它的上界。它也能上界更受限的共享策略族，但不能据此宣布共享神经参数全局最优；若宣称族内非负 regret，保存点还须在该同一策略族中。没有 heldout 选择、调参或后验挑最佳臂。

## 7. 同参数、跨参数与原负排名

两个 seed 各自四臂 step0 的 parameters_before 必须逐 binary64 word 对到共同 initial 80-word 文件；步 0 的 label 相同不够。每臂最后参数也逐 word 对到其真实 final 文件。原 manifest 的参数形状、seed、arm、完成步数、PUBLIC_INPUT pin 全部连接。

原训练中后续步骤在不同 theta 上，final 也不在同一点。endpoint 值排序可比较，但不是“同一点上正确方向被错误方向击败”的方向对照，更不能由四步终点排名识别因果机制。原步长、clip factor、梯度与步长尺度分析原件保持；不借本次审计改 LR 或更新规则。原两个 seed 中 omitted_denominator 优于 joint 的 binary64 观察完整保留，严谨区间门只报告支持、反驳或无法分辨该保存观察，不能删除它。

## 8. 实现和失败范围

新入口只用 stdlib，根目录独占 create-only。40 cases 按冻结顺序各至多调用一次原 evaluate_saved。原 Work 的 2,000,000 显式 checkpoint 全局共用，P160/4096-bit 上限不改；这不是机器指令数。每个 case 在数值调用前先持久写 attempt，调用返回或异常后写独立 result，保存当时 Work、已完成端点、原 first_error 和 late cleanup errors。

若 evaluate_saved 中途异常，原函数的局部 root_records 没有返回，不能承诺其部分内容已持久化；attempt、全局 Work、输入原件和原异常仍保存。任何 source/input/runtime 变化、数值域失败、预算失败停止后继科学调用。最终只读回核尽量逐件完成，失败前缀原样保留；不能在失败后启动第二轮或缩小菜单。

成功也不要求某个增益为正、不要求原 F64 落入严格实数区间、不要求所有 support gap 达旧观测阈值 1e-8。成功条件是全固定菜单、来源、域、完整区间与输出闭合。浮点观察精度与实数数学包围分别记录。

## 9. 校准与真实质量边界

这四臂训练改变 z 和 alpha，原目标是固定公开合成 law/目标/费用下的质量曲线模型。即使本次证明其值严格上升，也不自动证明真实生成器、真实终端评分或现实 rollout 改善。若 z/alpha 只是报告头，真实输出 Y 不变，则真实目标对报告参数的梯度为零；抬高报告的合成质量可构成 reward hacking。需要独立的生成器行为、初态和资源成本、外部评价/校准关系，才能将此证据外推至真实任务。

本包不借 full20 的四点 interval oracle，不使用其 mu，也不借共享网络模型的全局最优结论。源程序使用相同通用 core，但 law、端点和菜单均是新的固定身份。

## 10. 来源与同行范围

主要来源是本包保留的固定源码全文：shared `model.py`、`profile.py`、`common.py`、`alpha_binding.py`、`alpha_state_vjp.py`、`joint_training/{data,network,run,training,model_io}.py`；P160 `arithmetic.py`、`transcendental.py`、`model.py` 和原 PROOF.md。逐件 bytes/SHA 和新旧运行域区分在 SOURCE_PARENT_JOINS.json。

同行 initial_actual_peer 仅作纯符号窄核：确认全域边际、质量曲率、固定费用/递增凹逆的接合、support 公式及真可行前提下的 Gamma/增益门。该意见没有读取本次实现、没有数值运行，不提升为整个程序资格。

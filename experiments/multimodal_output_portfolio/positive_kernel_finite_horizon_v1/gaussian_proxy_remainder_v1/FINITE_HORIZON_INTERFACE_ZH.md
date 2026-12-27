# 有限时域接线：误差层级、递归条件与源码合同

## 1. 局部比较的对象先固定

本片先比较同一个 continuation u、物理 law、同一个固定 m 维因子 Σ 及控制域上的实数 score。记：
- S_D：完整 Gaussian 均值减径向 moment 风险；
- S_E：同 law 的完整 entropic score；
- S_P：固定域的正漂移 inf–sup；
- S_{P,Δ,soft}：可选的固定网格和算法平滑版本。

D–E 有真实的一阶风险模型差；P–D 有独立二阶桥。二者合成得到

\[
 |S_P-S_E|
 \le hM_{\tau,\nu}(R)
  +h^2(K_D+K_E+K_{\rm bridge}).
\tag{I1}
\]

这里 K_D、K_E、K_bridge 是前两稿已经证明的具体多项式常数。对网格/soft 版本再加
\[
 h\max\{\epsilon_{\rm support},\,2L\delta_a\}
 +\epsilon_{\rm soft},
\tag{I2}
\]
其中 ε_support 是 β 网格相对球线性支持函数、在全部所需 Z_h−α 上的统一不足；一个充分取值为 δ_b(R+R_A)。它不是自动为0，也不是没有证据的“网格很密”。标量含两端点时可独立证 ε_support=0。

若方法的定义本来就是固定网格或固定 soft 映射，相对该方法本身不应重复加入其 hard/continuous 近似项。必须在每份证书写清参照和实现；(I1) 不能让不同模型偷偷共用名字。

## 2. 外层反解只乘一次；后置费用系数1

固定相同 ρ、κ≥0，
\[
 F_h(y)=y+h(\rho y+\kappa y^3),\quad
 T_P=F_h^{-1}(S_P)-c_P,\quad
 T_E=F_h^{-1}(S_E)-c_E.
\]
若 ρ≥ρ_min≥0，令 ℓ=(1+hρ_min)^{-1}。因为 F_h'≥1+hρ_min，
\[
 |T_P-T_E|\le
 \ell\,|S_P-S_E|+|c_P-c_E|.
\tag{I3}
\]
共同后置费精确抵消；不同费用不能乘 ℓ，也不能先移入 F_h^{-1}。

真实求根残差以 score 单位写为 |F_h(ŷ)−Ŝ|≤ε_root。如果两边都数值反解，取两残差之和。积分/算法 payoff 的误差也先在 score 层汇总。因此最终允许传给有限时域传播器的单动作 ε 是

\[
 \epsilon_a=
 \ell[
    \delta_{\rm risk,score}
   +\delta_{\rm bridge,score}
   +\delta_{\rm grid/soft,score}
   +\epsilon_{\rm integration,score}
   +\epsilon_{\rm root,score}]
 +\epsilon_{\rm postfee}.
\tag{I4}
\]

这是层级规则，不是说所有运行已给出真实误差证书。对整体 F64 计算图，积分/根残差/费用字的实数解释与舍入误差必须各自明确。

### 与已冻结 action_error 的精确字段映射

本片新 proxy_constants.py 只形成 pre-root score 字典；它不导入、不调用旧模块。其 action_error_arguments 返回下列嵌套 kwargs，供后续明确使用已有函数：

| 原 action_error 字段 | 本片提供的量 |
|---|---|
| integral_error | 对比所需的两侧完整积分 score 误差之和 |
| payoff_error | h M_{τ,ν}(R)+h²(K_D+K_E+K_bridge) |
| game_error | h max{ε_support,2Lδ_a}+ε_soft |
| true_root_residual | 一侧或两侧真实 F 残差之和 |
| post_fee_error | 后置费差的绝对上界 |
| h、rho_lower | 同一个实际节点的 h、ρ_min |

该调用内部会乘 ℓ；本片输出不得先乘一次 ℓ 再填入 payoff_error。反过来，若已有证书明确标为 value 层误差，就直接用于 Action.epsilon，不能再通过 action_error。新 helper 只接受标记 pre-root-score 的本片预算，且返回 inverse_conversion_performed=false；它没有计算模型期望、求根或 policy。

表中不包含改变 rho/kappa、改变物理 law、改变输入/头、换因子控制问题的误差。如果这些不相同，应另证完整扰动项，不能把它们归入免费的共同项。

## 3. 有限时域可以使用的严格路径

一个有效的参照是固定正核 T_P（或已声明的固定网格版本）。它对全部有界 continuation 单调、sup-norm ℓ-Lipschitz，故能使用已冻结有限时域界。对每一时刻/状态/动作，近似 action table 若在同一个已保存或固定的平滑 critic U_{t+1} 上计算 entropic proxy，则 (I4) 可以认证该表相对 T_P U_{t+1} 的 ε。

这里的微分包络只需覆盖**这些被查询的 U_{t+1}**，不必把最优值 V* 未经证明称作 C_b⁴。后续 V* 与策略值的误差传播依赖 T_P 对任意有界函数的单调/Lipschitz 性；其策略核、状态覆盖、选择缺口及费用仍须满足原有限问题合同。连续 Gaussian 问题也不能仅凭有限采样点直接喂成已经闭合的有限状态表。

若希望进一步宣称对原径向连续 Hamiltonian 的经典解一致、或把每一步真实递归值本身代入上述 Taylor 式，则还需统一的 C_b⁴、导数常数、控制域覆盖及可积性证明。终端光滑不自动保证经过以下操作后仍满足同一包络：

- 动作 max 可能产生折点；
- 非线性 F_h^{-1} 不保持仿射；
- inf–sup 的活跃控制切换可能不光滑；
- 退化 Σ 不会在所有方向上平滑；
- 即使非退化 Gaussian 在正步长平滑了函数，导数常数也可能随 h↓0 增长。

所以“仿射终端 + 若干次反解/选择”不是可用的仿射递归闭包。共享神经网络、硬 codec 或仅局部 VJP/FD 通过都没有提供这里所需的全域导数与积分证书。

原 S_D 一般不单调。若最终评价仍坚持使用它，不能把 T_P 的正核传播定理无条件转移过去；需要另证该 direct 递归的稳定性，或明确把新正核问题作为参照，并逐项记录模型差异。

## 4. 总时域量级，不夸大细分收益

若 h 统一、N h≤T，所有状态/动作的常数有共同上界，且传播系数≤1，则通常双侧策略损失中，本片代理误差的保守新增项不超过
\[
 2T M_{\tau,\nu}(R)
 +2T h(K_D+K_E+K_{\rm bridge})
\]
再加真实网格/soft/积分/根/费用误差的传播和。更精确时使用既有 Λ_{0t} 而非这个粗上界；直接同表选择界仍可去掉初始 r_0，未来残差保留。

第一项通常不会随着 h 变小消失。校准 τ=1/(2ν) 后它可受 ν min(R²,2R⁴/3) 控制，但“小 R”必须由真实函数包络证明。控制盒/导数随着 h 变化时，应把其真实 h 依赖代入，不能仍称全局 O(h)。

对新增 Stop 动作，若它不依赖 continuation，则未来灵敏度是0；本片 Gaussian score 界只用于真正调用该核的动作。已支付的 critic/查询费不能因最后选 Stop 而退还。若不同方法实际操作/硬件费不同，其差按真正支付层级计入，不将规范价格等同于已标定的时间费用。

## 5. 一个手算常数实例，不新增数值运行

取标量 u(x)=1/2+(1/4)sin x+(1/8)cos(2x)，d=m=1、M_0=7/8，其保守导数包络为
\[
 M_1=\tfrac12,\ M_2=\tfrac34,\ M_3=\tfrac54,\ M_4=\tfrac94,
 \quad B=0,\ s=v=1,\ \nu=\tfrac15,\ \tau=\tfrac52,\ L=\tfrac4{25}.
\]
R=1/2，取固定 A=[−1/2,1/2]。由公式直接有
\[
 K_Q=\tfrac9{32},\quad K_Z=\tfrac58,\quad K_D=\tfrac{61}{160},
 \quad K_{\rm bridge}=\tfrac6{625}.
\]
entropic 导数系数为
\[
 d_1=\tfrac15,\quad d_2=\tfrac{17}{50},\quad
 d_3=\tfrac{86}{125},\quad d_4=\tfrac{4109}{2500},
\]
所以 a_1=17/100、a_2=4109/10000，
\[
 K_E=\tfrac{2199}{4000},\quad
 K_D+K_E=\tfrac{931}{1000},\quad
 K_D+K_E+K_{\rm bridge}=\tfrac{4703}{5000}.
\]
校准主项统一包络≤1/120，因此完整连续域的
\[
 |S_P-S_E|\le \frac h{120}+\frac{4703}{5000}h^2.
\tag{I5}
\]
这只是有理代数代入的可复核例子，常数并不声称紧，未运行 helper、积分、root 或新 qualification。它与已实际标量 hard/soft 一致性实验不是同一个误差问题；不得用其数值误差取代 (I5) 的理论来源。

## 6. 完整性与执行状态

SOURCE_ONLY_PROTOCOL.json 将本片固定为证明、源码、AST/compile-only 准备。proxy_constants.py 的分数常数构造器没有执行，未建立新的数值资格通过结论。它只检查输入表示及若干代数充分门；实际函数、导数包络、Gaussian law、控制覆盖和积分/费用来源仍标为未认证。

新文件位于独立目录；旧 peer 稿、Gaussian 八案、正漂移 scalar actual 和有限时域九案目录保持原字。所有来源 pins、完整阅读范围及实际静态命令在本片独立索引内。没有新增目标读取、媒体/encoder、模型、远端作业或 Git 写入。


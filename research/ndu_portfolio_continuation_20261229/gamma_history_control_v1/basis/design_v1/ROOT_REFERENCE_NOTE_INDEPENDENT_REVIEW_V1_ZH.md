# ROOT 两观测 Gamma 精确参考短文：独立数学窄审

状态：PASS_WITH_STATED_DEPTH_TWO_SCOPE；0数值求值、候选、reference、fixture、AST、import、模型、测试、provider 或 ref 写入。
审阅原文：3f22adcb56e1ac50eaf72f50adc98d68e2ac9f95，5,789 B /79 L，SHA256 8c5b9bba10755d7b3b621b85395a8e6dfa950b78181ff311fae9986aee03e228；全文直接读回并核身份。
交叉原源：086e29f9f2e8e348a93a7fe2db5ec6f400f7d085 的 initial/predict/observe/固定权重；权重原件 ce4905ff9c57903e49d0b5f3189cba054efd65b2，477 B，SHA e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b。

## 已独立核实的推导

1. 原物理速率密度4*r*exp(-2*r)，每tick速率R=r/8的密度是256*R*exp(-16*R)；文稿的Gamma(2,16)是tick单位，不是更改原每秒先验。
2. 列向量S将phase i映到i+1 mod4，故Q=S-I与原predict的phase=(target-k) mod4读取方向一致；原正类仍phase0/1。
3. Su=u，因而对每个R都有exp(R*dQ)u=u；这证明的是完整R/current-phase联合律，而不只是平均phase或mean-rate近似。
4. 原三个sensor的F32行只按sensor/observed sign/current phase取值，均严格正且二元精确和1；Model.observe没有额外rate likelihood。首次似然D_1u与R可分离，证据正，归一后R仍原Gamma并与phase独立。
5. 独立随机首动作可在记录该动作后条件化；后续可见历史决策的动作概率是该历史已知因子。未建模的隐藏状态选时、rate相关sensor不在结论内。
6. 首时长不变量不适用于N_d轴或已杀死的cap数组。原文明确此点，不能据后验投影相同删除原count/遗漏证据。
7. 控制含义需要剩余次数与相同目录/目标相同，并排除绝对clock、count终值与物理deadline条件；费用仍单独保留。所拟有限问题满足这些条件，因此首长时长不能被解释为更大信息收益。
8. A=16I-dQ的全部特征值实部正；积分int R*exp(-AR)dR=A^-2，故K(d)=256A^-2。NB按k mod4汇总给同一列随机矩阵，未引入截断或quad误差。
9. a=16+d>d≥0，利用S^4=I可直接乘开验证(aI-dS)(a^3I+a²dS+ad²S²+d³S³)=(a^4-d^4)I；分母正，有限有理式无反序/方向问题。
10. b_2=D_2K(d_2)D_1u是未归一两观测联合；z_2/z_1才是第二观测条件概率。自适应第二动作在每条完整历史用对应D_2/d_2，不可丢z_1。
11. 第二观测后rate-phase一般相关，第三段必须在同一隐藏R下继续积分。D_3K(d_3)D_2K(d_2)D_1u一般错误；原文正确保留该边界。
12. exact F32解码使完整两次观测phase/evidence/conditional rows为Fraction；这不能替代sqrt/logcosh/隐式根的独立外包。文末把这两层分开是必要的。
13. 对未被最终政策访问的合法历史，本有限树按已声明受控模型定义其反事实动作核；不声称在该最终政策下对概率零的动作事件直接做普通条件化或真实采样。
14. 原文不预断观察净收益，不把中点排序叫严格动作分离，也不扩展到自然calibration、完整学习模型或长期phase-only belief。

## 结论与设计采用

未发现必修数学错误。接受仅原均匀初相位、静态Gamma速率、phase-only原发射、depth=2和已声明信息/费用/目录条件。
新设计将独立比较全部同(s_1,y_1)不同d_1的完整续行；候选cap数组仅须其各自真实外包，不能要求数组相同。
参考将从自身精确概率重做完整NDU DP；候选Q、候选误差和候选孩子数值都不进入参考。已封存的纯动作ID可作为被独立重估的完整政策。
该窄审只核此79行文稿，不预先接受尚未写出的reference源码、预算账或运行结果。

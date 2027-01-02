# 原输入heat gate与理想收益桥接：root数学复核

全文静读327行HEAT_GATE_ORIGIN_AND_IDEAL_GAIN_SPEC_ZH.md，SHA256 178ae66b41d0fedc180bbe6166bbd2afbd1bfa38403f3fcea50e41888ac70076。未调用exp、模型或科学函数。数学接线与常数正确，可进入源码及首次执行准备。

## 逐项核对

1. w=ell²+sigma²(T-t)及共同scope的前因子消去正确；不同宽度／算子不借用。
2. 局部平移后外层E_s=exp(-(B_s-B*))必须保留。精确最小值和正质量给l,D>0，近似中点分母同样有锚点。
3. n=6p且0<A<p的Taylor尾比<1/2。n!≥(n/e)^n及e<3给2t_n≤2^(1-6p)≤2^-p；逆数区间宽不增。A≥p截尾不声称真实指数为0。
4. 局部TV≤z/l，外层TV≤(G+1)z/D，乘积／mixture望远镜给Cz；使用区间宽而非半宽是保守有效界。
5. rho用实际tilde_pi加权局部TV，方向正确；eta=min(1,Cz+rho)约束同一mixture/product结构的joint，而非任意边缘一致的joint。
6. 同readout／alias概率核不增TV；s*下界父、候选token概率，故gain需要两份log误差2mean_eta/s*。
7. 条件后验L1的4eta/s*有效，G因子及原权重给4Gmean_eta/s*。fresh reference gap已有真实reference count包络，仅再收费gate误差；若从量化producer gap出发则还需E_ref。
8. max(s*,r_ref-eta)是合法紧化共同下界；首版使用统一费用即可。

## 表示与来源

原x、时间、basis、gate bytes和实际reader plan都须绑定重算。增加exp精度不能消除已保存网格偏差。新可信上界高于TV声明，只表示本界尚未支持该声明，不能单凭此证明声明错误；后续文字修订应保留原稿身份。

固定预算不保证每个parser合法输入都完成；预算不足须拒绝／未判定。数值来源不证明encoder真实运行、外部样本真实性、标签质量或经济权利。c^G代数保留、有限样本ideal收益、当前一阶gap与任务质量分别验收。本记录没有新科学执行。

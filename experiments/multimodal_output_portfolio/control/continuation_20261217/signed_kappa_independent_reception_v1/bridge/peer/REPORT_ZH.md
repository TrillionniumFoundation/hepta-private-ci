# 恢复点到 NDU 目标：独立静态数学审阅

审阅对象：THEORY_ZH.md，Git 297bd3e5c1148aaaeedc7b5b3daceedd9ff2aba0，19756 B，SHA256 438a144ebdca18c4cf08501af0eb8c228a0fba4850a4aefaa83d95acab50083e。此前已完整读284行；重连后重新正常Git取完整正文，复核下述三式。此报告不改原稿、不执行模型、求解器或新的数值案例。

## 结论

固定公共DAG的同θ伴随式、原implicit profile的TV误差常数、含STOP的两层保守界均成立。分区反例的代数也正确，但严格正差应显式限定0<α≤1/2（足够保证该[0,1]域内单调合法）；α=0差为0。该反例使用F(u)=u的mean-variance profile，不是原implicit cubic profile的数值算例。此为一个明确的条件补充，无需改变冻结科学菜单。

## 同θ微分与归一化

固定有限DAG、固定profile与合法共同域，令m=Σp_i x_i、s²=Σp_i(x_i−m)²、p_i=w_i/W、W>0，F(u)=m−αs²、D=F'(u)>0。对每个正质量局部节点：
A_i=p_i[1−2α(x_i−m)]/D；
B_i=[(x_i−m)−α((x_i−m)²−s²)]/(WD)。
raw weight微分dp_j/dw_i=(1_{i=j}−p_j)/W给出第二式，并有Σw_i B_i=0。这证明统一放大raw weights不改变概率，与概率归一化导数一致。

按拓扑逆序累加节点adjoint、在共享子图的每条入边求和，再对所有leaf payoff与raw-weight同时作同一次VJP，得到任意允许方向d的J'(θ;d)。参数共享并不破坏链式法则，但不能只回传leaf、只回传policy、把归一化detach，或漏掉同一leaf mass同时用于child条件权重与root reach的路径。根权重、running reward或profile若未来也依赖θ，必须补相应链式项；当前固定项假设下无需添加。

w_i=0处需要允许单边方向或明确采用局部平滑延拓，不能把离开非负概率域的任意ambient方向当合法策略扰动。公开alias/codec/整数分配一旦改变，固定DAG导数不是实际非光滑目标的全域导数；必须重建真实θ端点信息结构并验收。

## 8/9与10/9常数

原implicit profile α=1/4，F(u)=9u/8+u³/64，D≥9/8。固定概率时CE=m−αVar对x的偏导非负且和为1，所以在共同[0,1]域内对sup norm为1-Lipschitz，F逆给8/9。

固定x，沿p到q的线段，概率方向系数可写f_m(x)=x−αx²+2αmx。若support宽度R≤1，导数非负，振幅至多R(1+αR)≤5/4。定义TV=(1/2)Σ|p−q|，零总质量配对≤osc(f_m)TV，故inverse后的常数为(8/9)(5/4)=10/9。得到
|R(x,p)−R(y,q)|≤(8/9)||x−y||∞+(10/9)TV(p,q)。
它是共同域与对应条件分布上的界，不是未经转换的全局leaf TV界。

两层含root STOP时，child界为(8/9)ε+(10/9)δ1，root的STOP误差可直接达到ε；用max≤ε+(10/9)δ1，再乘root的8/9及加入root TV项，得到
(8/9)ε+(80/81)δ1+(10/9)δ0。
这是保守有效界。小reach条件化可能放大δ1；没有reach下界或逐历史条件TV控制，不能从总体leaf TV直接代入。分区必须相同或把分区差另列，不可用ε=δ=0掩盖alias变化。

## 分区反例

四个等概率叶(0,0,0,1)，F(u)=u。单child结构值为1/4−3α/16。
两child分别(0,0)、(0,1)，后者值b=1/2−α/4，根值b/2−αb²/4：
1/4−3α/16+α²/16−α³/64。
差为α²(4−α)/64；在0<α≤1/2严格正。叶概率与payoff不变并不保证递归值不变。该纸面例子仅说明公开条件信息结构本身进入目标，不声称实际catalog具有该结构。

## 与实际方法的边界

旧入口固定677d checkpoint和7个公开组，不能直接拿未来θF调用。四块保护后的535203自由词子类需要新基点headroom、mask后重算方向基/全部Gram、真实θF的完整cohort alias与旧原三law/32κ。文中的50列/64VJP属于未来新合同，不能伪装当前48/2304菜单已经完成。

proxy Armijo、线性质量可行或局部导数改善均不能推出实际F32/codec/Hamilton接纳。真实三个law、原质量、实际参数帽、文本和完整NDU profile必须在新端点独立验收；mean对照须保留同预算完整家族，不能只挑弱半步。尚无共同可行θF时不能启动或声称共同θF上的双目标比较成功。

本peer仅静态数学与已读源码接口审查，0H/0模型/0solver/0codec/0项目测试/0ref；未执行新实验、未证明global optimality。local executor不可用，正常Git对象为本次保全载体。

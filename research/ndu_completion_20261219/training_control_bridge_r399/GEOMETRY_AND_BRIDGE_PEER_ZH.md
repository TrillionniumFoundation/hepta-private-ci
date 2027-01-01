# 终值几何 V1/V2 与训练桥接的独立纸面审阅

审阅者：r361_proof_peer。状态：SOURCE_ONLY。未运行AST/import、数学候选、模型、H、provider或旧实验；只读取全文、按定义推导并封存原字。

## 原件与修订

原终值几何稿 b1751568d7f5c0481a22431a4ea6777c90dce0bd，8813 B，SHA256 3d94686f4a19cf2c3fc45b63597fecb3d7c8592b25430ec9d785b49e863a8bad，全文读取。
V2 92270759b56d2a90eac997cd0eb35427f4762cee，11600 B，SHA256 036614a9afeb161f2539619c88dc08895264fab02f5b08f7995132385a3c48cd，创建后whole readback一致。
修订只改变状态说明、追加§3.1严格超弦界及§5.1确定费用接合，未改原六个核心公式或任何训练源。

## 逐式核验

1. C=diag(p)-pp^T半正定且C1=0。Hessian在方向h上的二次型由C半内积Cauchy–Schwarz夹住；0<=-HessJ<=beta C正确，固定p时全局凹，不需要beta D门。
2. 等权C在非恒定子空间特征值1/n，故梯度Lipschitz beta/n。梯度均值方向与中心化方向正交，范数平方[1+beta² delta v/(delta+v)]/n正确，LJ也正确。
3. 重建平方展开的A_i=c_i||M_i(r1-r0)||²/d_i非负，要求同sample、同模态、同target/mask和固定正分母。不能以两个已舍入FP terminal与精确A自动构成精确恒等式；应精确重算保存输出的端点评分或另扣终值舍入残差。
4. beta D<=1在共同盒上给坐标单调；组合y_i(w)凹与J凹/保序推出固定输出字典目标凹。费用凸、共同盒、固定law均是实际前件，不由“多模态”名称保证。
5. V2先沿正增量A_i w(1-w)积分，得到(1-beta D)Abar项。再用v<=D²/4和-HessJ>=kappa C，得到(kappa/2)w(1-w)Var_p(DeltaY)。系数1/2正确。
6. midpoint相对较佳端点还须减|J1-J0|/2；只超平均不能声称超最佳。当前delta1、D2给kappa=b/(2sqrt2)>=b/3，纯有理B_rat有效。
7. 成本版本正确使用e=cmix-[(1-w)c0+w c1]。即使网络结构相同，也不能假定实际墙钟或外部费用相同。随机费用须回到joint net law，不适用确定平移。
8. 权重编辑公式先对终值线性化点使用平滑下界，再用LJ乘余项，因此-beta||A Delta||²/(2n)-LJ R正确。A/R未证时，有限差分点不能替代全区域余项桥。

## 源单位与范围

原训练闭包4ce2f1fd0f5f3d2c5869f220bd7497bc6570d93d的64成员均做字节pin验证；SOURCE_MAP列出本次实际全文阅读的科学文件。其128等权法则为64image+64speech，不是语义配对上下文；费用是旁账；terminal为观测重建代理。
本次没有把float rhs与精确J、float U与严格H^{-1}、机器输出与理想网络作未经证明的等同。模型权重、旧pair gate及当前短训练计划均未改变。

## 新训练桥的确定性预测

TRAINING_CONTROL_BRIDGE_ZH.md给出：
B=beta*(mu_new-mu_old)²/(2lambda_old)，重居中下界=旧lower+B；
每个合法binary64终值在2^-54格上，128均值在2^-61格上；
precision64旧根半宽<=2^-65，故beta>0、非零均值变化、非零旧gap时B>=256 oldgap。
精确旧根/零beta/零均值变化分别处理。此比例针对旧gate上界，不代表真实净收益必正。

独立lambda时必须保留完整外层c(lambda)之差。附反例使用同128、同原binary64 b及原支持：
old恒-9/8，new各64个-237/128和-45/128；
忽略常数得3/128-9b/40>0，真实改善3/128-b/4<0。
该反例是合法接口数据，不是已运行模型观测。

## 结论

上述公式与源级范围可供root发布为SOURCE_ONLY理论后继。小包不含新的实际运行信用；薄后处理源码将单独封存，输入必须等待真实训练完成后冻结。策略类拼接、Markov/可观察充分性、真实成本、部署law与FP桥均保留为独立义务。

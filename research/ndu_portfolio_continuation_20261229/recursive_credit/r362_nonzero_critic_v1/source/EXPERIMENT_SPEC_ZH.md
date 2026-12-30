# 非零 critic 实际训练菜单 v1：SOURCE_ONLY

入口 QUALIFY_CRITIC.py。当前只作源码/AST/少量纸面代数核验，没有运行候选。完整已知有限条件总体直接枚举，不宣称新鲜样本或真实世界 law。

## 训练算法

所有 critic 采用冻结 affine 特征。每层冻结下层后生成完整 Bellman/value、空间、参数导数标签，岭系数 kappa=1/16、步长1/2、系数从零开始，执行固定步数。
对对称节点 ±m 及单位空间/参数导数权重，完整 Sobolev 数据 Gram 为 D=diag(1,1+m²,1)。梯度 h=(D+kappa)w−Dt；每个初始点及更新后的实际 w 都保存同点 loss 和 h。不能把更新前 h 标成更新后值。

真实训练结果与精确 ridge optimum 分开。optimum 只校核 normal-residual 优化界，证书使用实际 w。所有 value/梯度 residual 再接 THEORY 的三角传播，不把训练损失或优化最优当真 critic 误差。

## C1：三个固定训练长度，空间传播大于一

N=2，theta0=0，输入 x=±1/64 各概率1/2，encoder E_theta(x)=x+2theta。
F=3z+theta；g0=g1=−1、c=0、delta=rho=1、beta=lambda=0；
terminal g2=−1/2+z/8+theta/16。
完整节点 z0=±1/64、z1=±3/64、z2=±9/64。

各以 s∈{1,8,64} 从零训练中层 s 步、根 s 步，共146步。
中层标签系数(−3/4,3/16,3/32)来自已知 terminal。
根标签由该次实际中层(b1,k1,g1)形成：
(−1/2+b1/2,3k1/2,(k1+g1)/2)，不能偷换成真中层。

解析根系数(−7/8,9/32,9/64)，完整 encoder 梯度45/64仅用于比对。
空间系数 alpha Z=3/2。单调欠拟合例中正确空间/参数/encoder界可以达到等号。
负对照错用alpha=1/2，应严格低估实际空间误差。

## C2：非零 beta/lambda 及 terminal 误差

N=1，theta=z=0，唯一输入0，encoder=2theta。
两 outcomes各概率1/2：
F_minus=z−1/4，F_plus=2z+theta+1/4。
terminal g1=−1/2+z/4+theta/8，根g0=−1、c=0；
delta=rho=1、beta=lambda=1/4。

在 terminal z=±1/4 拟合64步，再用该实际 terminal critic 构造非线性根标签，根再拟合64步。
根标签取可靠区间中点为固定训练数值；资格 residual 使用完整区间，不把中点当精确 backup。

精确 terminal ridge optimum参考(−8/17,17/72,2/17)，其误差参考EV=161/4896、EK=1/72、EG=1/136。
实际64步有有限迭代差，必须用实际系数重新计算。

根使用Z=2、T=1、score=0，完整非零ed/eomega项；得EV/EK/EG及encoder界。
先形成全部证书，再用真 terminal 计算一次根 oracle作比对，不把oracle真导数当证书输入。

仅两次nonlinear inverse：冻结terminal根backup、真terminal根对照。各96步，共192步；sqrt2次。
固定额外cost=1/2负例复用已保存风险区间：true STOP、frozen raw可正，门应保留梯度unavailable；不再求逆。

## C3：正确与遗漏 score 的 teacher

N=1，theta0=1/2，g0=−1，terminal−1/0，p_theta(−1)=theta；
beta=lambda=0、alpha=1/2，无空间/encoder项。
真实(V,G)=(−3/4,−1/2)。

冻结特征(1,theta−1/2)，正确teacher(−3/4,−1/2)、遗漏score teacher(−3/4,0)各训练64步。
value拟合相同，qualifier始终使用完整score。
遗漏teacher Gbar=0，必须报告EG=1/2的有效宽界，不能报零误差。

## 固定工作量与限制

10次分层拟合，402 optimizer steps，1078 coefficient updates。
每层初始点加每次更新后点共412 records，objective/gradient各412次。
6个profile证书，12个负对照。
inverse2次、192步骤、sqrt2次。没有物理theta更新、没有随机采样。

指定有理原语上限1,000,000，整数操作数/预估中间值32768bit；
区间精度128bit dyadic，沿用原R361数值函数，33项级数和96步inverse；
单文件4MiB，总8MiB，单线程，继承正常runner限制；
外层CPU600，内部480秒科学截止、570秒收尾。没有运行时长保证。

产物STARTED、TRAINING_TRACE、CERTIFICATES、NEGATIVE_CASES、RESULT、FAILURE、WORK、FINAL_RECEIPT。
逐迭代写出并fsync，失败保存原前缀，不重采/重训/换solver。
Root绑定source、normal provider/task/cost；self-pin不替代授权。

## 12类固定负对照

value-only参数nullspace；有限值零空间梯度非零；Sobolev平均损失尖峰；
错误alpha空间传播；漏Gnext或路径K；遗漏score teacher；
冻结后改critic；STOP分支不一致；encoder遗漏初值；normal residual零但真误差非零；
未知常数不填零；STOP-only/M=0无统计入口。
有效但很宽、前件unavailable、实际程序failure分开保存。

## 范围

实际成功只资格上述有限模型、当前参数和全部声明初值上的“训练后非零critic误差可计算”。
真实网络/真实law、连续全输入覆盖、实际encoder/Jacobian及整段S23仍要独立证据。

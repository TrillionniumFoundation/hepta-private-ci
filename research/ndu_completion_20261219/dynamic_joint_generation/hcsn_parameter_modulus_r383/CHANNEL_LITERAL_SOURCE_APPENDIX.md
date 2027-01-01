# 原字面 CALL_A/U/W 提升与通道 Lipschitz 来源接合

状态 SOURCE_ONLY。只补 TRUNK_TUBE_PROOF_ZH.md T3 的来源；不改6f53d核心、原通道或旧模量源码，不执行_constants/模型。

## 1. 原件与字面提升

原model.py为13012 B/SHA256 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3。
_constants先用Fraction计算a/b、u/b、w/b，再分别float(...)成为CALL_A/U/W；channels使用这些binary64值。
旧完整证明f297708fe6b4c6f77e29068927a7c259d2302871，18328 B/SHA256 6dd881b5d7d04d8b11dd9ae621587e8f72e38a734d315a2b8173e9b7a1c64c40的M2已经给出这三条通道界，本包保留原文，不把它们算作新成果。

源Fraction化简结果为A0=469/2474、U0=2944/11133、W0=640/3711；实际binary64常数提升记为Ahat/Uhat/What，二者不混用。
三数在(0,1)，就近舍入到binary64的保守绝对误差<=2^-53。精确余量为
1/4−A0=299/4948，
1/3−U0=767/11133，
1/5−W0=511/18555。
三数和这些余量均大于2^-53，因此实际提升常数仍满足
0<=Ahat<=1/4，0<=Uhat<=1/3，0<=What<=1/5。       (C1)
这只绑定源常数，不证明Torch运算的FP误差为0。

## 2. call

令y=max(x,0)、z=exp(−y)，原未clamp式为
c(y)=(1−z)^2[Ahat(2+z)+Uhat(3+2z+z²)]
     +What[y exp(−4y)−(1−z)]。
0<=z<=1，故
|(1−z)^2|'=2z(1−z)<=1/2，
|Ahat(2+z)+Uhat(3+2z+z²)|<=3|Ahat|+6|Uhat|，
|d/dy[Ahat(2+z)+Uhat(3+2z+z²)]|<=|Ahat|+4|Uhat|。
又|(1−4y)exp(−4y)|<=1，故最后方括号导数绝对值<=2。
合并得
|c'|<=(5/2)|Ahat|+7|Uhat|+2|What|
      <=5/8+7/3+2/5=403/120<4。                    (C2)
y=max(x,0)及末端clamp(0,1)均1-Lipschitz，y=0处连续，因此全域call常数4有效。原clamp另保证值域[0,1]。

## 3. put/hit

put=(1+3y)exp(−3y)，导数−9y exp(−3y)，最大绝对值3/e<=3/2。
hit在x>=0为(5/8+x/2)exp(−2x)，导数−(3/4+x)exp(−2x)，绝对值从3/4递减；
x<0为1−(3/8)exp(2x)，导数−(3/4)exp(2x)，绝对值<=3/4。
两支在0均为5/8，故全域hit常数3/4。5/8、1/2、3/8均为精确二进制常数。

原x=CHANNEL_BIAS−drive_pre；共同固定平移及符号翻转不改常数。连同概率clamp非扩张：
D_call<=4D_drive，D_put<=(3/2)D_drive，D_hit<=(3/4)D_drive。 (C3)

## 4. 与新forcing接合

同状态下b向量场差为
(9/64)Δcall+(27/64)Δput+(3/16)aΔhit，
a∈[0,1]；共同−3b/4相消。因此
K_DRIVE=(9/64)*4+(27/64)*(3/2)+(3/16)*(3/4)=171/128。
a向量场参数差<=3D_drive/4，不超过此常数。
扩宽b盒不引入额外rates forcing；speed另按主稿中3(1+ζ)/4<=1核。

这里只补字面提升的完整证明来源。真实GEMM、exp/expm1、activation、RMS及reduction的机器误差仍需独立bridge；GLOBAL实数参数界没有把保存FP状态当理想中心。

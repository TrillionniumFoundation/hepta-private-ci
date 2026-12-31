# 精确 allocation law 与完整 cover：一次实际资格

固定20项全部通过：7个mask正常例、5个cover正常例、8个精确拒绝。worker 351项检查，Root对保存结果另作389项独立检查，含BigInt直接乘积和预算条件化；没有重跑候选。源前后身份相同，退出0，stdout72576B，stderr为空，owner墙时约0.123秒。

共同latent例的四概率为(61,17,23,7)/108，预算1为(61,17,23)/101；Z=3/4紧界和两个端点均保留。第二anchor绑定失败确实留下首项和completed=1；未知eligible失败留下两个已验anchor。完整上界、无lower分支、STOP改进和STOP tie均按冻结输入通过。遗漏中间区间及误删未知合法叶会产生低于真实sup的上界，两个反例完整保存。

本次资格覆盖声明实数目标的有限代数和控制记录，外部严格带、Lipschitz常数、真实机器准入与浮点误差桥仍是独立前件。没有新增risk/H/model/provider/参数更新，也没有宣称全DAG或共享神经参数全局最优。

# Q3 保存树的一般 affine Y/Z profile：实际结果

正常单次作业1a28f8f6509-774e-95bf成功，exit0、无超时/取消/自动重试，终态与日志完整。固定已存32树、4 profile、128树/profile、4608生成步骤全部完成；这是保存数据上的递归运算，没有再次调用模型、codec、encoder、训练或候选接受。

## 结果

下表为新Q3初值路由减原ef11旧路由的有限域效用差。完整精确有理数、每步U/Z及外向Q32界都在reference.jsonl中。四个训练差严格正、四个development-eval差严格负，所有差值Q32区间也与零分离。

| beta | kappa | 8 train差 | 8 development-eval差 |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0.048422066985 | -0.000802539574 |
| 0 | 1/4 | 0.048411987839 | -0.000857839065 |
| 1 | 0 | 0.046943618139 | -0.000783112502 |
| 1 | 1/4 | 0.046933846735 | -0.000837044729 |

这些是预先固定的四种affine driver，不根据结果挑选profile。原Q3的eta=1 CE训练COMMIT与dev下降保持。Y/Z依赖的这些有限profile呈相同的训练/开发方向，表明当前dev下降不是只由那一个CE定义出现；不将四个实例外推到所有非线性g。

## 数学与来源

原Delta=1/64、创新±1/8、两chance各1/2；倾斜核1+kappa*DeltaW均非负。xi先扣当前右端费用，Z=4(xi_plus−xi_minus)，U=E[(1+kappa*DeltaW)xi]/(1+beta*Delta)。首/次生成右费5/64和4/64，启动左费10/64只扣一次；STOP不推进时间。beta=kappa=0逐树精确等于原完整law的未量化E[R]。

这里的Delta和费用是原冻结数值profile，不是新测得的墙钟和能耗。actor随机化与generation步骤分层，不把随机0/Delta/2Delta时长当同一固定步。

原Q1基线16树为完整旧JSON副本，其旧bundle位于Q1原档；本次只验证其固定元数据，不虚构Q3内的旧媒体文件。新16记忆树与Q3 bundle表、c/h/路由和原字身份一致。本程序不重评分媒体；全部124文件接收另有单独记录。

## 完整结果与接收

4795行包含4608 generation_step、128 tree_profile、32 tree_input、16 cohort_mean、8 cohort_difference及header/原decision/final。final.passed=true，原内部检查898026次，受检Fraction结果339178次；这些是确定性检查次数，不是独立样本数量。

完整JSONL 2,151,122B，SHA256 bc522600a775e047ad1a3d13fa0bd67991d4c470f074141f64112a297f78dd3e，通过同version的33块正常只读接收与完整SHA核验，Git原字blob bde659fce2104c6f545df18b628a7ae7e765ea66。一次SSH255读取错误保留，仅重读同offset/version，没有重跑计算。

继承原120s/256MiB/CPU100/nice15请求。此参考源没有实测CPU/RSS报告，不能借归档压缩耗时填写；continuous_model_error、critic_error、owner_evidence_error均保持null，未新增接受或部署结论。

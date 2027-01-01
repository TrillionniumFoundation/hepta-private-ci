# 根节点源码复核

已全文复核四个新数学模块、完整证明和工作合同，并对照原 HCSN model.py、原 Upper 精确算术以及 fixed12 的实际来源。30 个包成员与 29 项冻结清单逐一相符。

exp 的非负幅度交错界、phi 的 3/34! 尾界、near/far 跨阈值并集、逆平方根的整数平方不等式和向外舍入方向一致。Upper.add/mul 保持精确 Fraction，local 接受式没有用向上舍入的乘积冒充平方下界。

状态传播将输入 forcing 施于数学真实状态，并以全仿射收缩比较保存 prestate；decoder pre-hook 已含 2state−1，因此只额外计 readout 残差。层间输入误差来自 layer0，未循环依赖待证明的 layer1 局部常数。

此接纳是推导与源码复核，尚未执行新桥。原半径、轨迹、所有饱和结果保留。缺失 residual_scale 的实际 word 仍采用 [0,1] 范围族；该范围可能令局部界继续很宽。完整物理 owner、资源和原字保存由后继执行合同承担。

# 固定真实 ACT 尾部的有理传播系数

本轮只计算已经恢复的 current Pocket4 ACT0/ACT2 原参数的三个实数传播系数。候选、标签、72 条 logits、未来样本均不读取；0 Torch、模型前向、梯度、拟合、DP 或外部 dispatch。原 matched soft LS 的实验菜单与预算不变。

输入为原 ACT0 F32 权重 [256,772]、原 ACT2 base F32 [2,256] 和 current 六张量 safetensors。完整文件、两个 ACT2 因子的切片、dtype/shape/offset 均在 INPUTS.json 绑定。ACT0 仅解码每行 768..770 的三个变化统计列；原第四项 k/255 恒定。ACT2 的 A 仅有前 64 列，B 为两行。全部 1,346 个所需 F32 字必须有限，按整数和二次幂解码为精确 Fraction。完整文件 SHA 在任何解码之前核验。

复用已独立审阅的 `price_act_stability_v1/real_bound.py`，得到 `c_j=sum_i abs((W_0i-W_1i+1_(i<64)*(B_0-B_1)*A_i)*U_(i,768+j))`。从未合并 base+LoRA 因子的原字计算，不以舍入过的 effective matrix 代替。

固定七合法选项、ACT0/ACT2/bias/pooled 不变时，实数动作间隔改变量上界为 `D(omega)=5/4*(c0*min(1,omega/4)+c1*min(1,omega/2)+c2*min(1,21*omega/2))`。同时记录小振幅区域 `0<=omega<=2/21` 的精确斜率 `S=5/4*(c0/4+c1/2+21*c2/2)` 和全局上界 `5/4*sum(c)`。这只是同一个解析公式的两个特例，没有搜索阈值或读取输出选择参数。所有精确数以 numerator/denominator 保存；十进制字符串仅用于显示，不能用于严格验收。

本轮不估计 ROCm softmax、log、GELU 或 matmul 的全输入误差。无独立的两侧后端误差界时，输出始终为 `machine_stability_established=false`。它不能证明实际 ACT 胜者保持，也不是质量验收或发布许可。

唯一请求 `wsp25-7b12-price-act-coefficients-v1`。源码、输入身份、工具函数及数学审阅先冻结并保存；运行以排他创建的 INTENT 开始，完成后写 RESULT。已有 INTENT 不自动重跑。最多一次完整参数字节读取和 1,346 字解码；解释器导入/哈希/I/O/有理运算计入总 CPU 和 wall，模型调用为零。

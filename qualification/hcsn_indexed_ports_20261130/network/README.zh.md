# 可直接加载的 Hepta Continuous Spiking Network

该 PyTorch 模块可选输入维度、隐藏宽度、深度和输出维度。每个隐藏层接收样本特异的真实合约壁 B，以自己的资产/壁算出裕度，通过完整滚债权益与同壁看跌的共同漂移–方差模型求有限窗中的一次及二次放电率，再将新接收合约的全部名义量按同一比例缩放。它交给下一层的唯一与该样本相关的消息是一组正的自由边界。两个物理价格的增益、投影和头均由标准 PyTorch 参数实现。放电次数尾是接收细胞的两个观测量；权益及看跌直接进入该细胞的物理方差和漂移，二者不是同一对量。

在此目录运行如下示例。输入的最后一维是特征维，前方可有任意批维。模型默认以双精度复现原定价表，张量可依 PyTorch 常规方式迁移到目标设备及精度。

```python
import torch
from network import HeptaContinuousSpikingNetwork

net = HeptaContinuousSpikingNetwork(input_size=8, hidden_size=16, output_size=4, depth=3)
x = torch.randn(10, 8)
trace = net(x)
target = torch.arange(10) % 4
loss = torch.nn.functional.cross_entropy(trace.prediction, target)
loss.backward()
print(trace.boundary.shape, trace.at_least_one.shape)  # both (10, 3, 16)
```

基准财务契约的壁为 67.441515…；默认接收资产是其 1.38 倍。若本窗起点已到壁或越壁，第一次放电概率为 1，第二次必须先经过不应期并从正裕度复位。该接口预测每个设定窗口的解析再生律；若同一细胞在一个窗口内部连续追踪随机移动壁及其相关噪声，采用 [条件桥和群体输运](../lamperti/indexed_flow/README.zh.md) 或 [有记忆的离散化实现](../transport_lm/model.py)。批维中的样本不会隐含前一窗的状态。

一个实际三层四通道回归检验覆盖所有参数的方向导数，最大自动微分/独立差分误差 1.06×10⁻¹²。批量和逐样本输出相差 2.78×10⁻¹⁷，强制起点越壁的一次放电率为 1，二次率为 .53705；序列化恢复的四个输出逐位相同。对 32 个真实 MOSI 训练片段，30 次更新使训练 MSE 从 1.99317 降至 1.69591。这是软件入口验收，跨视频泛化另见 [正式三模态盲验](../lamperti/mosi/REPORT.zh.md)。[实现](network.py) · [可复算检查](smoke.py) · [导数与数值](smoke.json)


要直接使用原论文的两种证券，并使信用损失与权益在同一内生违约壁都连续且光滑，可以使用 `HeptaContinuousSpikingNetwork(8, 16, 4, depth=3, contract="original_smooth")`。第二通道是同一流动性贴现下的有限期新发债信用损失，票面和票息由两个拼接条件直接解得。三层模型的全部参数梯度与差分误差至多1.03×10⁻¹²，保存与恢复逐项位同。32条真实训练片段上30次更新的MSE从1.99312降至1.68942。[原价两次阈值的独立方程核验](native_credit/dual_pde.json) · [公开解出的合约参数](native_smooth_table.json) · [网络入口校验](native_credit/dual_smoke.json)

# 最新 WSP 标准库在实际 Hepta checkpoint 上的静态接口复核

本轮直接执行 [Weight-Space Programming Needs a Standard Library](https://arxiv.org/abs/2612.22773) 指向的 [Exorust/wsp-toolkit](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f) 两条原始 CLI：`inspect` 与 `check-patch`。固定源码提交为 `ca2afba7a241038b22952af3921e6131fb4e285f`，16 个源码/许可/配置文件的完整 SHA 与执行前协议一起保存。

对象是此前已经因四个 BP4 根退化而拒绝的 Q147 编辑。没有创建新候选、优化参数、调用网络 forward/backward 或重算策略价值。这项复核检验实际工具接口及接入合同，不是论文 222 次代理运行或质量得分的复现。

## 1. 原件和表示转换

| 原件 | SHA256 |
|---|---|
| BP4 完整 safetensors | 1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134 |
| 已拒绝 Q147 候选 | a9324c360dba72b18e30fd30175176ed5b7b85b1d3937fcec6e28005b44b8e9f |

两文件均为 17,592 字节。适配器按完整 SHA、4 个张量名、F32、形状、连续 offset 和完整 payload 校验。NPZ 转换后的全部 tensor 字节与原 safetensors payload 一致；保存的 F32 delta 加回 BP4 后，两个被编辑张量与候选的 F32 参数词全部一致。body 不变。

NPZ 转换用于原工具已经支持的输入格式，没有修改原工具的任何源码。转换后的权重与 delta 只存完整私有证据包。

## 2. 实际结果

预先固定本次接口检查的 `max_l0=0.01`、`max_rank=1`。这组预算只检验诊断字段的语义，不回溯更改原 Q147 实验的选择协议。

| 原工具返回字段 | 实际值 |
|---|---:|
| 总参数 | 4,324 |
| 改动非零数 | 98 |
| 改动比例 | 0.0226642 |
| W2 delta 数值秩 | 2 |
| within_l0_budget | false |
| within_rank_budget | false |
| ok | true |
| warning | exceeds_both_l0_and_rank_budget |

这与 [原 `verify_ops.py`](https://github.com/Exorust/wsp-toolkit/blob/ca2afba7a241038b22952af3921e6131fb4e285f/src/wsp_toolkit/verify_ops.py) 的实现一致：`ok` 由 finite、shape 和非零修改决定，预算是否通过另有独立字段。它是诊断返回值，不能直接当作 Hepta 的准入决定。

本消费者显式要求所有已声明的预算都通过，因此

```python
admission = (
    report["ok"]
    and report["within_l0_budget"] is True
    and report["within_rank_budget"] is True
)
```

本次该值为 false。即使静态预算通过，也仍需真实 Actor、策略图、价值和独立验证门。原候选因四个根退化而拒绝的决定保持不变。

W2 delta Frobenius 范数为原工具舍入输出的 0.045485，相对 W2 为 0.025549；bias delta 为 0.000569，相对 bias 为 0.003523。数值秩按原工具对实际 float32 delta 的 NumPy 默认容差计算，不能读成精确代数秩证明。

## 3. 实际成本和范围

环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0。两个原 CLI 均 exit 0，stderr 为空；工作流程 5.036 秒，监督进程记录 6.219 秒。单核 affinity、每进程 CPU20 秒、AS1GiB、监督墙钟60秒和文件大小限额均在本次独立工作进程内设置。工作进程 peak RSS 为 25,896 KiB；没有单独采集两个 CLI 子进程的 peak RSS，因此不把该数写成完整流程的峰值内存。

这个小型真实 checkpoint 的耗时不能外推到论文 d=2048 或大语言模型。这里只执行一次固定的静态接口复核，未再次运行任何质量实验。

## 4. 对 Hepta 的适用性

| 标准库方法 | Hepta 接入条件 |
|---|---|
| shape/finite/L0/rank/norm 检查 | 可直接作为诊断；调用者明确定义预算布尔关系和准入门 |
| 0.72z 线性化 SwiGLU rank-one steering | 合同绑定 SwiGLU gate/up/down，不能直接当作 tanh Q147 的精确编辑 |
| ReLU IBP/CROWN dead-neuron pruning | 需要 ReLU 与输入盒；tanh 没有同样的负半轴精确零区间 |
| normalization/MLP scale migration | 必须保留可补偿的函数等价关系；任意缩放 tanh 两侧通常不等价 |
| weight spectra / delta SVD | 给出结构诊断，不能独立赋予某个方向行为含义或保证 NDU |

本轮 Q147 直接采用它自身的固定 H49、终止双通道和两 law 价值合同。新的 BP4 中心行为修复另用独立协议，不从本次静态 `ok` 推导质量结论。

第三方源码许可证为 MIT；完整证据包保留原 LICENSE 与源码身份。Git 中只加入本项目的适配程序、冻结协议、原 CLI 返回和执行回执。

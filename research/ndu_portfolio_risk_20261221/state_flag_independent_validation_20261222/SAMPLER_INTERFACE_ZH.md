# 旧 selected-only 与 batch32/q52：具体接口边界

只读固定 source，没有 import、采样、forced path 或 forward。旧 selected-only 资格不自动覆盖当前 STEP600、两元素编辑、新数据与 batch 布局。下表是待证接口，不表示每项都已实际失败。

| 层 | 已读实现事实 | 待证内容 |
|---|---|---|
| 节点概率 | 完整树 actor 为 masked softmax；selected 为 masked log_softmax().exp() | 合法 mask、概率、zero/finite 检查及 CDF 边界，数学恒等或数值接近不等于 F64 同律 |
| Linear 行布局 | 完整树 batch32 含 N×10/N×100；selected 路径仅执行活跃行 | 同权重可因矩阵形状/打包顺序产生不同 F64 结果；新尾 batch16 单列。位相同不成立就分别定义数值 profile |
| q52 选择 | quantile_choose 做 cumsum/末值归一化，选 sum(u>=cdf)，u 是 Q=2^52 中点 | 保存实际 selected 节点的整数边界/cell counts，与对应参照核对；概率容差不保证同格点分配 |
| 普通 sampler | 非 uniforms 分支调用 torch.multinomial | 源码没有把它定义为同一 52-bit 中点算法，不得称其样本就是 q52 |
| RNG 与联合样本 | 四坐标 initial token/actor0/text refinement/actor1；iid_grid 与 lhs_grid 分开 | 每 lane 边际与 lane 间相关性分别核对；LHS 边际不推出联合多输出独立，path logp 仍是 P 也不能自动称 q 梯度无偏 |
| 菜单及终端 | 五路 320 叶，TI 图像按新 j，IT 按旧 i | 同一见证核 flags、合法动作、预算、STOP actor 调用、逐叶联合质量和语义坐标消费 |
| 失败域 | full-tree 检查所有已构造节点族；selected 仅检查访问节点 | full-tree 失败不等于每条样本路径失败；visited-only 通过不证明全部参照叶合法。失败批不删行/renormalize |
| 导出与费用 | 仅 alpha[90,2]/beta[2] 编辑；selected Work 计实际 Linear | 重新载入标准参数/mean/scale，防 stale 派生 raw 权重；逻辑 MAC、实际 MAC、共享前缀和失败/回退/审计账分开 |

## 固定 source 身份

| 文件 | SHA256 |
|---|---|
| selected_paths.py | `757fd3cf56ad94411d5cc36742693ff9dcc8de4a9c70345c6fa266fbccbf742b` |
| selected_coupled.py | `21a95c4742a534fe19a1742f37616f8bf403ad0d1fbdaf02cf64b769edf843df` |
| coupled_uniforms.py | `51d88c34f77d50a84eab20aa42588536e6a389051aae412d7f8be006de034e9e` |
| path_math.py | `20cb52cf059b6555c44900f3da5c8dd84cc2ca702c7d224bcfa4f5b2d57f91ce` |
| state_flag_kernel.py | `8a0012afbe8a36fdcfc6194807a075aeb4c6b927bc53e73c265508ea184c60f2` |
| proposal_masses.py | `5d1eb7e9fb6b01f6dfae8cd941270e07337cd42fc59e9cce83d8848f9ba2cd96` |
| model.py | `a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891` |

stateflag 固定 [420ad63e](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/420ad63edbf9f38dcf3e43ed33e345ef42c2b278/research/ndu_portfolio_risk_20261221/state_flag_edit_20261222/experiment)。旧 selected 源从已知 fixed training 目录实际逐字读回，原工具返回留私有证据。未对全旧库重复审计。

可以先做固定 actor 的 full-tree P/q52 新域比较并限定范围。要称“旧 selected-only 实际采用后的收益”，还需闭合上述桥接。root 的 exact-ratio midpoint 是另一新 profile，不能拿其待资格源码覆盖旧 q52 的失败，也不能在本协议中静默换算法、精度、floor 或样本范围。

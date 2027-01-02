# 15 路 copy 目录：首次纯结构资格实际读出

冻结 **28c6a1c78faa0bc3ef73527b05a88b7c35b4f5162ec8fcacfae92367333ef7be** 的一次运行完成：**325/325 检查通过**。10源58,735B前后身份一致；child 1.8079640089999884秒，外层1.9857824120117584秒，exit0、进程组静止、stderr空。没有自动重试。

| 实际命名入口 | 次数 |
|---|---:|
| catalog attempts | 545 |
| plan attempts / completions | 8175 / 8175 |
| choice encodes / validations | 257 / 244 |
| step validations | 210 |
| model / owner / Tensor / inverse / loss / private-input calls | 全0 |

这些是命名函数入口计数，不是所有CPU操作或真实硬件成本。内部elapsed含前后身份阶段，截止后置身份写入；不含最终RESULT/stdout序列化。外层另计完整子进程。

实现采用 **4个非controller成员 image/image_copy/video/decision，加controller共5个durable process**。旧共享capture R4/R5 Session是3个非controller加controller。原 initialize/raw 门不改；image_copy复用原KnownImageCopyAdapter，媒体kind仍image，但owner/frontier/outbox保留image_copy key。

实际有限检查覆盖：15完整物理候选、原10路线保留物理量但末槽+100000 ticks/额外cleanup、历史两成员fixed-copy回执对应的物理量和新增两次cleanup、资源角点、预算少一单位拒绝、120合法槽位与90个时钟/进度/预算篡改拒绝、互斥图像输出与旧schema拒绝。full neural为25个owner操作，full copy为24；均在32上限内。没有剪枝或伪造十五项NDU值。

**通过范围严格限制为结构与费用守卫。** 夹具是合成身份元数据，没有媒体；没有加载Torch、实例化模型或owner。registry15真实工厂和dispatch15真实owner路径只完成源码接线，未在本轮实际执行。新四非controller成员paid decision adapter/critic response仍需独立实现；完整owner/模型资格仍依赖精确原输入。R5缺失11项不因本结果关闭。此结果不代表模型质量提升、新内容生成、条件律校准或全局NDU最优性。

原RESULT 99,917B，SHA256 **fe9a12a2e1cfb26f35b6fd0c10c474793b8a5ecd5e9516a0926795bd753d789d**。原前后SOURCE各1421B，SHA256均 **28f676a3d7073b2cfa0629a6a86afae651390686ded2c0caaa2607acf85be88d**。来源源码、命令、原stdout/stderr和退出回执保留；公开不复制私有命令定位信息。

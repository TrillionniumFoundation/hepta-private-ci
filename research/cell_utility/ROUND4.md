# 从训练轨迹到可核验结果，哪些条件已经满足

2026-12-24 · [主线审计](AUDIT.md) · [可复现实验入口](recheck/README.md) · [此前证据](ROUND3.md) · [第五轮实测](ROUND5.md) · [链端核验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/719ab343cb0097c7ccbf2ac2ae1bbc25a3db0736/qualification/trajectory-useful-learning/RESEARCH_ROUND3.md)

**当前可用范围是本机自愿接入、影子学习和回放。** 一个用户可以在原智能体继续处理任务时接入本机观察器。不同来源独立授权学习、读建议和撤回。现有证据来自公开模拟与离线宿主，未在真实用户间部署。研究中的可见文本模型与只收结构事件的宿主许可范围不同。尚不能把用户轨迹交换、工具执行、独立有益工作或基础模型列为已交付能力。

## 该由哪个环节负责

| 关键判断 | 已经测到的行为 | 仍需满足的条件 |
|---|---|---|
| 轨迹归属 | [离线 Runner](host/adapter/LIVE.md)回放 1,092 条模拟经历。宿主保持执行权，成功终态才触发更新 | 来源和训练许可覆盖的字段必须匹配，正文和跨用户共享需独立允许 |
| 用户让模型做什么 | [上一轮可见回复](transfer_domain/methods/context/README.md)将测试集调用门命中提高至 85.84%。[方法选择](transfer_domain/methods/selection/PRESERVE.md)在开发集正确给出 4,915/7,666 个调用方法 | 教师前缀固定，不包含自主决策后的状态变化 |
| 实际建议填了什么 | [完整对象](transfer_domain/methods/complete/README.md)最初仅 1,249/5,518 正确。[筛选](transfer_domain/methods/complete/SCREEN.md)达到 89.89% 精度、8.03% 非空召回。[换候选](transfer_domain/methods/complete/EXPAND.md)达到 84.87% 和 10.12%，净分反而下降 | 提议错误成本、拒答成本、真实请求成功以及与用户原方案的配对结果 |
| HIA 如何落地 | [稀疏程序](hia_online/SPARSE.md)原生核验 133,320 个整数输出。[原生读出](transfer_domain/methods/native/README.md)另核验实际模型接口 | HIA 适合固定输入、定点语义和重放。当前稀疏路径耗时仍高，特征提取和拟合在宿主 |
| 直接写权重 | [压缩核特征](gradient_free/hidden_packed/README.md)支持固定表示下的增量读出。[生成门控](generation/mixer/README.md)三轮直接拟合 CPU 中位 25.47 秒，隐层反传 33.71 秒 | 直接解的对数损失略高，测试集固定各半混合更好。其最优性只对未裁剪岭目标成立 |
| 用户和 Cell 增加 | [精确五字节表](generation/COLLISIONS.md)在四条固定路径上随数据增加而改善，原桶法存在反例。[生成基线](generation/README.md)无法稳定利用弱用户特征 | 必须分离新增信息、增加算力和增加身份。未测开放域长程生成和跨教师能力保留 |
| 连接与组织 | [反馈顺序](neuro_joint/peers/gossip/transfer/sequence/README.md)的学习门输给简单分组。[真实记录时钟](neuro_joint/peers/gossip/transfer/calendar/README.md)有 53/372 次全网无资料。[冷启动](neuro_joint/peers/gossip/transfer/cold_start/README.md)收益集中在 15 条记录 | [区间预算](neuro_joint/peers/gossip/transfer/reserve/README.md)限制了最坏损失，平均收益低于预设值。新角色出现和被组织复用尚需等算力对照 |
| 哪些贡献能获益 | [部分识别](transfer_domain/methods/complete/utility/README.md)给出错误成本上下界。[逐组集中度](transfer_domain/methods/complete/utility/GROUPS.md)发现相对净收益只需移除 4 组就可能消失 | 组和历史必须可信，验证数据要独立，必须存在可核对的采用事件，扣除训练、传输、验证和错误成本 |

## 撤回必须沿依赖关系传播

1. 保留固定表示时，可扣掉一份[持有人统计量](gradient_free/hidden_shares/README.md)。若参与者曾决定词典、标准化、原型或校准设置，要[重建依赖](gradient_free/hidden_reference/README.md)。八端字节模型的留端门控中，去掉 3 号改变 0 号的全部 70,676 行特征。只有记录了这些来源才能确定重算范围。
2. [行级撤回](gradient_free/hidden_row/README.md)在持有方保留必要投影，[持久化](gradient_free/hidden_durable/README.md)处理进程中断，[常驻方案](gradient_free/hidden_hot/README.md)只联系目标持有人。离线不自动构成撤回。所有登记与库同时回退仍需外部可信进度。
3. [只读快照](gradient_free/hidden_snapshot/README.md)冷读中位从 2,557 降至 71 毫秒，热读没有一致优势。[四读者竞争](gradient_free/hidden_pressure/README.md)中，旧响应能在新版本发布后送达。约束执行端的[同事务检查](gradient_free/hidden_action/README.md)拒绝了两个过期模拟请求，但不能保证实际外部服务遵守同一提交顺序。

## 从可复算到可计价

[链端研究](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/db7b3356afa4849e06d734025308d0ce73d5501e/qualification/trajectory-useful-learning/RESEARCH_ROUND3.md)可精确复算固定群体的有限贡献，128 条随机路径仍可能完全漏掉微小贡献。等量读取时较早求出次序也可能在等 CPU 下失败。先把新证据与已经暴露的 23,431 个登记项区分，再比较预先指定任务的无该贡献与有该贡献版本。真实执行、独立验证成本、身份去重、跨节点持久进度和回滚都尚需验收。当前研究不修改共识或支付逻辑。

每项结果保留输入版本、预案、实测和失败条件。上表中出现的同一数据在不同对照中重复使用，不能合并成额外独立样本。研究分支与默认分支分开维护。

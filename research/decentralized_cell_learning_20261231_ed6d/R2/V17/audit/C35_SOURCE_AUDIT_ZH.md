# c35 当前源码审计

固定提交c35d156a427628d229815809c625285c86841741，根树16fb3b9a2335ec6dab1c71e10f86d6ed629f71c6，提交时间2027-01-01 07:57:14 UTC。下列结论属于固定截点。

## 完整对象与路径

基底1510daf1e67a322a6983f7b7cd79adb5b3c2487b，增读733个未截断树对象，重建60,945条非root路径：52,348 blob、8,597 tree；含root共8,598树路径、7,124唯一树，Git树身份不匹配0。

元数据逻辑blob大小1,250,580,076 B，不是所有内容已读。相对1510变化7,384个blob路径：新增5,609、修改814、移除961。GitHub compare仅300文件，本次从完整对象闭包计算差集，未把截断compare当成全仓。

JSONL12,218,052 B SHA256 9d811d5c791b82b07d9c3c1661b7fade2866d66362e632d80baf44fa17750368；树检查2,077,072 B SHA256 629fc3335f848bc3b17e897312de1cc66b476456eeb32fed99830ce859127433。基底清单、原新树响应、核验器、输出、终态保存于完整归档。ahead2026包含既有HIA历史合并，不等于2026次新实验。

## 26件 hepta-cell-roles 全文审阅

全部26源/测试/manifest已取得完整内容并核字节身份。11角色是现有owner的薄适配层；没有在该crate新建runtime、存储、调度或采用权。

| 对象 | 实际职责 | 不能由此推出 |
| --- | --- | --- |
| Representation | 校验NeuronRuntimeOutput、signals/checkpoints/ppm，接原ModelPort | 通用encoder已训练 |
| MemoryRead/Value/Predictor/Evaluator | 规范真实执行owner回执，保留synthetic标记和DENY_ALL | 适配层本身完成学习 |
| Learned runtime | 绑定真实输出与非空实际状态字节 | 用digest代造合法状态 |
| Decision | Q32总概率、唯一候选、选择正概率、完整版本绑定 | 结构校验等于外部认证 |
| Router/Communication | 委托CNS | 自动生成组织 |
| Planner/ActionProposal | 接既有taskflow/intuition | 新的副作用权限 |
| Plasticity | 编辑回执、代际、回滚及拒绝授权检查 | 自动采用或评价者认证 |

QualificationHarness调用owner的reload/step/fault，并与独立评价回执连接；回执没有accepted/retained/production位。target-host来源标签不是认证，两个ID不证明两个实际独立运营商。metric/split/planner若干文件只是重导出统一Types合同。测试含夹具与真实calibrated函数，但不能称自然用户轨迹训练已完成。hia-native feature转发六crate不等于native执行资格。

## 三份 Circuit 实现全文审阅

circuit_v2.rs（d313c56cc3860a71cd486fd59b943eb4bd7df3d7，71315 B）、circuit_v2_recovery.rs（e515b3827963c4dc82c3f2390347711e18de0da6，6498 B）、cell_circuit_route.rs（fb5986c9de97e1a3f2b24b7363a44b9e8cd76d3e，10511 B）。

CircuitV2是SQLite持久化的顺序activation执行图，每次完成选择一个后继。Join校验至少两个唯一输入回执，不代表调度器已实现并行训练。定义上限为256节点、1024边、每节点64端口、256能力、1024轮、65536激活、256join receipts；是每定义限制，不是全网络Cell上限。

相同轮要求DAG，循环边须显式delay≥1；校验端口schema、入口可达、非出口出边和出口无出边。Decide在副作用前保存候选/模型回执/选边，效果仍属原TaskFlow权限。精确完成重放可只读返回，新写仍需live lease。有限轮数不证明成功到达出口，也不证明数值收敛；源中没有rho(C)<1门。

过期claimed activation恢复要求更高generation、非递减epoch和原输入绑定，查询原owner；UNKNOWN不被重置成Ready擅自重执行。数值route实际调用router CellHead与被选head，保留encoder/generation/宽度、共享feature/input/request/roster、abstain及margin条件。它没有证明潜表示对齐、路由泛化或自动拓扑生长。

## 新研究结果文档的审阅

以下属于固定仓库结果文档内容审阅；本段没有独立回收所有科学原包或重跑，不能与本轮已回收全部原件的EM/HIA相混。

- 共同prior、条件独立新证据可融合；克隆非独立。先融合再传播的二值结果65/82不同于错误的endpoint融合1369/1538。
- 整数odds结果报告18主任务与18独立参考、21677策略、750检查；成本变化可改变策略而初始分数相同，不能只看一个value数。
- T64 count报告48VM、48admission native、24owned native、1个code owner采用与24完成journal。B3/B5业务owner仍未闭合；code lease不等于完整消费。
- Gaussian/Stieltjes报告10规则、204隔离根、408精确矩界、3374正交检查、20拒绝；33点理想规则可精确积分至65次，但F64后继filter和端到端费用仍需独立验收。
- 分支架构报告保留多轮六组未达完整收益、延迟未通过等负面结果。移动端旧4092参数HCSN曾有真实QNN/HTP调用，新316状态路线仍有device finalize失败；旧成功不能转授新模型。

目前已有数值Cell、有限塑性内核、事件来源、执行图和恢复骨架。共同语义/表示、真实新反馈、同预算跨源收益、并发版本协调、实际采用后的消费与多运营商结算仍是主要缺口。HIA能承载已定义热路径，不能替代这些条件。

全路径身份、逐件源码审阅、结果文档、实际执行与产品资格分别记录。52,348 blob没有全部逐行语义审阅；完整清单明确公开范围。

# 原目标的实质门槛与证据状态

此表记录明确的闭合条件，不以任务运行时长、测试数量、Cell 数量或文档页数代替原目标。源码 inventory 说明实际读入了哪些字节；它不代表整个仓库每一行都已经语义审计。所有绿色结论均限定到对应 source/profile，未执行的组合不借用旧快照的结果。

更新时间：2026-12-02 13:20 EST 附近的当前会话检查点。后续提交应保留原失败与未知状态，不覆盖历史证据。

| 门槛 | 当前证据 | 状态与尚需闭合的具体边界 |
| --- | --- | --- |
| 固定特征、真实 one-hot 的无 BP head | ActionOnly 320、共享编码 324、native Q24 证书 329 项原生资格，见主 README 的 exact heads | **限定数值机制已验证**。不能据此推断 encoder 已学会语言/推理，或跨 owner/current run 可合并 |
| Native Q24 目标证书 | 实际 evaluate、完整 row/feature/generation 绑定、保留 tail、向上误差界；329/329、Clippy/fmt，source `6778e7d…` | **该 profile 闭合**。仅同一训练前沿的有界成功 head 比较类；不认证原始数据、未见效用或新 feature operator |
| 一次真实 encoder 被多 head 共用 | 数值 batch owner 已验证；持久组四项新增 SQLite 控制与 Automation 136/136 通过 | **部分完成**。发布 `5051a371…` 的真实 Agentd 三项新 owner 控制未运行，最终 lint OPEN；backend 冷恢复 quiescence 和跨副本唯一性仍需独立协议 |
| 工具结果与实际执行关联 | `e6bec509…` 的原子 Inserted receipt 修复、Gov 5 项和 Core handler 1 项真实控制；fmt 完成 | **部分完成**。Clippy 已知超时；后续 provider origin 组合尚待原生执行 |
| 模型请求 → physical attempt → 输出 item → 工具执行 | A3 从真实 normal/Lite/WS 请求和流 mapper 保留 immutable origin，Own provider intent/receipt join；静态双 mapper/逆序路径已复核 | **源码准备完成、原生 OPEN**。host assertion 不是外部模型的远端签名；metadata 还不是可训练 row |
| 可学习的因果状态和 teacher target | 发现真实 CellObservation/WCP activation 尚未绑定同一 provider attempt 的 pre-send 状态；旧 SharedReplay 走 terminal-value 家族 | **OPEN**。不得以晚到的 current snapshot、request hash、伪造 propensity=1 或 tool success 替代当时 state/teacher/action/value；直接工具种类 proposal 仅是受限中间层 |
| 原 owner 的生产 Replay 许可 | 新精确 proposal/ticket/FinalUse/effect witness/SQLite 原子终态路径；9 项新增原生控制在 `79007f6…` 全通过 | **部分完成**。全包 295 pass/1 旧迁移期望 fail/7 原有 ignored；严格修正已写但尚无后续资格；真实用户同意 issuer 和当前性服务仍需接线 |
| 可恢复的 Memory owner | “active pointer 读回未知仍保留候选”两项新实际文件系统控制通过 | **部分完成**。publication 前再验 authority 的 9 行修复待运行；compiled oracle 15→16 的认证升级没有实施；总 row 上限与单 lease 容量不相容已定位，不能仅放宽 schema/current-cut oracle |
| 用户增加后仍能累积学习 | 已证明固定语义下 data moments 可加、prior 一次；分箱构造给出条件一致性；长期 precision state 正在推导 | **数学路径可行、生产 OPEN**。当前 V1 共 256 行/64 非 bias 特征、full-parent/current-scope 绑定；不能删上限或重贴 generation 冒充跨用户/长期协议 |
| 生长出有用的 Neural Circuit | 正交候选生长的闭式增量与七组精确控制；排除重复列/缩放假创新、量化失正交和秩不足的全域误判 | **建设性推导已验证、接线 OPEN**。候选真实计算、信息重放、feature ABI、代次失效、保持与独立采用仍需实现和实际评价 |
| “综合其他模型长处” | 可以学习被观察的 conditional teacher 行为；分箱证明只针对这种固定标签分布 | **OPEN**。teacher 分歧没有外部真值/效用时不可直接判断谁更好；现日志缺未选动作覆盖。需要真实任务上的独立结果，不能只蒸馏多数选择 |
| 独立 foundation model | 当前有界 readout/固定表示与受限 tool-kind 监督不能等同全 token/参数/长程状态生成 | **OPEN**。在外部 teacher 不参与推理的预先声明新任务族上证明能力、保持和资源曲线；用户数和并发数不是此结论的充分条件 |
| 有用性奖励 | 已有条件序贯检验推导、实际成本/账本与跨用户来源审计 | **OPEN**。须真实独立评价、全局候选/贡献去重和预算、有效当前性、抗复制/Sybil 与真实资金规则；training loss 或残差证书不自动触发 learning reward |
| Chain 实际服务与共识资格 | 保留原四秒、16 workers、cold=0 等要求；当前主机缺规定父 cgroup，未进行无意义 Node 冷构建 | **OPEN**。真实 Node/物理条件/finite_target_met 必须同时达标；组件 Cargo success 不替代此门 |
| HIA | exact PR 949 清单：433 components、432 有限 native implemented、1 candidate；所有 Node integration false、九个 whole-project gates OPEN | **可用作受约束计算语言的架构判断**。不是 BP 消失、Node 已投产、自动拓扑或训练加速的证明 |
| 低浪费的原生资格执行 | Memory gate 后缓存目录存在，下一门前三目录消失；只读 lstat/metadata 给出精确窗口，保护拒绝发生在 Cargo 前 | **基础设施 OPEN**。删除者/机制未知；不得继续把冷编成本当作训练进展，也不得把 preflight 拒绝记成测试失败或通过 |

## 最小端到端闭合链

1. **真实捕获**：从获准使用的 agent 发送边界冻结实际状态表示及完整动作语义，将同一 physical attempt 的实际 item/执行结果绑定回来。工具种类、工具参数、最终任务结果分别定义监督；不可用项明确缺失。
2. **独立资格**：原 owner 对确切 purpose/consumer/artifact/source revision 授权；训练前检查当前性，保持历史事实与当前许可分离。若只有本地主机断言，协议不得把它变成已验证的远端 teacher attestation。
3. **受限学习**：同一固定 feature ABI、初始 prior/目标、真实 disjoint events 进入精确数据统计；每次更新在实际数值语义下验证。更换表示或初始目标必须显式创建新问题并重算不能传递的量。
4. **独立收益**：冻结候选后，在未参与 feature/参数/结构选择的新任务上测真实结果、原能力保持和完整成本。只有静态 teacher traces 时，声明为 imitation；没有动作覆盖时不捏造反事实收益。
5. **实际采用与信用**：先持久确认原执行及评价，再由当前 owner 单独采用；唯一贡献身份和奖励预算不能因新 head/Cell/cohort、数据库副本或 retry 重新获得。未知执行仍为未知，不能改 key 重派。

工程控制可以按固定 source 与有限测试闭合；统计和模型能力结论必须取得其各自需要的证据。任何一层保持 OPEN，都不能把整条链宣布为已经实现原目标。

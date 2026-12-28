# V49：实际结果与继续修复的位置

本目录把已经独立审阅的 149 件候选原件与 root 后续观察一起发布。`ROOT_STATUS_DRAFT_ZH.md` 保留作者冻结时的原字，其运行状态是历史截面；请按本页及 `root_increment/` 阅读后续状态。原草稿的理论讨论仍然有效：当前证据支持条件成立时的局部控制改进，并未得到全局多模态最优模型。

## 已取得的实际结果

- 三臂 shared-W R2 保存态读取器全部通过，每臂完整核对 2,521 个 typed captures。root 另对三个完整归档逐成员完成 CRC、EOF、SHA 和原文件一致性检查，共 7,714 个成员；核验结果在 `root_increment/ARCHIVE_CHECK_RESULT.decoded.json`。这项通过确认已有结果来源与完整性，保持原来的 HOLD / HOLD / ACCEPT_IMPLEMENTED_WORD_ENDPOINT 决策。
- 基线角、使用新控制但保留旧硬评分的混合角、实际新端点角，三个严格区间计算的 normal 均已经成功终止。每角调用固定数学核一次；混合角是归因用反事实，不是可采用的模型。完整三角归因仍在独立归档绑定后继续推进。
- Agentd owner 门实际通过 12 项。随后完整 Agentd 门的结果为 334 项中 326 通过、3 失败、5 超时、另 6 跳过。三项失败的日志明确指向缺少 `codex` 二进制；其余超时继续按真实 fixture、跨进程调度和生命周期核查。owner 的通过不代替完整门通过。

## 本轮发现并正在修复的 blocker

| 范围 | 实际状态 | 下一步具体修复 |
|---|---|---|
| strict saved reader R3 | 失败于 event 原字映射，归档完整保留 | expected 的 rho/kappa/amplitude 键恢复为原合同的 rho_f64_le/kappa_f64_le/amplitude_f64_le，并审后续合取 |
| retained GC 三路线 R1 | 失败于 KeyError cubic_intervals，完整失败归档保留 | 显式接受并验证数学核完整计数 ABI，保留未知字段、类型、非负及零字段检查 |
| Agentd R4 完整门 | 3 失败、5 超时 | 补精确二进制构建依赖；保留原断言处理 fixture 与多 fleet 资源竞争 |
| FULL94 原执行 | 最后实际观察仍在运行 | 保持原任务、预算及输出；继续读取实际终态 |
| FULL94 cache qualification | 源安装完成，资格执行尚未完成 | 使用固定已关闭 lane 的原保存字节执行完整对照和拒绝控制 |

## 结论与证据边界

NDU-only 规则按当前 J 的严格增益接受，不自动保证四种质量指标分别不下降。动态权重、硬质量下限、随机策略梯度与分布外评估仍是整体训练方法的独立要求。局部 HIA 数值通过、保存态读取通过和工程缓存资格各自回答不同问题，不能合并宣称全模型原生执行、性能收益或全局最优。

三角归因采用 A = V11 - V10、B = V10 - V00 - saved_dot、C = actual_F64_delta - (V11 - V00)。B 暂不能直接命名为曲率，C 也不能直接命名为普通 IEEE 舍入误差；必须按实际端点定义、硬评分与运算语义解释各项。

## 发布完整性

149 件候选已逐字独立核验并上传不可变 Git 对象。`publication_review/UPLOAD_INDEX.json` 保存原候选与原始上传回执的映射；`ROOT_PUBLICATION_DELTA.json` 明确唯一格式转换：对 EVIDENCE_INDEX 去掉字符串外空白，所有 JSON token 字节保持不变，原版完整保留在候选原 ZIP 中。新增文件与原快照分开存储。本发布未改旧数值、旧失败或验收结论。

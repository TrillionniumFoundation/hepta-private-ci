# 失败驱动局部编辑：正式核验与两阶段 Session 组合结果

本报告更新数学初稿中“尚未执行”的状态。冻结源码、目标、候选、原失败记录、评分和尝试预算没有根据结果修改。此前离线导致丢失的 14 项 controls 完整 RESULT 仍未恢复；其真实退出 0/14 passed 工具回执保留，不重跑补造。

## 1. 正式候选首次独立核验

源为 e429826b97da28a597ee17e7d0985e0ec5900afb 中未改变的 225 行 finite_oracle；候选及合同为 072acb1cdf7327b6910c470a22f63627cca660a2。恢复后的 22 个源/输入文件全部重新核对 Git blob 和 SHA256，先记录 RESTORED_EXECUTION_FREEZE.json，再开始运行。

- 首次正式核验退出 0，wrapper wall 0.17644053799449466 秒；没有重选权重。
- 全部 5,184 个存储赋值中，8 个满足目标及保护合同，最小 L1 为 4，达到最小值的赋值唯一。
- 冻结候选就是该最小解；4 个数字改变，完整 144 输入检查通过，其余 143 输入的整个 Step 相同。
- point 字节、守卫、初态和其它列保持；输入与审阅源码前后 hash 一致。
- 这次检查没有导入生产求解器、Model 或旧 differentiate_recovery，也没有把旧四参数差分当成 oracle。

原件：[RESULT.json](evidence_local_v1/formal_oracle_attempt1/RESULT.json)，SHA256 4e7af91fd8ec2a3f9d7742ea8fdf330335ee895b882cf48665fe2b9c9e878e16。

## 2. 两阶段组合面板实际执行

面板在新候选字节被独立评测读取前确定：两目标严格依赖，每阶段最多两次尝试；工作流共享预算 2/3/4；两个阶段各自预定 0/1/2 次明确非派发。共 27 个语义合同、每个两组新对象名称和坐标，因此每臂 54 个有限工作流。三臂合计执行 162 个评测 episode，不能称 162 个真实用户任务。

运行使用固定 Model.loads 和真实现有 Session；直接控制臂复用已有独立 DirectReference。执行器只按当前真实目标 uid、原观察对象和严格内部坐标判断效果；不从 controller 的完成输出生成成功标签。每个 Proposal 先扣全工作流预算，即使随后被明确抑制。下一阶段只有在上一阶段真实效果与完成状态一致、无 pending、且还有预算时才建立新 Session。失败不会重建同一个目标。

| 臂 | 工作流数 | 完成两阶段 | 总尝试 | 新建阶段 Session |
|---|---:|---:|---:|---:|
| parent | 54 | 6 | 72 | 72 |
| candidate | 54 | 16 | 132 | 84 |
| direct | 54 | 16 | 132 | 84 |

候选相对父模型没有任务完成回退；相对直接控制器，所比较的任务级行为投影无差异。该投影包括完成状态、完成阶段数、总尝试以及各阶段 cap/attempts/completed/failed/pending，不把不同 session/model 身份声称为相同。每条 action 的独立 uid、frame 和 geometry 仍单独核查。

### 共享预算细分

| 共享预算 | 父完成/18 | 子完成/18 | 直接完成/18 | 父尝试 | 子尝试 | 直接尝试 |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 2 | 2 | 2 | 24 | 36 | 36 |
| 3 | 2 | 6 | 6 | 24 | 46 | 46 |
| 4 | 2 | 8 | 8 | 24 | 50 | 50 |

预算 2 的子模型没有增加任何完成，却多用了 12 次尝试。因此“单步修复成功”没有成为所有预算下的净收益。整个面板完成增量为 10、尝试增量为 60；若单位完成收益为 1、每次尝试成本为 c，仅这两项组成的平均差值是 (10−60c)/54。严格正增益要求 c<1/6；这不是实际 tariff，编辑、资格、观察和运行费用还未加入，不能作为全局 NDU 采用证明。

## 3. 独立审阅、身份与原件

组合 runner 首次退出 0，程序内部面板计时 0.3288228279998293 秒，含启动/导入的 wrapper wall 0.8430581159918802 秒。独立离线 grader 首次退出 0，wrapper wall 0.8462775100051658 秒；它不导入 Model、Session 或求解器。所有源码、模型、协议和 trace 前后身份相同。没有模型/目标/阈值修改，没有应用执行，没有新的 native 调用。

离线 grader 核对真实世界阶段推进、反馈因果关系、pending 不重复派发、目标 uid/geometry、跨阶段预算扣减和完整三臂矩阵。status=verified 表示这些审阅成立；任务净收益另按上文费用合同讨论。

| 原件 | 原始字节数 | SHA256 |
|---|---:|---|
| composition RESULT.json | 79817 | 419fd3ae459182953c8e38ccc13b6a5d98c1ac932685761bf142a40bb9872859 |
| composition TRACE.jsonl | 2221201 | 9d76f4fdd09a707693389e3444438aab1270ca178e8e0ee02f9cb74206adfa41 |
| independent grader RESULT.json | 1253 | a06e0799c200ea55ee63e91fd1f707064ea78d1682fadc58a3d2c390705e69b4 |

完整组合原件以逐文件 .gz 保存于 evidence_local_v1，含原 stdout、零字节 stderr 和 argv/退出码/计时。COMPOSITION_ARCHIVE_MANIFEST.json 同时给压缩与解压后 hash；解压恢复原字节，不能把压缩包名字当成新的执行。独立 grader 原件为 [RESULT.json](evidence_local_v1/composition_grade_attempt1/RESULT.json)。

根代理另行完成的 cold native 全 Step 资格使用它自己的源/库/回执；本面板的 native_calls 为 0。静态布尔全域一致性、真实 HIA 单步消费、此处真实 Session 组合消费是不同证据层，不能累加为独立应用样本。

## 4. 真正闭合与剩余边界

已闭合的是：可信既有失败投影 → 显式目标/保护合同 → 复用原有限求解器生成候选 → 独立存储穷举证明唯一最小性及 143 保护 → 冻结候选在新合成两阶段任务中实际被现有 Session 消费 → 独立世界/预算审阅。

它仍然是有限、明确外部目标的局部知识编程。没有证明任意未来任务保持，没有新的自然语言/视觉知识获得，没有 live Rust owner 参数迁移，没有设备 authority、持续学习预算或全局 RSI 采用。原 Pair exact-clone 仍只接受同数值模型，不能借本测试把更改后的权重塞入旧 checkpoint。

第一阶段原始数学稿保留在 [FINITE_EDIT_PRESERVATION_AND_ADOPTION_ZH.md](FINITE_EDIT_PRESERVATION_AND_ADOPTION_ZH.md)，其中最后的待执行状态是停线时快照，由本报告更新。原操作失败与证据缺失不删除。

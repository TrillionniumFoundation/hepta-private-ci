# 原生 Workflow 九类组合资格协议

## 冻结与范围

这是新 Workflow 接线的第一次资格计划；本候选未执行。
生产 owner 使用已审 `549122ec23e20b3440e0282fae69d361e8669b69` 的 315 行原件，不再修改。
原 Session 通过证据为 `15a7d6564c66e8fc698cec99e0c4d0e97634024a`。
只复用原 integer 两包和同一 point image；没有新编译、权重修改或应用动作。
旧 point 4716、Session 11 和数值 Workflow 22 面板不重跑。
精确 case 名、常量、计数和限制同时冻结于 QUALIFICATION_PROTOCOL.json。

## 九类有限输入与预声明调用预算

| 类别 | Program transport | Point transport | 注入 |
| --- | ---: | ---: | --- |
| 父到子，两个阶段正常 verified | 6 | 4 | 0 |
| 子恢复一次后交父，共享 total=3，下一阶段 cap=1 | 8 | 6 | 0 |
| 初始 budget 不足；以及恢复后剩余数小于未来阶段数 | 3 | 2 | 0 |
| future Point 完整模型错绑；future Program 权重错绑 | 0 | 0 | 0 |
| pending tick 后 uncertain，保留原句柄并停止 | 4 | 2 | 0 |
| pending timeout 与 workflow deadline 两个固定分支 | 4 | 4 | 0 |
| 反向时钟、同 revision 变帧、future frame、错型帧 | 2 | 0 | 0 |
| 第二轴返回拒绝，第一轴真实完成但不发布前沿 | 2 | 2 | Point 1 |
| verified 后未来 start 拒绝，再显式重送同一反馈 | 8 | 4 | Program 1 |
| 合计 | 37 | 24 | 两类各 1 |

因此预声明真实 Program 返回为 36，真实 Point 返回为 23。
这是执行前按固定调用序列推导的期望，不是已观察到的结果。
transport 计数包含明确注入返回，不能全部改称真实 native 次数。
每个场景使用自己预先绑定的两个 backend 对象；库 image 可按既有 loader 缓存共享。
这是一个冷 OS 资格进程里的多次绑定，不声称每个对象都重新开启冷进程。

## 参考与独立验收

默认 None 的数值 Workflow 用作配对执行参照；它与原生路径共享原 owner 控制逻辑。
因此配对相等只证明接线一致性，不单独充当 owner 算法的独立正确性证明。
额外验收依据是执行前规定的状态、预算、stage 顺序、句柄关系和逐场景调用次数。
完整 Snapshot 除新生成身份的有检查重命名外逐字段比较；先核 stage/session/提案绑定关系。
point 同时比较连续 float 值与两个 binary64 原字节，不引入 ULP 或经验容差。
所有故障前后在同一 owner 上直接比较完整 Snapshot，并检查原 pending 对象身份。
新 qualifier 不导入编辑器求解流程，不选择或调整权重；有限目标由外部合同提供。

## 两种真实成本保留边界

第二轴故障时，Program 和第一轴已真实返回；前沿不提交，attempt 不扣，但计算成本仍记。
未来 start 故障时，当前 verified 的 Program 已真实返回；整个 after 尚未发布。
原 pending 和空 completed 仍在，不能称 verified 回执已持久保全。
随后撤销注入，显式重送同一合法反馈；重复 Program 计算单列计数，再完成后一阶段。
该探针没有重放物理设备动作；所有反馈真值由本资格的固定输入提供。
本阶段不接共享资源预扣 owner，proposal 预算不代表失败重试的总计算上限。
资源证明见原 WORKFLOW_COMPUTE_BOUND_ZH.md；持久恢复和跨进程一致性留在后续合同。

## 来源身份与一次托管入口

保持原 23 项 Session 锁和原 22 项 Point 准入记录，不修改旧 runner。
旧 prepare_hosted.py 只物化原包；新 runner 另复制 10 项原 runtime 加新 owner 到独立目录。
WORKFLOW_SOURCE_LOCK.json 明列原包、原准入、旧锁、新源码及这 11 个实际执行 runtime 文件。
源 HEAD 必须为 PR 实际 head，源码保持 clean；新锁字节还须等于该 Git commit 内原件。
新锁本身不自授予 image 信任：原 ROOT_ADMISSION SHA 固定不变，仍独立约束 point 包。
前后分别记录 repository、new source、legacy inputs、point、legacy runtime、new runtime 和 authority。
单个冷子进程只执行本九类；stdout/stderr、PROCESS、所有失败或部分 RESULT/TRACE 均保留。
NumPy 固定 2.3.5；任何首轮失败均保留，不自动重试、不调整常量或容差。
新工作流只准 PR8951、same-repository、run_attempt=1、before=058369… 的 synchronize。
旧 point opened-only 和旧 Session before=1431… 条件不改；不触发其资格。
所有 source/协议先交根代理审阅；根代理决定一次正常 CAS，本文作者不移动 ref。

## 可作出的结论

若首次资格通过，可报告这两个冻结模型及这些有限轨迹上的原生 Workflow 接续。
owner 仍是 Python，输入仍是人工构造的 typed Frame，不是新感知能力、真实 UI 或全模态 foundation。
冻结范围之外的环境反馈、持久化、跨机设备效果及长期 RSI 净收益不由本资格推出。

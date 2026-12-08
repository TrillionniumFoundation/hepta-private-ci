# 真实 DEV 的原件准入与独立执行入口

预冻结 PROTOCOL 的完整 SHA 为 f620881fc984e3056e09135d25a602d54363069003d5d365974fbd62ce51539f，远端协议分支已精确读回为 0d7e65ba8b0c6f40904aef9cf97b9671d06676e7。
本阶段只实现和验证 IO 边界，未调用 execute_attempt，新增候选执行、模型前向、校准拟合均为 0。

make_plan 绑定完整递归源码、runtime、原四 core pins、53d 原字节及三个完整 v3 event。事件只引用上游源码/runtime/population/specification 身份，最终 attempt、结果和 checkpoint 不回流进事件身份。
采样使用有上限的无偏拒绝抽样；每次采样先生成完整原始字节、索引、有序输入与 program/event，随后 write_record 以 create-only + fsync 保存。validator 精确重放取样并拒绝 bool/int 混同、额外字节和顺序改变。
execute_attempt 只能读取匹配原协议与当前源码/runtime 的完整 attempt，执行两份预注册公开源码之一；expected 来自分离的整数分段公式，actual/expected 均带精确 builtin int 类型。
admit_original 先读完整原 attempt 与 execution 的字节 SHA，再检查独立进程返回中的 attempt、PLAN、source/runtime、PID、调用计数、逐输入 SHA 与 expected。生成的新 receipt 不能仅凭两个 origin 字段自证。
失败退出、超时、解析或关联不成立保留为 unknown suite；没有完整正当记录时不生成成功标签。内容与原进程回读关系仍没有 source owner/native 认证，故仅 content-bound。

4 项最终单元测试通过，耗时 0.110 秒。它们使用旧已保存公开真实值构造明确的 IO fixture；这些 fixture 不是新 execution，也不是对旧历史 suite 的追认。下一阶段将实际运行5个suite与3个状态worker，保留全部成本与失败。

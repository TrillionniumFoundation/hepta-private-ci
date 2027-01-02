# 双 cell 门控与显式 context 的独立桥接

新文件 `composite_context_owner.py` 保持已冻结的 410 行原 owner/验证代码不变。门控来自独立理论模块 `phase_context_gate.py`：两个原 `Model` 各自消费同一普通观测，使用各自返回的 evidence 更新潜在 cell 的后验概率。调用者的 context 只管理状态归属，不作为潜在 cell 标签。

## 工件与身份

门控工件是规范 JSON 描述，绑定有序两份实际 F32 工件 SHA256、两份模型权重 identity、固定中性先验、原模型源码/runtime、gate 源码/runtime，以及 latent cell 在一个 episode 内固定的语义。它不是单个 25-F32 模型。当前桥只接收固定先验 `(0.5, 0.5)`，不会依据已知任务结果调参。

冷启动顺序为：检查源身份；读取两份规范 F32 原工件；构造门控；要求构造后的完整 composite descriptor 与显式传入字节完全相同；再生成含 owner/bridge/gate/model 源身份的复合 runtime digest，建立 context registry。

为复用原 owner 的方法形状，私有 `_GateView` 将 initial/observe/forecast/checkpoint 直接委托给门控，dumps 返回 composite descriptor。原 token 字段 `model_id` 在这个明确命名的 bridge 中只承载 **composite gate_id**；结果和文档均显式标识其语义，不把它称为单模型权重 identity。原工件仍各自保持原来的 model identity。

该桥没有导入外部 checkpoint 的接口；门控的 restore 校验只能检查状态的内部一致性，不能代替真实前缀来源。owner 的 context/epoch/stream/revision 检查仍然必要。owner 使用进程内锁，没有声明分布式共识、持久 journal 或 Rust 原生接入。

## 固定重放

仍使用前一阶段冻结的 12 段窄历史，输入 SHA256 `5dfb28cf253e0348bd92ecc3e3ed614e0e330d15abd595d858a2dc769f4e75ba`。两个 caller contexts 都绑定同一个双 cell 门控，每段历史在两个上下文都执行；没有根据 A/B 来源选择 cell。直接门控计算与包裹在 owner 内的门控，逐事件比对完整 checkpoint 与 evidence，逐终点比对整个 GatePrediction。

机械检查还包括：即便两个 context 的 composite identity 完全相同，改 token context 也必须拒绝；延迟重试不能重复更新门控；有序两工件颠倒、单模型工件冒充 composite、改变 prior、改变源码 identity、要求以外部 context 充当 cell 标签均必须拒绝。原父、候选与原 `NoUpdate` 文件仍保持字节不变。

这些重放都是已评价数据上的实现验证，新增独立样本为 0，没有新质量门。最终 terminal NLL、尾部保持、跨未知任务的收益必须由另行预冻结的任务评价处理。

## v1 身份保留与未执行说明

最初冻结的 composite v1 使用 gate 源 `aa1b5cd4…`，只完成构造与工件身份记录，尚未运行任何 gate observe/forecast。独立审查随后发现该 gate 的 checkpoint 内部后验/evidence 一致性缺口，故保留 v1 协议并将其标记为未重放即被替代。新 gate 修复后使用新的冻结目录和身份，不覆盖旧记录。

共享盘耗尽曾使首次 bridge 写入留下 0 字节文件。代码在本任务 `/tmp` 中完成，空间恢复后逐字 SHA 核对回写；失败事实与原空文件保存在 `failures/`，没有修改原 owner、模型或任务结果。

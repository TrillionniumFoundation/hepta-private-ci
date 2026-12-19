# ROOT：实际 F32 结果接入 Cell 的应用审阅

父提交：f430cbd333d46f53f505372a935e78e062937b0c。

本提交把已存在的 F32WordStemOutputV1 接入现有 enter → infer_with_clock → decide → commit 调用链。完整有序 mask、观测时刻与期限、剩余期限，以及有界 decoder/context/prefix 的真实整数特征进入同一 control request。

ROOT 全文审阅新生产模块 302 行、测试 279 行、合同 59 行与独立审阅 41 行；正常 Git 核两新路径为 404、lib 原像为 6bc636e122500197b1ce7e5107aa70d43f231bf4。两处 lib 改动双向逐字重放，完整 patch 重建两新源相同，三 Rust 合计 +585/−0。

生产模块不超过 500 行。五项新测试覆盖实际 journal/witness 重开、pending 只读恢复、同向量消费、精确宽时钟/optional bytes、旧布局/错 frontier 拒绝；这些源码尚未编译或运行，fixture latency 不记为真实模型测量。

辅助整数编码保持有限输入的可区分性；完整原 F32 words 仍保留。剩余期限属于观测时点，后续 owner 实时时钟继续准入；它不是后续媒体 effect 的自动许可。DENY_ALL、原能力与 pending 约束不变。

更深层未改 owner 的证据范围引用独立审阅 6e2e1640c4c97e7c438fab5088c63253cb295861。ROOT 不以该引用冒称本次重读其全部源码。原 queue 写失败可能掩盖 native 错误，另一小修正在处理。

仍需真实 producer/fact owner、相应布局 head 训练与校准、decoder/effect 接线、自然任务收益与一般 NDU 充分状态证明。旧 16 维研究模型和 20 维 stem 的既有结果不覆盖新 profile。

181 行有限输入/时钟数学补充已审阅，因单提交范围另行保存。本提交后需要固定新 source 的普通工程门；旧运行结果不外推。

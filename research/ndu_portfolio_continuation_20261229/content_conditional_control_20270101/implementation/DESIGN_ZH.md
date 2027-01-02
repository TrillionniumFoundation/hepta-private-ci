# 内容条件响应接真实 owner：实现范围

本增量将现有 past-only 经验条件律与最新 critic 元数据合同，接入已存在的真实 `JointForward` / `JointOwner`。它复用原 image、video 神经适配器、四轴预算、持久模型快照和 outbox，不新增一个只在 progress 上运行的动态规划例子。这里的四个持久成员是 controller、decision、image、video；当前资格路径没有 text 或 speech 内容模型。

## 已实现的连接

1. 用真实已准入的 controller+decision 两张 ticket、完整四成员 epoch/revision/state/binding 和原始 past 字节形成查询。当前捕获的整数内容特征须从这次真实 past 字节重新导出；metadata 不能代替该核验。
2. 版本绑定 task/profile/价格、原模型、21 个 train capture 的经验银行、source、特征 schema、请求及 owner bindings。新 backend 只接受 `TaskPreferenceManifest.from_frozen_catalog(...)` 的原 profile/价格；自洽修改 rho、beta 或价格的另一任务也拒绝。
3. 复用原 cell estimator：排除查询 capture，保留每个其他 capture 的四个 video 误差配对；image 使用原 cell 均值点。对合法的十个前缀计划，调用原 Decimal reference，以 90 位精度得到完整计划值和每根残差。该经验律没有已证明的真实条件误差界。
4. 完成后再次真实读取 past 并核验四成员新鲜度。两次读取及主机用时均记录。响应只携带 `DENY_ALL` 元数据；实际执行仍须通过 owner 的新 admission。
5. 计划和 controller 引用在同一真实事务中提交。随后八个槽逐一检查实际模型进度、剩余预算、已花 owner 操作，再调用原神经 adapter。每次记录 successor、输出内容摘要、真实保留费用与当前 owner frontier。
6. 第一个模型槽在 SQLite 已提交而调用方未更新本地状态时，独立子进程真实 exit 77。新进程只取得元数据、原权重和 owner DB，不取得 raw IMAGE/PAST、train bank 或 predictor；经原 `JointForward.restore` 提升四成员 epoch 后继续。旧响应不能当新 epoch 的 fresh response，旧 owner ticket 也实际拒绝；已提交的计划可按新 frontier 继续。
7. 从真实 outbox 重放两次，核对输出字节、状态、预算与新增模型调用；本地 ack 必须 true/false。没有外部送达确认。

## 新 Decimal backend 的边界

三个原回执指出的 native 二进制位置均实测缺失。本增量不更换旧 native pin，也不继承其 interval、认证 gap、work 或算法身份；它是新 source/objective identity 下明确冻结的 Decimal reference backend。

运行接受两个预观测的 exact CPU Python/Torch/NumPy 元组，优先可用 Colab。实际版本进入回执；正常与恢复仅在本轮同一个环境内比较，不能从原模型/银行 SHA 相同推断跨版本数值相同，也不继承旧数值资格。

每计划八根，十计划共八十根；选中计划再加共同 setup 外层一根。每根固定 280 次二分，含两次 bracket 和最终 residual 检查，共 283 次 residual 调用。总共 81 根，setup 价格事先包含自身这根：
\[
F=1{,}000{,}000+81\cdot283+3\cdot100{,}000=1{,}322{,}923\ {\rm ticks}.
\]
完整 setup 值为 `H^{-1}(V_selected-F/10^10)`。这个固定工作定价不存在依据结果再修改收费的循环。该 ticks 价格是预声明的实验规则，并非经过标定的硬件全成本；I/O、模型装载、SQLite、序列化、wall time 与 storage 单独报告。

实际选择按各 Decimal 值转为 binary64 后的最大点值，目录次序打破并列。不同 Decimal 值可能舍入成同一 binary64；没有宣称实数严格 argmax 或区间证书。残差界只限定此固定数值计算，不给经验预测补上统计校准。

## 当前仍未实现的原目标部分

本次仅在生成前基于真实 past 条件化一次。生成的内容摘要供审计，不会被再喂入原 cell bank 冒称后验更新。当前调用同步阻塞；没有在线 pending-age 生存信息策略。详见相邻理论稿 `../theory/PENDING_RECEIPT_INFORMATION_CLOCK_ZH.md`。

真实多轮内容反馈需要额外的同一 joint atom 后继观测银行、合法暴露时刻、完整历史一致性、随机耗时/失败核与校准证据。这里没有 terminal target 访问、质量打分、新训练、模型优越性或全模态闭合声明。完整固定执行条件见 `PROTOCOL_ZH.md`。

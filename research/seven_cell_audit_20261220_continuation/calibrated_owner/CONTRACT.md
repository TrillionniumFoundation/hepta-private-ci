# 固定校准 profile 进入现有研究 owner

## 实现与职责

复用现有 `SemanticComponent`、`PopulationPolicy`、`CellOwner.adopt` 和 `PopulationSessions`。`CalibratedCombiner` 是工厂与冻结 encoder，不新增 owner component 类型，也不改 registry、CellSpec 或 Bundle 校验。VERIFY 谱系的 `calibration` 实例提供概率读出；独立 EVAL 子进程负责 admission，二者职责不同。其余六个谱系仍为冻结占位。

encoder 实际执行固定 MEM 和 GRU 的完整六事件输入，构造原 11 维 MEM 特征，并将两个真实 margin 相加。它不接收宿主预存的 margin。binding 包含两 source component identity 和组合/输入/数值语义；源参数变化会触发 frozen fingerprint 拒绝，不能作为本地 alpha 更新被接受。GRU 每个完整 episode 从初始隐态推理，没有跨请求活流迁移。

局部线性 head 是 `[0, alpha]`、bias 为零，alpha 是 `[0,1]` 内的 float64 读出参数。输出为 `[0, alpha*(m+q)]`。Bundle 的 `calibration` 字段仍表示无额外 post-head 变换，alpha 明确存放于 readout 的 `heads` 参数中。候选只改变 heads；source/encoder/组合/输出状态语义均被冻结。alpha=0 是 uniform，正 alpha 在精确算术中不增加判别信息。

## 新的 admission

`protocol.json` 在任何新评价标签生成之前固定。源 checkpoint、候选 alpha、输入、owner 原始输入回执和候选 bundle 先形成独立 index，评价子进程只接受调用者传入的外部 pin，随后才生成新标签。

每张新 panel 的候选 NLL 必须不差于 source，且至少比 uniform 低 `1e-12`；平均 NLL 还必须至少比 source 低 `1e-12`。这是新 profile 的有限 admission，**不继承 raw old-guard，也不证明未来任务质量或生产准入**。原 `CellOwner` 仍要求匹配的 qualification、更新规则、评价 profile、真实未消费观察和 heads-only successor。

alpha 在本研究中不重新拟合。功能模式使用独立确定性夹具和预声明 alpha=0.25，并另保留 alpha=0 的真实拒绝路径。导入模式只取固定的 `2026122081 / rho_index=0 / coupled8-selected` 及其原已封存 alpha；不读取旧 confirmation，也不因新 admission 失败而替换 case、修改 alpha 或门槛。新输入使用原 teacher 的独立 `old/batch=11` 命名空间，logical clock=13，与旧 fit、calibration 和 confirmation key 均不同。

候选 lineage 的 dataset 记录区分 alpha 的外部来源与本次未标注 admission 输入回执，不把新 admission 标签称作原 alpha 的训练标签。模型导入会登记新的 owner component 身份，不冒充旧 raw 模型已获得新资格。

## 状态与失败语义

原 owner 拒绝缺失或不匹配的 admission；拒绝后 source、epoch、原观察消费集合和旧请求不变。被接受时，只有原采纳分区按已有规则重置，新请求取得新版本；旧请求继续持有旧 head、旧 source 组合和自己的状态。

另一个真正新启动的进程，从保存的 checkpoint、alpha/bundle index 和 SQLite 恢复旧/新请求，执行此前未完成的推理步骤，并再次精确重放。重复调用不得再执行 encoder；错误版本 loader 和相同 step ID 的不同输入必须被拒绝。PID 不作为跨隔离环境冷启动的唯一证明，保留实际 subprocess argv、起止时间、退出码与输出。

所有负结果、HOLD、失败 attempt 和被拒绝的 qualification 单独保留。没有用旧研究结果替代本次评价，也不会更新旧研究的目录、seal 或源码。

## 成本与范围

现有 semantic work units 继续表示输入字节与局部 head/feature 槽位；冻结 encoder 的实际 MEM/GRU forward 调用数、完成行数及 dense MAC 另记。部分失败调用的内部算术不伪装为完整执行量。实际时钟覆盖校验、owner I/O、推理及子进程。数组校验、散列、Python 调度与数值库内部非线性不冒充硬件 FLOP。此切片仅关闭 Python 研究 owner 的固定校准推理接入；不关闭 Rust Agentd、动态 source 更新后的重校准、完整时序原生训练或七种已学习能力。

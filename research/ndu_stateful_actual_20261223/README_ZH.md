# 持续 F64 状态的实际 count16 / codec 两步生成器

本目录是新的源码候选：尚未导入、运行模型、执行 codec、读取目标或运行资格检查。它补上 StatefulPhaseMedia 的实际输出律接口，旧生成器、旧 b86/a16 读者和已完成实验均不修改，也不把旧 PASS 转移到新类型。

## 1. 生成先于目标评分

generate_actual_two_step(model, embedding, mask, body, projection, source_profile_sha256=..., shared_public=None) 只接公开输入、共享模型参数和来源身份。它在 no_grad 下调用新 StatefulPhaseMedia，先生成全部实际字节、完整 F64 状态和精确整数输出律。参数没有 target、context ID、quality 或 fee。大 encoder 不重跑；begin 仍真实运行小 adapter 和初始 phase。

score_actual_tree(tree, target_payloads, prices) 在完整生成结束后另行接入四份目标原字节和 FixedPathPrices。它仅解码目标，复用已生成 payload 的真实解码值计算原有质量。评分不再执行 model、head、policy 或 phase。

实际流程与可微代理明确不同：这里对文本取原 head 的 argmax，经真实 UTF8/PNG/PCM16/AVI codec 生成和解码，再用原 codec.feedback 的 F64 词驱动持续状态。这里没有把 soft_feedback 冒充实际序列化反馈。实际评分也不是跨 argmax、EOS、PCM 或 codec 的可微梯度。

## 2. F64 状态与末次输出

完整物理态为 CPU F64[1,2,4,2]，读出为 F32[16]。只有 begin 从小 adapter 初始化状态，之后保持原 F64 物理词；没有经 F32 读出重建、重新调用 encoder 或隐藏 tensor 属性。

首个非 STOP 输出经过真实解码反馈，调用 observe 并持续推进四个宏步。最后一个输出仍通过 observe 留下真实反馈、公开历史和 remaining=0，但不再运行没有后继用途的 phase。STOP 调用只设置显式停止标记。

树包含：

- 9 个完整决策状态，9 次真实 F32 policy；
- 76 次实际 head 和 76 次 payload 解码；
- 73 个四模态终端缓存、81 条条件边；
- 1 次初始 carry、8 次有后继用途的 continuation；
- 64 次末次观察更新，均不额外调用 carry。

所有节点及终端都保存完整 F64 状态、F32 读出与 mask、预算、停止标记、宏步数、缓存及实际观测历史。8 次 continuation 另保存全部 44 个 F64 特征和 held input。

## 3. 精确动作计数与物理路径质量

直接复用未修改的 neural_media_tree.integer_policy，不调用旧 build_tree。输入是 model.policy 的实际 F32 概率词。原函数将这些词精确转换成 Fraction，按其精确总和归一化；对 11p 使用最大余数分配，再给五动作各加 1。并列余数按较小动作索引。每个动作计数至少 1，总和恰为 16。

每个非 STOP 动作有两个各为 1/2 的创新原子；STOP 只有一个。根动作计数为 k，子节点计数为 ell：

- 根 STOP 的终端计数是 64 k[4]；
- 首次动作 a 后 STOP 的计数是 2 k[a] ell[4]；
- 继续动作 b 的计数是 k[a] ell[b]。

所有终端以 1024 为共同分母，总质量严格为 1。每个节点的九条条件边也以 Fraction 精确和为 1。没有 RNG 或新采样器，也没有使用连续 floor 松弛来代替实际整数 law。

创新符号保留在私有发生路径和 head 来源元数据中；它不传给 actor 或公开投影。

## 4. 完整公开键与模型身份

旧 F32 hidden 键不足以代表新状态，因而不复用旧公共分组。新键绑定本次活动模型身份、完整初始与当前 F64 状态、mask、实际初始与当前四输出缓存、完整有序 action/payload 原字节历史。发生节点编号、payload 编号、context ID、创新符号、目标和质量均不进入键。

缓存和历史在记录中使用局部编号引用原件，但哈希键使用实际 payload 字节而非编号。可选 shared_public 注册表只检查相同完整公开键是否给出相同状态、真实概率词与整数计数；它本身不是已完成的跨 context 后验商或优化器。

活动模型身份覆盖 12 个原 base 块、4 个共享 body 块及 2 个共享 projection 块：825155 个 F32 坐标和 73 个 F64 坐标，共 825228 坐标、3301204 原始字节。旧 flow 不执行、不进入活动身份。物理配置 signature 和外部已冻结的新来源 profile SHA 也进入身份。生成前后重新读取实际参数及输入词并要求相同。

完整 checkpoint 和每个更新张量仍必须由后续外层保留；这里只保存完整活动参数的形状、dtype、字节数、哈希及 requires_grad 元数据。来源 SHA 的调用参数需要外层来源门核对，不是任意字符串即能证明来源。活跃计算期间禁止并发原地修改。

## 5. 原件和读者边界

write_generation(tree, put) 写出 76 份原 payload 和 GENERATION.json；put 必须由未来外层提供 create-only、失败前缀保留、同步落盘及收件约束。单份 payload 沿原 codec 上限 32768 字节，生成元数据上限 1MiB。此函数不把回调成功冒充完整进程或文件系统收据。

保存每个原 head 的完整 F32 字节身份、形状和字节数，但不保存其全部原 head 词。因此未来独立读者可以重解 payload、重算反馈、核对完整状态和整数概率记录、重算精确质量；不能凭这些记录声称独立复现神经 head 推理或原始 head 到 payload 的全部量化过程。原 head 的 argmax/浮点前向是否正确仍属于实际模型执行与新组合资格的范围。

GENERATION.json 完全没有目标或质量。write_evaluation 单独写 SCORES.json，绑定完整生成元数据 SHA，保存全部目标原件身份、76 个单输出质量、73 个逐叶质量/费用/奖励，以及固定输出律下的精确期望。原目标字节由外层私有输入包完整保留。

所有实际输入、媒体、嵌入和逐上下文记录继续私有；可公开的是源码、协议和后续脱敏聚合。

## 6. 评分、费用及递归范围

模态质量与联合 G 直接使用原 codec 的 Fraction 算术。非文本值是既有归一化平方误差分数，文本是原字节编辑距离；不称作语义理解。

费用复用 FixedPathPrices.charge 的完整路径二进制64加法结果，再用 Fraction.from_float 精确表示最终费用词。不是另行对各项常数使用有理加法并假称逐字相同。价格由外部明确给定，包含 initial、transition、emission[4]、stop、单位和说明。stop 只对显式 STOP 收取；预算耗尽的深度2没有额外 stop 费。

这些是终端等价研究价格，不能解释为一般递归 gamma/beta 下按真实发生时点扣除的 running 费用。没有自动继承旧 MLP 价格，也没有测量新的 wall-time 或 MAC。质量减费用保存为未裁剪 Fraction；本模块不自动调用 Q32、旧终端 CE 或新递归 NDU。若下一阶段要计算递归价值、批次全局目标、Q32 接受下界或其他约束，必须在其新协议中固定参数、作用域和误差合同。

记录同时保留 all_payloads_valid 与 text_valid_nonempty。这些是已命名的原件属性，不偷偷选择新的完成约束或阈值。

## 7. 下一层仍需实现的门

这一层解决的是实际新生成律的源码接口，不是已完成训练。执行前还需要：单实例完整来源准入、新 F64/count16/codec 独立读者、有限的组合接线资格、明确的全局目标/费用/更新/接受合同、完整新参数与失败原件保留，以及具体一次性私有 runtime 请求。旧 b86/a16、已完成 carry/DAG 检查和旧 HIA 计数消费核均不会自动覆盖本新组合。

# 固定原生输出的独立核验恢复：历史动作二进制写出缺陷

## 身份与不可改变范围

原 build v2 已完成唯一一次 Rust 构建、两张旧开发图的完整 19 模型读出、38 次 exact value DP 与五项 metadata 负控。原 owner 因独立 checker 发现历史参考文件不一致而失败，保持 `FAILED_INCOMPLETE_OR_OVER_BUDGET_RETAINED`，不把这次补充核验倒签成原 owner 成功。

本次只启动一次新 checker。原 ELF、driver 的 143 个文件、原失败包的完整 163 成员及包外两份 owner 终态收据均逐字绑定。输入保持原 19 完整模型、原 IID_003/OOD_006 共 573 状态、原全部 193 文件。不会构建或调用原生 driver，不执行 H/Q/B、神经网络、DP、优化器或抽取种子。全部旧输出和污染二进制文件保持原字节。

原 driver 的协议 SHA 保持 `571cfc218c4038e246469a9d2acd7dd1cd1f3cd574d8b46a65a8753c1aad35ee`。新协议仅授权新 checker 源及本次只读恢复；两种身份分别记录，不能把新协议 SHA 填进已完成的原始报告。

## 已证实的原始缺陷

历史 `validate_projections.py` 完整 22,867 B，SHA `b240d9e934f68ce1d48bbefad49cb5d744ecd457ddbc8e7a07a2c970a44fb1a1`。其 246 行先计算 `a=first_index_argmax(words,mask); actions.append(a)`，随后 `for i,a in enumerate(legal)` 循环覆盖局部变量 a。257 行 `ac.write(struct.pack('<q',a))` 因而写出最后一个合法 continuation；如果该行没有合法 continuation，则 a 保留首索引 argmax。

原 JSON 的 `actions` 列表在上述循环中未被改写。261 行 `V.policy_value(w,actions,...)` 消费该列表，270 行 JSON 记录同一列表及所得 values/gross/fees，根标量也从这三个向量读取。`outwords` 没有被 continuation 排序检查覆盖，Q 文件仍保存原 source49 的三个读出词。以上是完整原源码的数据流审查，不单凭这点宣称全部数值正确。

独立只读诊断对本次固定两图全部 36 组参考执行旧 Q+旧固定终止分数+原 mask 的合法首索引 argmax 检查：10,314 个 JSON 动作全部一致。12 组 FULL 的二进制也一致；24 组 COMMON_ONLY/CONTRAST_ONLY 合计 2,976 个二进制动作词与 JSON 不符，逐组、逐状态都精确符合上述原 writer 规则。这是本次两图上的实际范围；不将未逐项检查的其余图概括成已做数值复核。

原诊断源、全部 36 组原文件 SHA/字节数、污染状态索引及完整 producer 协议一起留存。新 driver 输出没有参与期待动作的生成。

## 新 checker 保留并补强的门

对于完整 FULL 参考继续要求原 i64 文件与原 JSON 动作完全相同。对于精确白名单中的 24 组投影参考，必须同时满足：

1. 旧 model/world、原四个参考文件的完整路径/字节/SHA、原 producer 和原 producer 协议符合冻结记录。
2. 原 JSON actions 是完整、合法、确切整数序列，并且等于旧 Q+原 mask 的首索引 argmax。
3. 原坏二进制每字恰等原 writer 的 shadow 规则，且每组污染字数等于预先保存的诊断；全部合计必须为 2,976。未列入白名单的任何输入不允许使用该例外。
4. 新 native 的全部 Q 原字必须等于旧 Q，全部 actions 必须等于上述原 JSON 策略；再独立检查合法性/首索引 tie 和完整 logit trace。
5. 全部 10,887 个 exact values 与已有原向量完全相等、lossless codec 字节 roundtrip 一致、完整 value trace 一致；根 G/C/V、所有状态符号、原球和非 Q 保护等原门均保留。
6. 五个原 native metadata 负控及十六个 codec malformed 负控必须完整通过。

这里只修复参考动作的权威来源并增加显式历史缺陷验证，未放宽模型质量或数值一致性。新核验失败仍完整保留，不使用测试结果重新选择模型或重算参考。成功状态明确为 `PASS_ALL38_ORIGINAL_Q_JSON_POLICY_EXACT_VALUES_AND_CONTROLS`，不声称 24 个历史二进制文件已恢复正确。

## 运行与成本

固定 AI395 已授权隔离目录，已知 Python 3.14.4 完整可执行文件 SHA 复用原冻结协议。新 owner 仅把已经逐字审阅的原 owner 文件作为进程、pin 和归档 helper 导入；不会调用其 `main`、Cargo、registry copy 或原 driver。对子进程使用原已验证的 own-child subreaper/PGID cleanup 实现，初始有子进程时不向既有子进程发送信号；不声称能证明 escaped 或不可观测后代不存在。

checker 子阶段接受上限为 5 CPU 秒、20 wall 秒，完整新 owner 为 10 CPU 秒、30 wall 秒，入口 35 秒 watchdog 是失败保护而非更宽接受门。CPU 包括实际 waited checker 和 owner 全部实质输入扫描/哈希/封包/读回；在飞行子进程 CPU 仍在 wait 后才权威计量，不能说接受门是硬 CPU 杀死器。归档关闭后 fsync，再逐成员读回与完整 SHA，最后才取接受成本快照。只有最终小收据及其读回/stdout/退出在快照后，另有更晚成本记录。

实际存储设备固定 66306，至少 2 GiB 空闲，分配并 fsync 1 MiB SHAKE 储备。setup、child、成本超限、后代残留和归档失败均不能提拔 partial 成功。原 build v1 .098368 CPU 秒、原 build+完整 driver+失败 checker v2 21.078824 CPU 秒及当前实际成本分列；旧训练/未知恢复调用成本继续是 UNKNOWN，不补零。旧结果的机械复制、诊断与传输也分列，不藏入这次 checker 的限额。

## 后续使用约束

一般输入准入应拒绝 actions 二进制与 JSON 不符的陈旧包。这次只能通过绑定原 producer/24 组完整 SHA 的专用勘误路径消费原 JSON 策略，不能形成宽泛容错分支。若新完整 Q/V parity 通过，只能证明这 19 个固定模型在这两张旧图上的接口资格，不能当新分布泛化或样本外收益。

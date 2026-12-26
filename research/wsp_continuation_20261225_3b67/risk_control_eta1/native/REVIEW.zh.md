# η=1 / affine159：独立 native 证据核对

本阶段没有重跑 η 控制科学实验，也没有重新训练、拟合、调用编码器或求 LP/DP/PMF。原 frozen driver 在隔离的本地 HIA service 实际编译、验证、评价、采用并执行固定 affine159 算子；本审阅只核对已有源、协议、输出字节和收据。

## 已核对结果

| 固定臂 | native 行数 | 精确六分数、动作、tie mask 一致 | 与保存 F64 动作一致 | 与目标策略一致 |
| --- | ---: | ---: | ---: | ---: |
| 原 η，零 bias | 8 | 8/8 | 8/8 | 6/8 |
| η=1，零 bias | 8 | 8/8 | 8/8 | 7/8 |
| 原 η，所选 READ bias | 8 | 8/8 | 8/8 | 7/8 |
| η=1，所选 READ bias | 8 | 8/8 | 8/8 | 8/8 |

32 个保留输出每个 232 bytes；前 200 bytes 包含动作、tie mask、保留字和六个 Q192 分数，逐字节与冻结预期一致。末 32 bytes 是乘法工作区，完整保留但没有伪装为语义输出。本审阅独立解码输入的 218 个 Q96 数字，并核对原 F64 参数/特征/父分数；没有 import 或执行模型、原 codec 或 native image。

短输入、非法 mask、数值超出 32 的三项负例分别返回 10、11、12，收据绑定的 232-byte 输出仍为原 0xA5 填充值。共有 35 个 owned invocation；这个数不包括此前 HIA formal evaluation 的 native 工作。重复同 key 完成响应和 active leases=0 由固定 driver 的硬性检查及成功 terminal receipt 支持。成功 driver 删除了隔离 SQLite 状态，故本审阅没有声称重新查询过其数据库。

原 native RESULT 为 84173 bytes，SHA256 `39a67d5a650da8015bf418f645a38ba5ea55a9cf535a70c035583c9bccddb837`。原 terminal 退出码 0、stderr 0 bytes，进程墙钟约 17.966 秒；driver 内部墙钟约 17.827 秒、coordinator CPU 约 6.713 秒。原 science 对照的约 0.658 秒是另一阶段，不能把这些含编译、验证与调用的总时间当作一字编辑的纯构造耗时。

## 身份与准入

kernel / codec 保持既有版本：hepta-runtime commit `1ee84ed38eaf43e19bb5633b3e4c2a2b77a55b1e`，HIA kernel SHA256 `fed59c13b8dc9c69266838769817d31957beb1b360e742c3fc1f12dbf8447048`。协议声明 compiler base 为 Hepta `5b486bb60da16f0444f8f894c1e6f792af6bf861`；本审阅额外核对实际 service 与 owned lease 两个模块字节，完整目录 commit 身份不由这两文件单独证明。

Core admission 和 encoding check 均为相应已记录 checker 的 proved 结果。HIA evaluation 对同一个 artifact 做 baseline/candidate 比较，结果 unchanged，随后才在独立 slot 采用 generation 1；这个 admission 不是性能改进或完整机器语义精化定理。

## 保留的失败与限制

原科学阶段的四臂失败、READ 最小格点 k−1 失败以及未选的双 bias 候选保留在上级目录。fixture 准备先因把 200-byte 语义前缀误当 232-byte 全输出而拒绝，之后又遇到一次本地 Python 变量名遮蔽错误；两者都发生在 fixture 写入前，未触发科学重跑。历史准备源码与说明均保留。

η 是明确新增的风险控制合同，READ bias 是第 101 个续行参数；根 K32 随机门仍独立。本 native 资格覆盖已有两个来源 law 正概率支持并集上的八行，不覆盖全部 396 节点或新世界。它没有部署完整 encoder、Belief、First-Passage/Reset、三角色 resident provider，未验证 RNG 条件独立性或联合 K/η/参数原子发布，也没有将额外物理计算/持久化费用纳入 NDU。旧 η 下的固定终端解码不可达见证保持有效；来源 secondary 相对 support_safe 的负收益仍保留。

公开摘要是从原结果提取的独立文件，原 RESULT、terminal、全部输出、日志、image 及完整 fixture 留在私有证据包。`INDEPENDENT_AUDIT.json` 绑定本次只读核对，`audit_saved_evidence.py` 是对应审阅程序；没有用此程序执行新的 native 或科学实验。

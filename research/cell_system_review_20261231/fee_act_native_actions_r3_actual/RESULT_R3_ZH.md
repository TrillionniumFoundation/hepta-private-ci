# 费用感知 ACT：R3 完整原生数值资格与原件复核

## 1. 本轮结论

冻结的宽域费用感知 ACT Core 已完成一次正式 hosted-Python-direct 编译和完整 8,633 次 native 面板。原 Actions run、原 job、原 service、原 child、作业内保存件读者，以及作业外原件验收都实际成功。该结果严格限于已冻结源、ABI、环境及有限面板；尚不构成 native-source/B3、生产 typed caller 或 owner 采用资格。

Core 原文为 79,438 B，SHA256 243e6b8e156c09d95667b3de11500d7ba73d576188a126145e80e0d069ceb174。本轮没有修改算法、概率域、费用集合、数学期望、样本或资源限额。

## 2. 完整面板和实际返回

| 冻结组成 | 次数 |
| --- | ---: |
| 原保存概率/费用组合，按固定转换得到 binary64 输入 | 8,525 |
| 原三个真实 forecast 输出字面量，每个五种费用 | 15 |
| 正向数值边界 | 51 |
| Core 域/格式/长度拒绝 | 39 |
| 官方 ABI extent 拒绝 | 2 |
| 单一真实共享 allocation 的 alias 拒绝 | 1 |
| 合计 | 8,633 |

实际 success=8,591，Core refusal=39，ABI extent=2，ABI alias=1，uncertain=0，unexpected=0；全部调用有 intent 与 return。三个 forecast 原字面量分别来自 t0、t1、t64；15 次是三个原概率与五种费用的组合，不是十五个新 forecast。

正向 source/output/workspace 长度分别为 32/96/0 B，外国函数共同 extent 为97 B。概率域为 [1/128,127/128]，费用编码为 {0,1,5,10,50}。动作整数 K∈[1024,130048]，对应 z=(K−65536)/65536；没有截断输入概率或擅自扩大概率域。成功模式编号0/1/2/3的实际次数为289/4/4148/4150。

全部96 B回复、完整 owned allocation 前后字节、32 B redzones、空 loan 的真实 backing byte，以及 coherent alias allocation 都由冻结保存件读者逐字核对。观察到 uncertain=0 不证明一般合法输入永远不会 uncertain。

## 3. 编译和复核范围

固定官方编译器 revision 为 dc7c2d68440cc030426054e19665b6f20a85290a。本次真实调用为 assemble1、verify5、emit2、compile1、build0、VM0；两个 emit 来自固定 hosted-direct 编译路径，不是两次科学面板。

实际图为23函数、173块、1,253个操作及终结符。原 ELF 为84,408 B，SHA256 3b4852e3c3b7781f8ca0b328ebbbd6135a58e7a8ac3377435a49e59572b220a1。

作业内独立保存件读者的 RESULT 保存526,028检查，末尾关闭/写入/墙钟守卫后原 stdout 保存526,031。外部读者 RESULT 保存3,493检查，最后墙钟检查后原 stdout 保存3,494。两组计数分别保留，不能改写原 RESULT。外部读者检验原 Actions 权威终态、不可变 artifact、完整输入闭集、全部 SHA/CRC，以及原作业内读者身份和成功结果；没有第二次执行数值算法、编译器或 native。

## 4. 终态修复本轮的实际覆盖

本轮确实观察到原 service 正常退出后 ControlGroup 字段为空。运行时已经持有的原 cgroup 目录描述符保持同一身份，原路径前后两次均不存在，内核 fd link 明确带原路径的 deleted 标记；主进程 pidfd 已退出，原 Id/Description/InvocationID/ExecMainPID 与退出字段按冻结守卫一致。

四次保存观察走 removed_held_original 分支，随后只停止同一个原 service，stop 返回0，scope 正常闭合。这实际覆盖了原 R2 失败涉及的已移除原组分支；不宣称本次真实覆盖仍存在但空目录的另一分支、任意权限失败、外来单元或所有 kernel 竞争。此前49例仍只是 ordinary-directory/显式注入机械回归，未被改称真实 cgroup 实验。

## 5. 原件、成本和可复查公开数据

原 GitHub artifact 为27,185,033 B，SHA256 55263669feb918e4f730870e853bfbb1b1bfe5ef12cf7d68cbe41e0584fe12ae。内原 native ZIP 为22,547,665 B，SHA256 054c9ccd0d29f997b68958f5f419b9e6a75f7b402d572da815e89b3eac76cd5b，362成员/361 payload。全部原字节、完整环境/控制链、源闭集、意图和返回、终态及读者均已私密保管。

PUBLIC_NUMERICAL_RAW_R3.zip 保留全部17个 intent shard 和17个 return shard，原17,266行逐字复制，不删 slot、不抽样、不重算。另含完整原数值 RESULT、child RESULT、FINAL、官方调用计数及两读者原 stdout。该公开ZIP为1,293,634 B，SHA256 10e266befb49e53330d7c97bf937a84fee1538a0f6907ebf1d4e9801a46f93c3，42成员/41 payload，原 payload共15,394,454 B。运行标识和完整操作环境保留在私包；公开投影逐项列明仅删除的操作字段及其原件 SHA，其他值保持。

实际 native 累计计时1,683,921,597 ns；child CPU4.309634090 s、wall8.402187866 s；parent FINAL CPU11.265384972 s、wall20.201516802 s；controller wall21.686099475 s。作业内读者 CPU0.537594343 s，外部读者 CPU0.725399115 s。完整阶段成本与内存观察列于 PUBLIC_ACTUAL_RESULT_R3.json。嵌套 wall 时间重叠，native 计时包含在 child 内，不能相加冒充总成本或用这些资格时延证明业务净收益。

公共提取首个成功派生ZIP在后续执行器临时盘重置时丢失；原科学 artifact 和完整私包在此前已成功保存到 Library。本交付从同一原 Library 逐字恢复原件，仅重新进行数值记录的字节复制，并固定 ZIP manifest 的时间字段，形成明确的新公共存储版本 R2。旧派生ZIP的 cfa02d8e… 身份只作历史记录，不声称逐字恢复；原 native、数学及两层资格读者均未重跑。

## 6. 历史失败没有被重写

- 更早本地 native R0 实际8,633调用返回，但唯一原 raw 丢失，saved-reader未运行，总资格仍不接受。
- Actions R1 在环境 probe 失败，native0；未把缺失的静态库实际大小补造出来。
- Actions R2 实际8,633调用完成，但终态 ControlGroup 身份守卫失败，saved-reader0，整体仍失败。
- 本轮 Actions R3 是独立新身份，在完整原件和两层保存件验收后通过；未重派旧身份。
- 数学制备 R0 timeout 与后续 R2 原前缀/后缀合并事实继续保留；没有伪装成一次全量数学门通过。
- 公共复制工具的初版只读提取因把真实 source_output_overlap 标签误写为 alias 而停止。原资格与原件没有变化；仅修正该标签的新提取版本成功，原失败和窄差异均保留。新增 native/reference 调用均为0。

上述四个 native 阶段累计实际调用25,899次；其中只有本轮8,633次拥有本轮完整成功验收，不能把历史调用合计算作本轮通过数。

## 7. 下一步边界

当前资格是冻结有限面板上的 hosted-direct 数值与 ABI 资格。生产 joint_module_roles、B3/原生源工具链、typed32B/96B桥接、真实因果 forecast 调用链、业务费用与 owner/effect 权限仍需各自明确的实现和资格。此次没有新增拟合、任务样本、策略接受、owner采用或效果能力，也不将原 RNE converter 当成费用最优 ACT。

# 原 C 起点、单个观察位置的真实八样本文本编辑

这是独立、尚未运行的 natural400 静态试验源码。起点只允许已保存 C 资格中的原始 17 组参数、冻结 kernel 和原 train8 基线；不采用常数图像、联合训练或其他后来的 owner。本文不能作为运行成功或质量提高的证据。

## 已有算法与新接线

五个文本算法逐字继承 313cdb154afa339ddae1fc208d15e53fbafbee88。固定位置替换的 Levenshtein 分割公式、独立二维参考和七组资格没有重写。原 interval18 包中通用的 `certify_actual_net_rewards` 同样逐字保留。本片只把这些接口接到原 C owner、真实 Bank 观察、完整生成结果和硬评分。

执行前必须提供两项已经实际成功的资格绑定：pure7 源 f6255cf6 和 interval18 源 c774e903。源码中两个 original PLAN 固定其完整源与独立工作目录。新的成功准入读取原控制、整个 ZIP 的 SHA/CRC/成员、实际正常进程 exit0 记录；不会再执行资格。缺失绑定直接失败。根绑定文件是人工授权记录，不是任意调用方的密码学证明。

37 个原物理、bank、codec、记录器、恢复和基础辅助文件完全不变。共享 Recovery 使用已经修正的唯一 snapshot 名称匹配。新的薄适配器另外返回原始八行 exact hard score/net，用来区别历史实数 CE 与保存的 F64 基线阈值。没有重造旧 Tree，也没有调用初始权重生成器。

## 观察决定位置，目标只选择该位置的字符

先读取完整八条 train 观察，索引固定 8..15。对每条观察重新核对 UTF-8 损坏规则、missing byte mask 和实际 Memory。取八条 missing byte 集合交集的最小元素 j，在生成和目标开放之前保存。空交集停止并保留失败，不能换位置试探。

每行同时记录字符序号、字节偏移和一个字节的下划线 span。同一个 j 并不意味着八条文本中同一个 Unicode 字符序号；被编辑 span 必须是一个 ASCII 字节，其他可见 UTF-8 原字不变。

然后实际执行原 static8，包括完整 readout、四类 head、32 个硬 payload 和既有 codec。只有完整生成返回后，原 Bank 才能开放该批 32 个训练目标。第一次完整评分必须匹配原 C 的 owner、readout 原字、硬 payload、gross quality 和预先固定的标量容差；历史 B 不被这次结果覆盖。

已公开 train8 是开发数据。没有语义读取 eval、confirmation 或新银行。原 C 文件完整性扫描可能读取不解释的 eval 文件字节，这与打开其数组、目标或用来选候选严格区分。

## 完整 95 项提案与实际分支

提案顺序为原输出，再 ASCII 33..126。每条文本只建立一个精确替换表，共八表；95 个候选都重新计算八条完整四模态联合质量：
sum(q_text,q_image,q_audio,q_video)/8 + min(q_text,q_image,q_audio,q_video)/2。
原来的全部费用逐行保留。共 760 次实际 exp、95 次实际 fsum，所有参数和返回值先保全，最低保存 F64 moment 胜出；相等时原方案优先，其后按 ASCII 递增。没有声称 F64 排名是理想实数最优。

1919 个算法回调使用全局唯一 text_000001...text_001919，不因内部 tag 重复覆盖原件。返回时即使发现 deadline，仍先尝试保存该已返回值，再阻止下一操作。失败时只报告观察到的前缀，不按预定矩阵补造完成量。

选中原方案时是正常 unchanged 结果：使用已有第一批实际 static8，0 新 owner，0 第二批，0 严格区间调用。选中新字符时，合法原构造器只改变 j 的 94 个被消费类别：各 16 权重设为正零，选中字母 bias 为 +4，其余为 -4。共允许 94×17=1598 个词，不是 17 个词；完整 825327 词逐块比较，其他 823729 词必须相同。此构造令同一字符在所有有限输入的这些 logits 中唯一胜出，仍以原 head/compose 的真实返回作为验收。

非 incumbent 分支必须付费再执行完整 static8，不能以候选字符串或已缓存首批输出替代。第二批与第一批使用同一输入、kernel 和固定 body/readout；除 j 外的所有文本字节及其他三个媒体 payload 必须逐字相同。八条文本质量、其他模态质量、联合质量、完整费用和净奖励都与精确提案核对。共享头造成的个别样本退化单列保存，不将八个独立单行最优误当可同时实现。

## 接受与回退

实际候选的保存 F64 CE 必须比首批高严格超过 1e-12，且不低于固定原 C 的 B。另调用原通用实数门：8 个首批 exact net、8 个候选 exact net、8 个历史 C exact net、B 的精确二进制有理值，以及固定 delta=1e-12，共 26 次 128 位 dyadic exp 外包、832 个级数项。

该门同时要求候选实数 moment 上界相对首批给出 delta 改善、相对原历史 exact-net law 不退化、并满足表示为 F64 的 B 阈值。历史实数 CE 与 B 所表示的数值并非同一概念；不重放历史 NumPy 图，也不声称这些界包围旧 IEEE CE 运算的舍入误差。区间重叠只是未认证，不是证明候选更坏。

只有所有 owner、完整硬输出、同输入费用及上述接受门成立，selected owner 才是候选。普通质量拒绝返回原 owner；I/O、准入、预算或封口异常使整个运行失败并保留前缀，不允许借中途 RESULT 或内存选择发布权重。最终还要完整 typed readback、PROCESS、两层 archive 和根观察的正常进程终态。

## 费用、资源和剩余范围

原方案分支生成 8 个样本、32 个媒体 payload；候选分支生成 16 个样本、64 个 payload。原 static path tariff 每样本为 15/2000 + 1/1024 + visible_samples/2^24。代码实际仍执行原静态 actor 接口，真实算子数独立记录；声明 tariff 不是计时或全部算术。

decode 的实际分支计数为 128/192，原始目标访问均为32；两分支都支付完整95项提案。没有 QVI tick、C0 数值调用、VJP、QP 或新的 foundation encoder。构造一个 C0 adapter 的设置工作单列，它不等于执行 C0。

完整原件、qualification/C 恢复扫描和同步 I/O 都进入总 wall。预注册 300 秒 work、420 秒 child wait、480 秒 outer accounting、510 秒正常 operator；1 CPU、nice15、3 GiB child AS、4 GiB operator memory；512 MiB raw、1 GiB child archive、2 GiB outer archive、至少4 GiB新空闲。原始记录上限与预算是准入/失败门，不是对任何输入保证完成。父 I/O 和调度不是硬实时中断。

本片只有一次单位置共同字符的有限子类，没有 decoder 全局最优、动态查询优势或泛化结论。后续按观察冻结整个 J 再训练内枚举 J×94 是另一独立版本，不在本次首次结果后扩张菜单。源包不自行分配云端资源，不执行任何角色。

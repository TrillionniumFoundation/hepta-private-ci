# 混合扩散与稀有跳跃：16 个固定有理案例

本目录为独立 v1r1 关闭／来源后继；旧 efb491 与其 HOLD 原件保持。仅修 HJ-B01、HJ-B02 及任务身份，八数学模块／固定16案例／16负例原字不变。详见 `REVISION_ZH.md` 和未执行的 `REVISION_FAULT_CONTRACT.json`；新 actual 仍为 null，不能凭作者源码封存代替 root 与独立增量审阅。

本包为独立、尚未运行的有限数学实验。`producer_actual`、`saved_actual`、root 执行审批均为空。作者只写源码、做字节/ZIP/AST 检查，没有导入或调用任一数学模块，也没有 H、云、模型、native 或 Git 操作。

理论父件为 `ed9a1282e341fcaadd7d5957e334fdcf282deccb752673b9dcf5f9188c313822`，全文及独立同行意见保存在 `provenance/`。有限概率支持理论为 `47d227d4…`。这组实例不替换原 DS，不重用任何旧实际，也不声称跳跃 BSDE、DPP、PDE 收敛或多模态训练完成。

## 运行目标

固定 16 例，每例四个步长 `1/16, 1/64, 1/256, 1/1024`，故有 16 个极限生成元值与 64 个有限概率值。输入给出相应精确正平方根，不执行噪声采样。最多 3 个 bulk 原子和 3 个跳跃类型。共保存 16 份完整、非 no-op 错误输入，第二进程必须按固定谓词逐件拒绝。

有限步使用概率非负约束的 \(G_h^+\)。当原均值方差公式的最优权重变负时，不能以 signed 表达式替代它。C06 显式保存两者不同的一阶极限；C08 保存“所有有限步跳跃概率为正、极限跳跃强度为零”的真实代数区别。

输入是合成数学参数；没有 packet、真实 encoder、输出质量评分或共享 W 训练样本。风险参数外生固定。有限 h 的 `partial_h` 持 p、v 不变，不能叫作本包 p(h)、v(h) 的全导数。极限参数梯度没有与 h 极限交换。

## 文件与独立性

| 路径 | 作用 |
|---|---|
| `inputs/FIXED_CASES.json` | 唯一固定输入、完整负例注册与四步长 |
| `schemas/RESULT_CONTRACT.json` | 有理数、仿射根、Q96 与共同记录合同 |
| `source/hj_words.py` | producer 有理运算及唯一 `isqrt` 入口 |
| `source/hj_solver.py` | 完整支持前缀、有限/极限闭式、D_h/均值变换 |
| `source/hj_producer.py` | 逐例保全及完整错误输入构造 |
| `saved/hjr_words.py` | 独立解析、相邻端点平方与卷积 |
| `saved/hjr_support.py` | 两两差方差、完整支持候选及 KKT |
| `saved/hjr_relations.py` | 全概率、变换、梯度与反例关系 |
| `saved/hjr_negative.py` | 独立重建每个完整错误对象并核预期拒绝谓词 |
| `saved/hjr_main.py` | 全 16/64/16 注册、完整结果索引及计数 |
| `source/hj_{contract,io,origin,runtime}.py` | 独立命名、完整原件、H 生命周期和有界关闭 |
| `RUN_PRODUCER.py`, `READ_SAVED.py` | 两个不同的一次性进程入口 |

保存 reader 不导入 producer，不调用 `isqrt`，不搜索新支持以重新求解。它遍历每个已经保存的完整候选前缀，通过独立平方和多项式关系判定其证据是否正确；缺候选也拒绝。它没有 actor/solver/model/native 调用。

## 正式执行顺序

远端固定 namespace 为 `/home/qian-qi/HeptaRuntimeTasks/ndu-hybrid-jump-exact-29c21622-v1r1`，host 为 `rog`。这是两个独立 H 进程，不冒充 Colab。

1. root 全文审源和包字节后，用 delivery 中的完整 source-install normal 只创建本任务源及源 ZIP。installer 仅哈希、CRC、AST、创建式写入。
2. root 写入真实 `ROOT_PRODUCER_REVIEW.json`，填完整 pin 后派发 producer normal。所有未填审批默认 false，不能直接运行模板。
3. root 完整收回 producer 的 H normal/start/status/logs、ZIP、report、receipt，逐字保存；确认 exit 0、日志全长/耐久、无关闭错误后再写 `ROOT_PRODUCER_COLLECTION.json`。
4. root 把上述真实原件填入 saved request 与 saved root review，派发新的 saved normal。第二进程不重新调用 producer。
5. root 完整回收第二份 ZIP/日志/终态后才可签最终实际准入。源中的 actual 槽不回填。

两个进程各自为 work 120s、close ≤60s、entry 起绝对上限 180s；CPU soft/hard 90/120s、AS 256MiB、one CPU、nice 15。H 外围 timeout 210s、memory 512MiB。没有长期轮询、自助分配、自动科学重试或修改其他任务的进程。

## 明确的失败边界

完整数学原件逐例创建、fsync、全读回，关闭期保全已完成的耐久前缀和错误信息。工作超时先切换只保全状态并安装 hard-close，再抛异常；普通失败也在错误 I/O 前切换。关闭期限只设置一次，后续异常不能延长它。硬退出时只能保证已经 fsync 的前缀和 H 平台日志，可能来不及得到完整 ZIP/STATE/RECEIPT。

内层 RESULT、STATE 或 receipt 的单个成功字段不足以准入：实际 H 必须 exit 0，完整 stdout 必须逐字等于文件 receipt，stderr 为空，所有 preservation errors 为空，完整源、archive、root 收集及数学 reader 均须通过。旧失败和新命名空间分开保留。

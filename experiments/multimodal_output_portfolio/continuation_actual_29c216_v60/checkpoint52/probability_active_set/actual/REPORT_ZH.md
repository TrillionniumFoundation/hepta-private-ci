# 概率支持集求解：原生产结果与独立 saved reader 的实际闭合

本轮闭合的是固定 20 案例的概率约束 NDU 求解与独立保存算术验证。生产端仍为原 8c4330d4… 源与原任务；reader 仍为原 4a345bd3… 源。新的 6df0ea59… 传输实现只安装、复制、核对和收集原件，没有重新运行生产端或改变数学输入。

## 实际结果

独立 reader 任务 `1a2c87b8d87-49c7-26d59` 以 exit 0 完成；原 H stdout/stderr 完整、耐久，无 timeout、cancel 或 automatic retry。精确请求指纹为 `9586146017808448376`，从原 text JSON 用 Python 整数读取，没有经 JavaScript 数值改写。

| 项目 | 原 reader 报告并由来源/完整原件核对的结果 |
|---|---:|
| 正例 | 20 |
| 原子坐标 | 61 |
| 完整 prefix 记录 | 40 |
| prefix 坐标关系 | 127 |
| 已保存根见证 | 39 |
| 正 β / 零 β | 19 / 1 |
| 有意篡改反例 | 16，全部按预期拒绝 |
| 独立验证入口调用 | 17 |
| reader 调用/导入生产端、构造新根、新建候选支持 | 全部 0 |
| model/native 调用 | 0 |

所有正例的值状态为 `LOCAL_WIDTH_MET`。β=0 的梯度状态保持 `BETA_ZERO_RIGHT_ONLY`，其余 19 例为 `FINITE_INTERVALS`。保存的过程耗时为 380,512,057 ns；这是该受界算术任务的原过程字段，未用作模型速度比较。

16 个反例覆盖缺完整案例、拆分并列值、非前缀支持、错误 P/C/M、把零边界列为正活跃、非概率 qhat、Q96 网格/平方/端点顺序、用 q 替代 law 梯度、零 β 奇异式、错误 h 梯度、bool 冒充整数计数及来源 pin 改动。每个原输入、篡改结果、拒绝原因与改变路径都完整保留。

## 原件和生命周期

生产端新收集器任务 `1a2c8738e1d-49c7-26beb` 的完整 ZIP 为 6,496,114 B、154 成员，SHA-256 为 `114b0407a10d6c593f74c51fb34b707a7725aa55010213234d52758a3385622c`。

reader 新收集器任务 `1a2c87ddea2-49c7-26db9` 的完整 ZIP 为 9,207,876 B、225 成员，SHA-256 为 `d629cdb3c13e2aaf2108505cc6ce86c9778655d88fdb09b756c4a3c876b018fe`。其中包括 reader 的全部 62 个注册输出、完整 H 原件、输入准备、两个 reader transport stage、原生产端 7 个输出、四套不可变源和原失败收集器。

root 对整包与每一成员做 SHA、CRC、EOF 和 inventory 核对；逐项接回原 normal/start/status/全部 stdout/stderr、review、source before/after、input before/after 与注册输出。四套共 113 源文件未变，130 个 source/archive/installation/historical 成员与先前 producer 归档逐字相同。`ROOT_PROBABILITY_ACTIVE_SET_ACTUAL_CLOSURE.json` 保存精确关系和范围。

旧收集器的 `Finite namespace file count` 失败继续保留为 FAILED；它由 H 上传附带的锁文件与原严格输入目录合同冲突触发。修订传输把 upload 与 canonical input 分开，受界地复制精确 payload，并原样保留 provider 锁文件，随后原 reader 使用四件第一次发布的 canonical 输入。没有删除锁文件、放宽数学源 inventory 或修改原 producer/source/key。

## 本轮读取与核对中的修正

完整 reader ZIP 读回到 41 个分块后，8 次 SSH 代理读取失败。原错误封套全部保留；host health 随后恢复，使用同一文件路径和原 expected_version 续读剩余 100 块。141 个成功分块共同拼出上述整包。没有重新派发 reader 或 collector。

第一次小文件读取使用了不存在的 `PROCESS_RECEIPT.json`；查回冻结入口确认实际名称是分别的 `PROCESS.json` 与 `RECEIPT.json`，随后按真实名称读回。该失败查询也保存。

root 自有元数据检查第一次用 Python 字典不等比较负例，碰到 `False == 0` 的语言语义。修正为保留 JSON 类型的规范编码比较，原失败脚本与错误说明完整保留。独立 reader 原本即严格拒绝 bool 冒充计数；没有改动或重跑其科学结果。

## 闭合范围与接续

这一实际闭合支持固定 20 案例的概率支持、KKT、区间值及梯度关系，并证明新传输与原独立 reader 可以接通。它不等于自然条件 law 已识别、共享 actor 已训练、全模态输出质量已提高或 HIA/F64 内核已获新资格。

接续工作是混合 jump 精确实现的实际检验、连续时间策略证明与名义 law 误差理论，以及最新 main 中真实实验快照到规范 owner 入口的接线。所有已观察的不利质量、历史失败和未计成本继续保留。

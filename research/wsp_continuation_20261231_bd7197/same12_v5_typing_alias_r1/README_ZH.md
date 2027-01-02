# Same12 v5：可执行源码，尚未运行
本包实现原 12 非负系数域内、同一平方目标的精确 DIRECT 与 128 步受约束投影反向传播比较。原 384 TRAIN、354 动作保护、zero-q parent 预算 4、old48 物理词均不变。它没有读取本轮质量结果来选择超参数，没有新样本或 exposed64 输入。

v5 用真正的标量 F64 reverse-mode DAG 代替未执行的 v4 Torch 草稿。每个原语保存局部 Jacobian 边；反向遍历累加共享节点梯度。九个手写 dyadic 例包含完整 dot→square→mean→regularizer 重用参数路径，必须在 TRAIN 语义解码前全部通过。不是把闭式梯度伪称 autodiff；精确 Q 梯度仅用于保存误差，未用于更新。顺序、求和与舍入不声称等于 Torch。

## 准入顺序
1. Root/独立审者审完整冻结源、九例、控制源。本包的审查与执行模板全为 false。
2. Root 用实际 Python 的 -I -B 和已核 entry/control/freeze SHA，独立执行 metadata，保存真实外层退出和原 stdout/stderr；metadata 不导入 same12pkg、不解析 TRAIN。
3. Root 核 metadata 与独立源码审查；创建 RUNTIME_EXPECTED、FINAL_SOURCE_REVIEW、ROOT_ADMISSION 真正原件及 ROOT_EXTERNAL_REQUEST。不可把模板布尔改真冒充审查。
4. Root 用 prepare_local.py 一次字节物化五输入与 EXECUTION_CONFIG。此步不调用目标。
5. Root 用已核 GNU timeout binary 及完整实际 argv 唯一启动 science entry。内部只有一个 fresh worker。外部真实退出、worker reap、after 身份与包完整性都是成功门；算法完成与比较有效性另列。

元数据/科学是两个独立输出 namespace。actual_once 一旦存在，无自动删除、重试或续跑。本包自身不派任何 H/cloud 任务，不写 Git ref。

## 入口
source/entry.py: --mode metadata|science --package ABS --control-sha HEX --freeze-sha HEX [--config-sha HEX]。
Root 应使用 ROOT_REQUEST.template.json 内 verify-before-exec bootstrap，先核入口原字再 compile。
source/prepare_local.py: 见 PREPARATION_AND_DISPATCH_ZH.md。

## 结果对象
actual_once/science/RESULT.private.json 是唯一主科学输出。它包含两臂最终原字 SHA、目标值、完成状态、实际计数和共享成本。
primary_method_comparison_status 只有两臂均完成且每次 exact KKT/固定 F32 路径都通过时才是 COMPLETED_COMPARABLE。
INCOMPLETE_NOT_COMPARABLE 时，原字段是执行恢复结果，不是“BP 较差”或“域无解”的证据。
每臂的 continuous KKT 最优性不等于 F32 最优或质量/NDU 改善。没有 C.score、encoder、filter、Torch、NumPy、SciPy 或实际 ACT/交易调用。
354 保护中已有错误保持；条件性最高 362/384 不是本包可达性结果。

## 存储边界
原 TRAIN 与完整字段/中间点仅私有。Git 保存源码/协议/脱敏审查；数据、带行结果、运行时绝对路径和完整原包进入私有 Library。
完整八部分 ZIP + index 存在且全 SHA/CRC 验过时才称 complete。硬退出时可能只有已 fsync 原目录前缀和真实外层日志；需 Root 完整保全，不能假造缺失终态。

## v5_typing_alias_r1

本修订只修复实际 CPython 3.12.16 的 typing.io / typing.re 类别名来源识别。原 v5 元数据子进程 exit 1 保留；外层工具包装 exit 0 与子进程失败分开记录。此包采用新执行身份，不能复用旧失败目录或旧 runtime expected。所有科学 Python 原件、数据、379 域、目标、预算、9 个预声明图例、DIRECT/BP128 与 F32 链均不改。详见 TYPING_ALIAS_REVISION_ZH.md；新元数据与科学均尚未执行。

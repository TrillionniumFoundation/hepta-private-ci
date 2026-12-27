# 冻结材料与授权复现映射

本次交付不触发任何科学重跑。以下描述为授权研究者复核原证据提供路径映射；不能把提取后的原事件目录直接当作未运行目录，因为原 `RUN_STARTED` 与结果必须保留。

## 私包布局

| 逻辑根 | 私包内相对目录 |
|---|---|
| R3 的必要只读输入闭包 | `inputs/r3/` |
| 安全优势诊断完整原事件 | `events/01_reference_advantage/` |
| 114 目标筛查完整原事件 | `events/02_target_screen/` |
| 唯一 Q147 构造完整原事件 | `events/03_q147_construction/` |
| 保存校正量下界完整原事件 | `events/04_saved_weight_bound/` |
| 独立审阅 | `reviews/` |

包内 `PACKAGE_MANIFEST.json` 列出每项字节数和SHA-256。它包含四个事件声明输入的去重联合，以及完整原public/private输出和工具回执；没有复制与这些复核无关的整个旧R3树。旧R3完整证据已另行保全，不应把本包当成其全部历史材料。

先验证每个原事件 `SOURCE_FREEZE` 中的文件，再按 `INPUT_MANIFEST` 及根映射验证只读输入。诊断的manifest路径相对`inputs/r3`；筛查和构造的manifest分别使用源码中指定的`r3`、`diagnostic`、`screen`根；新下界使用`r3`、`screen`、`construct`根。私包保留全部必要的原模型、数组、Actor依赖和law输入，但这些不在公开Git目录。

## 运行时与不变项

原R3为Python3.12.16、NumPy2.3.5、SciPy1.17.0和冻结BLAS二进制。此次构造绑定相同数值映像、round-to-nearest、全部六个线程变量为1，affinity单CPU `[0]`；旧R3 affinity为`[0..8]`。不能忽略此记录或声称整个profile未变。

首次构造的唯一目标身份为 `a1216e0fa98b2c652fa43a3357cc5084e769db2a8ae864c16d89f973ed76e06c`，仅由已冻结筛查选择。保留原失败、末迭代和计时，不允许覆盖原结果、偷偷续跑，或把新算法/新预算视为同一次运行。

若确需新的授权复现，应新建独立事件目录，复制冻结public源码与其身份，不带入`RUN_STARTED`输出，显式登记新事件和计算成本，使用原脚本CLI要求的逻辑根及协议/SOURCE_FREEZE哈希。新事件只能称复现，不能重复计为新科学数据。所有浮点候选仍须经过其冻结精确门和原Actor门。

公开源中的导入可能引用保留于私包的复制依赖。这是刻意保留的发布边界，不是遗漏：本次未获得公开原Actor、原私有求值器闭包、训练数据或checkpoint的授权。原SOURCE_FREEZE与包内manifest能检验其字节身份。

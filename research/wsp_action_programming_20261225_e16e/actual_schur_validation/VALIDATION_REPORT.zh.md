# Actual Schur validation-only 续验

## 已完成的闭合

原32个已暴露 fresh-v2 世界、同一六个标签、同一冻结参数的续验及独立逐状态重建均完成。没有重新计算48个吸收方案、重新选择、训练、生成世界或重算 PMF。

成功重放使用 original Actor14605次、modified Actor87630次；process CPU 13.806787098秒。32份私有NPZ保存 H48、合法mask、原模型及六个标签的 raw4 logits、六维q、动作，连同文件/数组轴映射和参数family pins。全部执行证据共 **7616958 bytes**，低于16777216 bytes。

独立验证器不导入或调用原 Actor，仅用保存 H48、冻结4×48读出和原bias，按已pin的 forward语义逐状态计算 logits、clipped sigmoid、q与合法first-index argmax。**102235次 state×model 检查：raw4字差异0、q字差异0、动作差异0；最大数值误差均0。** 独立重建 process CPU 3.432392805秒。

六标签的动作变化计数与原实验精确相等：补偿29、不补偿362、循环错配680，两个选择别名各保留一份。误差统计对原实验最大差异8.673617379884035e-19，低于预先固定的绝对容差1e-12；最大logit误差逐项相等。独立重建使用math.fsum重聚合，因此微小的求和末位差异被明确记录，没有修改旧值。

## 新协议实际绑定了什么

在任何新Actor调用前固定：ray PROTOCOL SHA 050d8d4e5bf32ee4d23676152bc41211ec511b134dc993d0a195903aba6be552；scientific SHA d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe；evaluation SHA816261dec454f0d3075a65a6de8f7b76c685d13515d300745ec61356c85796bc。

同时固定原run/core/reference source、原模型、选定readout字节、四份原运行文档（含PROBE_INTENT与RESULT）、fresh-v2顶层文件、32 world及32 action成员、原接口wrapper及18个传递依赖文件。SOURCE_FREEZE包含本续验全部源码身份、NumPy196个代码文件与Python标准库753个代码文件的身份流、解释器/NumPy core/BLAS镜像和threadpoolctl。它不是整个操作系统或硬件的证明。

private MEMBERS manifest只保存既有成员与轴绑定；模型、参数、world以及逐状态NPZ不会进入公共文件包。新数据中原H49与原raw4的哈希还与既有fresh-v2缓存逐世界一致；原E6动作也对照了保存的augmented-to-physical映射。

## 失败谱系

冻结v1在source pin验证阶段因源码目录已合法迁移为软链接，触发“Member escapes declared root”。**Actor调用0、记录0、process CPU 0.350368485秒**。失败RESULT身份为e400ac6f92936a8023f9a55f3410f94919094cdef13a751cf75578aab5f9abbd。原v1源码、协议、SOURCE_FREEZE和失败输出均保留。

revision2只对已逐字节pin的原始源码路径允许合法软链接解析；仍禁止absolute/..相对项，数据/输出member containment不变。下调主进程CPU上限以计入失败成本。参数、32世界、六标签、数值容差和forward语义均未改。另一次工具端JavaScript ReferenceError发生在apply_patch/实验执行前，未改文件或调用Actor，已记入revision2协议。

两次validation启动中第一次为0-forward失败，第二次成功；没有自动重试循环。准备、失败、成功重放、静态检查、独立重建的已计量CPU合计约 **18.385041秒**，低于60秒。成功执行与独立验证均受1GiB地址空间上限；wall上限分别70秒和20秒。

## 证据边界

这是**新协议下对同一输入/参数的可重建重放证据**。旧实验没有保存逐状态edited输出，不能声称逐个字节比对了旧edited轨迹；与旧实验比对的是原有聚合和模型来源，新记录则完成了完整逐状态独立重建。原run缺少ray协议前置pin的历史事实仍保留，不作追溯改写。

该任务仍是192 outgoing坐标的机制验证，非159类修复、非新行为写入、非data-free protected-slot容量证明。补偿仍有29个动作变化；没有新NDU/总体风险或production admission结论。

## 复现

使用revision2中的冻结源码；需要原私有输入、原run和原fresh-v2证据。命令分别为：

~~~sh
python3 -B revision2/run.py --inputs "$ORIGINAL_INPUT_DESCRIPTOR" --source "$ORIGINAL_SCHUR_RUN" --fresh "$FRESH_V2_RUN" --code-root "$ORIGINAL_CODE_ROOT" --output "$NEW_VALIDATION_OUTPUT"
python3 -B revision2/verify_records.py --validation "$NEW_VALIDATION_OUTPUT" --inputs "$ORIGINAL_INPUT_DESCRIPTOR" --source "$ORIGINAL_SCHUR_RUN" --fresh "$FRESH_V2_RUN" --code-root "$ORIGINAL_CODE_ROOT"
~~~

第一条会生成新的私有重放证据，不应为确认本报告再次运行；第二条只重建现有记录。完整独立聚合见RECONSTRUCTION_RESULT.json。所有原实验和生产权重均未修改；未使用Git、Library、设备或外部API。

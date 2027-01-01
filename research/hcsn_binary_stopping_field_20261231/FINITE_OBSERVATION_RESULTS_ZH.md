# 有限剩余观察额度：首次冻结资格结果

## 结论

固定源码和协议的首次且唯一一次本地 Python 资格实际完成，外层观察到 exit 0：**6,328/6,328 检查通过**。没有修改字段、改门槛或重跑。测试的是已知静态二元隐藏态、条件 IID 单观察律、0/1 终止分类效用和固定正观察费下的精确数学头。

本轮补齐的是显式剩余额度 h 的保存、精确重建、严格递减和保额度重基。它不验证真实 owner 的余额或当前性，不提供物理 deadline、native/HIA 或默认 Agentd 接线资格。

固定依赖：7600a0becdf68f7afebb9ccc8baf6b96f397ffc5。协议 SHA256：
2a463b616a3092dc4d5fef8eb5ca8d9f5f2b41b28b54bc1641c24c66f364ec0c。

- [协议](finite_observation_qualification/PROTOCOL.json)
- [完整结果](finite_observation_qualification/RESULT.json)
- [原执行收据](finite_observation_qualification/EXECUTION_RECEIPT.json)
- [实际终态](finite_observation_qualification/EXECUTION_TERMINAL.json)
- [完整原始归档](finite_observation_qualification/FINITE_OBSERVATION_RAW.zip)
- [归档字节核验](finite_observation_qualification/RAW_ARCHIVE_CHECK.json)
- [模型、证明与 owner 合同](FINITE_OBSERVATION_THEORY_ZH.md)

## 1. 实际覆盖

| 项目 | 实际值及范围 |
|---|---|
| 主配置 | 53 个原头，536 个原行 |
| 额度 | H=0、1、3、6；形式资源上限 H≤64 不等于所有 H 已实验 |
| 初始先验/费用 | 48 个主配置，加 5 个确定先验/高费用边界配置 |
| 完整策略树 oracle | 两个 p 共 2,984 条条件策略；H≤3 的 41 个根查询合计 21,790 次策略求值 |
| 标量独立参照 | 固定旧 finite_horizon，共 1,244 次调用，覆盖全部 536 行的 V/T/S 和可用观察 Q |
| 保存后重基验证 | 536 个旧行全部成功，3,119 个条件映射行、3,498 条反事实观察边 |
| 实际 forward / observe | 589 / 226 次成功调用；终止观察拒绝另外完整计数 |
| 预期拒绝 | 459 次：424 个终止行观察拒绝，加 35 个独立输入、产物、额度、重基和资源守卫 |
| 新外部样本、provider、native、训练、owner 写入 | 全部为 0 |
| production_adoption | false |

完整树 oracle 按真实隐藏态分别累积 S0/S1/T0/T1，枚举所有确定性观察树，不调用候选 Bellman。H=6 没有穷举完整策略树；它使用独立旧标量参照和逐行精确比较，最优性的一般依据是有限期归纳证明。没有把小 H 的穷举范围扩大陈述。

全部保存/重读发生在同一个 Python 进程，重新从实际文件构造 loader；没有独立 OS 冷进程，也没有真实 Cell/owner 冷恢复。这里不重复使用“冷恢复”名义放大资格。

## 2. 同一模型在不同额度下的保存值

下表直接读取本次保存的原头。固定 b=1/2、p=3/4、c=1/64，只改变最多允许的未来观察数：

| H | 三角形行数 | 初始 V | 未来 E[观察数] T | 成功概率 S | 计数 API 运算 |
|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 1/2 | 0 | 1/2 | 15 |
| 1 | 3 | 47/64 | 1 | 3/4 | 45 |
| 3 | 10 | 413/512 | 19/8 | 27/32 | 130 |
| 6 | 28 | 6861/8192 | 483/128 | 459/512 | 306 |

每行精确满足 V=S−cT。H=6 的较大值来自更宽观察预算，不能作为同预算算法收益。H=3 必须且确实与原三步 oracle 相等，没有击败同预算 oracle 的声明。

原基线只有 8 个保存状态。实际映射为：

| 旧状态 | 新三角形行 |
|---:|---:|
| 0 | 9 |
| 1 | 7 |
| 2 | 8 |
| 3 | 4 |
| 4 | 5 |
| 5 | 6 |
| 6 | 1 |
| 7 | 2 |

新的第 0、3 行是旧最优三步策略未继续进入的两个反事实末层状态，原表不存在对应行。资格按精确后验和剩余额度匹配原 8 行，核对 V/T/S、动作、观察概率和旧表真实存在的后继，不作伪索引对齐。

映射原件见 [ORIGINAL_THREE_STEP_MAPPING.json](finite_observation_qualification/ORIGINAL_THREE_STEP_MAPPING.json)。

## 3. 额度不能靠后验或轨道位置恢复

实际反例从 H=3、k=0 开始，依次观察正、负两个符号：

- 后验回到 1/2，净符号位置回到 k=0；
- 剩余观察额度是 h=1；
- 未来值为 47/64、未来观察数为 1；
- 该数学历史已支付的观察费为 2/64=1/32，必须由原 owner 保留；
- 精确重基的新初态轨道位置为 0，但新 H 必须为 1。

把新 H 恢复成 3、改成任意另一个更小额度、篡改保存行的 remaining/mask/child，以及声明 owner 当前性或迁移已执行，都被拒绝。原件见 [QUOTA_COUNTEREXAMPLE.json](finite_observation_qualification/QUOTA_COUNTEREXAMPLE.json)。

这不代表模块能拒绝调用者复用另一个完全合法的旧行。该参数只提供 membership，真实剩余额度必须由原 owner 的事件历史、当前 witness、重试/恢复规则提供。本次没有这样的生产事实来源。

## 4. 失败分支与资源守卫

h=0 保存观察 Q=None、mask=false；正额度下即使最优终止，也保存真实反事实观察 Q。没有把不可用动作当成数值 0 竞争。

35 个独立负例全部按冻结错误类型和消息通过，覆盖无效 H/状态/符号、篡改规范产物、改先验/观察律/费用、重基额度恢复或缩水、伪造声明，以及 H、行数、算术操作、产物字节和中间位数预算。

64 bit 边界保留了实际拒绝：一个合法 64 bit 初始先验可经观察得到超过 64 bit 的精确 posterior；新 proposal 无法将它作为新输入时必须拒绝。原头合法不保证所有行都可无条件导出新头。没有舍入该后验或放宽输入 profile。

全部预期拒绝与返回消息保存在 RESULT.rejections。整体资格首次通过，这些预期拒绝不是被丢弃的失败运行。

## 5. 成本与实际运行身份

实际运行环境为 Python 3.12.16、Linux 6.18.64 x86_64。本次原模块入口到 RESULT 写入前为 17.136601303 秒，到 RESULT 读回为 17.150988345 秒。该时钟不包含解释器启动、收据自身写入和最终 stdout，不称完整端到端时间。外层 90 秒、内部 60 秒的冻结上限均未触发。

显式调用计数保留所有不利分支：构造 70 次/60 次返回；加载 595 次/590 次返回；proposal 542 次/541 次返回；verify 546 次/536 次返回。内部 loader/proposal/verify 会重建头，这些显式入口计数不是全部底层构造次数，也不是位运算成本或真实观察费用。

没有另做性能 benchmark、外部样本评价、科学 provider 或 HIA 执行。归档后的检查仅读取原字节、CRC、SHA256 和 manifest，没有导入或重跑模型。

## 6. 原件完整性

原运行产生 1,145 个 manifest 列表成员，加 manifest 自身，共 1,146 个文件、3,061,310 字节。所有列入文件的字节数/SHA256 和无多余文件条件均通过只读核对；10 个固定输入的执行前后 SHA256 一致。

公开 ZIP 恰含这 1,146 个原运行文件，未将后写报告冒充原实验产物：

- ZIP：1,049,963 字节。
- ZIP SHA256：5fdcd48d313a4f3d726dea4945bde4831ebb695c6f2d7cd85e758befd2f105e2。
- ZIP Git blob：01a33ddd33e17831319763b7f95c830dfdf85c88。
- RESULT：526,100 字节，SHA256 1081392d74cdd8817a65b96d3eb9fa031d6c2dd390cc397d1d0e5e66bc44da2c。
- 原 manifest SHA256：491c3ae501fd353587f8be62568b7cc949abfef80c260eb5fb906b988e48fc3b。

实际 tool 终态另以 EXECUTION_TERMINAL.json 公开投影保存；完整原工具回执保留在私有证据包，不将私有主机或工作区路径写入公开报告。没有未知旧任务重投。

## 7. 与同期终端效用工作的区别

截至另一个固定审计点 c8197283396d3e4307c68bdbadff562e5d70427f，仓库的 [有限终端效用资格](../hcsn_finite_utility_stopping_20261231/QUALIFICATION.json) 已记录 passed：15 个头、13 次编译、2 次正仿射已存 Q 编辑。它扩展终端动作/效用与目标变换；本次扩展硬的未来观察数量。两个轴正交，不能描述成仓库仍只有旧 0/1 头，也不能把它的效用扩展直接算作本模块已支持。

[多观察通道理论与独审](../hcsn_multi_observation_parameter_field_20261231/INDEPENDENT_REVIEW_ZH.md) 是另一条在研方向。本次只有单通道已知 IID 法律，没有执行多通道求解或继承其资格。正仿射目标编辑改变目标，并非同目标收益；多观察通道或 finite-utility 与本额度头的组合需要新的明确合同及资格。

下一步的生产工作是原 owner 对真实观察额度的持久记录、唯一扣减与恢复，并将其接入实际动作和绝对 deadline 检查。当前数学成功不能关闭这些 owner/消费者依赖。

# Pocket4 行情入口：只读启动链与恢复账本诊断

**本轮已把默认行情入口的阻塞定位到一个具体恢复谓词：一条已接受的提交没有完整成交记录，也没有满足严格身份条件的零成交取消记录。execution 因此在启动恢复阶段拒绝继续；gateway 等待 execution 就绪失败，尚未创建行情 tools socket。**

本报告记录诊断结果。服务、账本、guard、授权和订单状态均未修改，生产恢复门仍未关闭。最新结构核验时刻为 **2026-12-25 18:12:19.414-05:00（美国纽约）**。以下计数属于同一份固定账本，不是实时 broker 状态或交易收益。

## 1. 已直接确认的因果链

| 环节 | 已观察事实 | 能支持的结论 |
| --- | --- | --- |
| 启动 guard | 实际生效的 `native-startup-hold` 在 ExecStartPre 返回 0；旧 ExecStartPre 已被后续 drop-in 清空覆盖 | 当前 exit 6 来自主程序启动，不是 guard 命令执行失败 |
| execution | 主程序重复返回 exit 6；日志原因是 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` | 恢复现金/订单生命周期检查拒绝；不能据此推断 broker 当前已成交、未成交或已取消 |
| gateway | 已有日志记录 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed`；主程序部分时间仍呈 active/running | systemd 的进程存活不等于行情服务就绪 |
| 实际 gateway 二进制 | 静态反汇编确认先调用 `WaitForRemoteReadiness` 并检查返回值，失败直接走停止分支；`StartToolServer` 与 `StartSupervisor` 位于通过检查之后 | 默认 tools/supervisor socket 的缺失与执行服务未就绪相符 |
| 恢复账本 | 47,519 行经固定字节身份与最小字段投影核验；唯一已接受提交不满足完整成交或合格零成交取消闭合 | 已定位源码中的具体拒绝谓词，无需猜测旧 B05 摘要 |

对应启动顺序在已固定源中为：

`ValidateStartupContract → PrepareExecutionFoundation → catch-up → StartAdapterAndBuildSnapshots → StartIpcAndPublishReady`。

因此本次诊断定位的拒绝发生在该次启动的 broker adapter 启动与 IPC ready 发布之前。系统 socket activation 可以保留 listening socket；它不能单独证明 execution 主程序已经就绪。原盘点中的 inode 0 / state 02 项也不能解释为独立客户端数量。

## 2. 实际二进制和源码身份

execution payload manifest 明确声明来源提交：

`9682ccade08f936c1ffe48952e3036d06244a684`。

manifest 中的二进制 SHA 与实际文件顺序读取结果相同：

| 对象 | 字节数 | SHA-256 |
| --- | ---: | --- |
| execution 二进制 | 5,832,328 | `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370` |
| gateway 二进制 | 2,018,096 | `e17a4d871b512becaa50d0d67988e234835d3b50d5d88fbf0afd22e317d22c2a` |
| execution payload manifest | 46,553 | `c8d7258efc59bd70c420f4bf61aef114790842af5366bfa738e3ef6f6a62480a` |

gateway 候选目录名中的短字符串未被确认为完整 Git 提交，本文不据目录名宣称完整源码构建身份。实际 gateway 的关键调用顺序另由固定二进制的只读静态反汇编核对；Git 上对应 gateway 文件在上述 execution 提交和已读 f897bdb8 提交之间字节相同。

主要来源：

- [现金重启 catch-up](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)，Git blob `2c25816274a91aa33021b3b5a4d39cbd92aaa503`。
- [恢复状态与检查点装载](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp)，Git blob `44ce2580409cb00cd8040b8f4285793c29c83950`。
- [execution 启动顺序](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_composition.cpp)，Git blob `0a0ea2de3c42e7c941440444e8a272d0b0891688`。
- [gateway 启动顺序](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/tool_host/tool_gateway_runtime_composition.cpp)，Git blob `a9b0ee9919d29d3b1d2bbbda2f043b8610aa7993`。
- [实际配置字段到 state/journal 的映射](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_config.cpp)，Git blob `8508408a5870ec1fab7fd898914168af684232a0`。

## 3. 当前账本的具体失败见证

恢复输入来自该部署的非秘密配置字段。没有打开 token、authorization、fence 或原始 baseline credential 文件。execution 自己持有的恢复检查点是本次只读输入。

| 输入 | 字节数 | SHA-256 |
| --- | ---: | --- |
| 原 OMS journal | 53,092,563 | `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80` |
| execution-owned 恢复检查点 | 192 | `d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447` |

账本共 47,519 行，其中 47,507 行在检查点时间之前或等于检查点时间，之后有 12 行。按固定源码的 source/time/crypto 规则，有 5 个恢复投影事件，其中 3 行属于 catch-up 使用的提交、接受与订单状态类别：

| 原行号 | 类型 | 原记录 SHA-256（不含行尾换行） |
| ---: | --- | --- |
| 47,511 | broker_order_accepted | `2d81185081483117a742d603f3947b81be363cac951bd04b18ab297df08fbcad` |
| 47,512 | place_sent | `b6fe38efd7844e05d0687a4069cc948419a4609b7e6ad929ee4fae380230420f` |
| 47,513 | broker_order_status | `9bdd1acd8ba062c91db71a4ce451985072f667eaca14eae69983a541d183cc87` |

结构核验得到：提交 1、匹配接受 1、execution 记录 0、完整成交闭合 0、合法零成交取消闭合 0。唯一相关订单状态记录不构成源码要求的完整成交或零成交取消证据。

这直接对应 catch-up 源码第 303–309 行：

`accepted && !completedOrders.contains(order) && !zeroFillCancellations.contains(order)`

该分支产生的错误码与真实 execution 日志相同。报告不包含账户、订单号、session、成交数量或原始 journal 记录。

**“没有符合要求的成交/取消记录”是恢复证据不足；它不等于“现实中没有成交”，也不等于可以补写一个取消结果。** 本次没有创建、删除或补写任何账本记录。

## 4. 核验方法、成本与限制

唯一结构核验作业 `1a2af7a00ed-d253-2a38c` 已取得可信 succeeded / exit 0 / durable output 终态。内部 wall 为 0.552702281 秒，CPU 为 0.549332065 秒，峰值 RSS 为 21,216 KiB。这只是读取与字符串/数值关系核验成本，不是恢复服务耗时或模型推理成本。

执行源 `SOURCE.py` 为 19,683 字节，SHA-256：

`ca4f21ae68985568f4d3b533d2209b63c4814ddc6de29d7a1aadf37ec1b1aed1`。

协议为 2,078 字节，SHA-256：

`b4a668a3b5213fa4f6be3cf38ae388868f6391f2da9665716b8de7320ab7c790`。

核验使用纯标准库，逐行先限制字节数再解析，拒绝重复 JSON key，核对最小字段的类型/默认值以及原 source、时间、合约过滤；检查点按原 `sha256:` 前缀规则核验。原 journal 的完整 SHA 与固定值一致，读取期间 metadata 前后相同，env/checkpoint 完成后再次核对原 pin。

以下范围必须保留：

- 没有执行生产 C++ parser 或 catch-up 二进制；这是对固定源码谓词的独立结构转写。
- 没有重验原 credential anchor，也没有替代授权、安全身份或 broker 恢复协议。
- 所有 JSON 行通过本核验的语法及相关字段检查；它没有声明独立重做生产 parser 的所有经济字段语义。
- 初始元数据探针曾用裸 hex 与检查点的带前缀字段直接比较，返回 false。该原探针保留。随后核对原 `Sha256Text` 明确返回 `sha256:` 加 hex，正式结构核验按此格式通过；没有放宽摘要门。
- 0 新模型/权重编辑/训练/推理，0 broker 请求，0 订单，0 服务、guard、ledger 或授权变更。

## 5. 尚未关闭的实际恢复门

本轮关闭的是“当前错误来自哪一个恢复谓词”的诊断缺口。生产行情恢复仍需要符合原合同的真实生命周期证据及正式恢复流程，不能由模型训练、重新启动次数或人为清空账本替代。

后续最小只读工作是围绕上述固定提交身份，核查已有的、能够与原 command/correlation/session/service/connection/client 身份绑定的终端证据。若不存在，应保留 UNKNOWN/未闭合状态，由另行授权的正式恢复流程取得证据。改变风控或使服务跳过 catch-up 不属于本次诊断。

旧研究记录中的独立 observation-only WATCH 通路已有历史试验；它没有被本轮调用、授予 lease 或当作当前行情恢复成功。[该历史范围](https://github.com/TrillionniumFoundation/heptatrader/blob/f897bdb82071939c530e5c3c55ccadcbcb97a6b6/docs/research/wsp_checkpoint_20261221_a467/AUDIT_ZH.md) 与本次真实账本诊断分开保留。

## 公开物料说明

`SOURCE.public.py` 仅将执行源中的两个私有 owner 路径前缀替换为明确占位符，具体替换数量和原/派生 SHA 见 `SOURCE_PROJECTION.json`；此投影未被执行。完整执行源与未裁剪工具回执留在私有证据包。`STRUCTURAL_RESULT.json` 是本次结构核验原始 stdout 字节，已经只包含安全计数、行号和 digest，未重排科学结果。

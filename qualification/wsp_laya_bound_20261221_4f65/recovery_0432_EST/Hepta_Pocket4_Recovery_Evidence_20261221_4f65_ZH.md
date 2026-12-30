# pocket4 恢复阻塞：发布包、完整账本与历史订单证据

日期：2026-12-21；用户时区America/New_York。本报告接续真实训练输入不可用的诊断，保留完整只读原件及独立源码分支复核。

## 实际文件身份与完整捕获

04:04:05 EST读取当前部署文件，`hepta-ib-executiond`为5,832,328字节，SHA256 `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`；实际字节数和摘要与发布清单一致。清单声明源码为`9682ccade08f936c1ffe48952e3036d06244a684`，profile为`ib-paper`。这建立了实际文件到发布清单的对应关系，尚不构成从干净源码独立重建出同一二进制的证明。build-info中的历史授权字段仅是构建元数据，不用于判断当前账户或服务权限。

04:29:13 EST确认实际配置的状态目录和账本位置。04:32:25 EST执行一次受限只读扫描，稳定保留完整53,092,563字节、47,519条JSON记录的账本；读取前后inode、长度和mtime一致，完整SHA256为`1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80`。192字节的HFXR1恢复检查点校验和及内部余额关系通过，检查点SHA256为`d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447`。原操作员基线凭据未读取。

全部账本中有12条事件晚于检查点，其中仅5条落入该版本的外汇恢复范围：订单意图、发送尝试、broker接受、已发送、`PreSubmitted`状态各一条。它们属于同一笔EUR/USD订单，实际事件时间为纽约2026-11-03 17:32:00–17:32:02；没有成交执行事件，也没有符合该恢复分支要求的零成交取消事件。其余7条是连接或数据农场状态通知。

独立源码级复核现已完成：提交和接受的全部真实关联谓词通过；accepted记录的correlation为空在该分支允许，且accepted比sent早1毫秒，符合源码时间条件。唯一`PreSubmitted`不是合格取消终态，0执行事件无法填充`completedOrders`。因此最终`accepted && !completedOrders.contains(order) && !zeroFillCancellations.contains(order)`分支准确返回`IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`，未到达恢复基线交换步骤。独立报告SHA256 `32b43485e39ab990216b67ea32608d7e6439b158aacc53747e176baa0c5ca5c5`，CPU0.002854889秒、wall0.002853106秒；只复核保存的5行及源码谓词，完整账本选择范围继承已固定的扫描与索引，没有重放生产程序。缺少历史终结证据不意味着可以推定今日真实成交为零、伪造取消或前移检查点。[所核对的历史恢复源码](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)。

扫描CPU0.716750054秒、wall0.721158703秒；含打包的总CPU0.766679593秒、wall0.774698136秒，前者已包含在后者中。私有压缩包1,922,467字节、7成员，SHA256 `f563f04ee2887884d39a55279db00ba667d786e1f025e40de34c06319eb5af59`，传输后逐成员及解压后的完整账本摘要均已核对。上述观察没有发起报价、broker或socket请求，没有改变服务、财务检查点、模型或训练状态。


# 五条历史 CASH 事件独立复核

## 结论

五条保存事件满足实际源码中的全部提交与接受谓词。接受事件的 `venue_correlation_id` 为空属于源码允许的情形，不能据此判断关联身份不匹配。接受发生在提交前 1 毫秒，满足不晚于提交且差值不超过 5000 毫秒的要求。

后续只有 `PreSubmitted`，没有 `broker_execution`，也没有 `Cancelled` 或 `ApiCancelled`。因此源码最终状态为：已接受、不在 `completedOrders`、不在 `zeroFillCancellations`。这正好触发 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。此处拒绝的具体原因是缺少已接受订单的经济终态证据；不是已经查获了一条非法成交记录。

## 逐项核验与拒绝位置

独立脚本核对了提交来源、非负订单号、非空会话、账户和执行域、`agent-native`、品种、提交关联标识、有限正数量和无冲突重复提交。接受侧核对了可选请求/关联字段规则、会话/账户/策略/执行域/品种/方向、有限且相同数量、非空服务 epoch、非零连接 epoch、时间窗口和无先前接受 epoch 冲突。完整布尔表均为真，保存在 `INDEPENDENT_REVIEW.json`。

函数先收集所有提交，再处理接受，所以接受比 `place_sent` 早一行不会造成找不到提交。`order_intent` 和 `place_send_attempt` 不进入该函数的经济终态集合。

对于唯一状态记录，源码首先要求 `Cancelled` 或 `ApiCancelled`；`PreSubmitted` 在该处直接跳过。后面的严格取消身份和冲突检查没有被执行。即使保存成交数量与价格都是零、剩余数量仍等于提交全量，也不能将这个中间状态当作零成交取消终态。

根线程另从已经保存的完整账本尾部确认，其他七条 checkpoint 后记录都是品种为空的 `broker_error`，代码为 2107、2103、2103、2103、2157、2158、2104。本独审没有重读这七条；在已核源码中，此事件类型不进入成交或取消终态集合，不能补足此处的经济证据。

## 完整性与来源边界

本独审核了五行 JSONL 整件 SHA、每行字节数及 SHA，与原始选取索引一致。没有重扫或重 hash 完整的 53,092,563 字节账本。五行的完备性范围来自固定捕获回执：原账本 47,519 行，checkpoint 后 12 行，其中 CASH 五行。

192 字节 HFXR1 的九字段结构、带 `sha256:` 前缀的行校验、保存余额等式及所选上下文一致。**原 root/operator HFX1 凭据没有读取或重新认证**，因此不是完整财务锚资格。

被审执行源码来自提交 `9682ccade08f936c1ffe48952e3036d06244a684`：

- [恢复求值源码](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)，SHA `ec1a2a010af230b3b166ac4c8c1926c53647eb92244a940267cdfca2f8f0e916`。
- [checkpoint 与调用上下文源码](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_execution_runtime_state.cpp)，SHA `1f9801d0acac0b654cff244d9e58cf9569f60198145e9735032e522a834361ff`。

已有独立身份回执确认，实际二进制匹配 release manifest，manifest 指向该提交。**未完成独立 clean build，未证明完整的二进制到源码可复现链**。本结论是保存源码和事件的分支解释，不冒充生产应用实际重放。

这些历史记录无法证明今天 broker 上该订单仍在、已成交或已取消。本次没有连接 broker、请求行情、修改账本或财务恢复门，没有生成交易终态，没有启动模型或训练。根线程统一保存完整私包，本独审不重复上传 Library。

## 历史时间与本次成本

Checkpoint：2026-11-03T17:11:23.318000-05:00。本次原件取证：2026-12-21T04:32:25.116816-05:00。下表事件均为历史，时区 America/New_York。

| 事件 | 历史时间 | 保存状态 |
|---|---|---|
| order_intent | 2026-11-03T17:32:00.568000-05:00 | intent_recorded |
| place_send_attempt | 2026-11-03T17:32:00.568000-05:00 | attempt_recorded |
| broker_order_accepted | 2026-11-03T17:32:00.569000-05:00 | Accepted |
| place_sent | 2026-11-03T17:32:00.570000-05:00 | submitted |
| broker_order_status | 2026-11-03T17:32:02.709000-05:00 | PreSubmitted |

独立只读核验 CPU 0.0028548889999999993 秒，墙钟 0.002853105997928651 秒，均计到报告构造前，包含小输入副本保存。新增 broker/socket/模型/生产调用、编译、生产应用重放、完整账本重扫或重 hash 均为 0。

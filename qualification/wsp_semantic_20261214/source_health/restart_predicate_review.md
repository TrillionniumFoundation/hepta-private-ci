# 重启恢复拒绝：固定源代码谓词核对

本次只解释 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 的源代码出口，没有读取账户、订单、日志事件或凭证，也没有修改恢复条件。该错误码包含多个分支，单凭错误码不能定位运行时触发原因。

## 来源身份

仓库为 `TrillionniumFoundation/heptatrader`，API 返回为私有仓库；本包只保留来源标识和脱敏语义，不复制产品源码。实际 release manifest 的 SHA256 为 `6f70823eab97befc03f34f87e51498634754e504d54afebea2da6b357ee85beb`，其声明的 `source_sha` 为 `f7fdb01d1bdeb1e23e0c9d730ddc408dd91ee006`。这两项来自同包的 release 身份核对；本源码审读没有重编译二进制。

从 release 目录名推测的 `12b68ec364bff4c44e182759f82e765c0fafb539` 在 GitHub 未找到，不能拿目录名代替 manifest 的来源声明。

|固定来源文件|Git blob|SHA256|
|---|---|---|
|`HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp`|`2c25816274a91aa33021b3b5a4d39cbd92aaa503`|`ec1a2a010af230b3b166ac4c8c1926c53647eb92244a940267cdfca2f8f0e916`|
|`HeptaTrade/execution/ib_paper_execution_runtime_state.cpp`|`44ce2580409cb00cd8040b8f4285793c29c83950`|`1f9801d0acac0b654cff244d9e58cf9569f60198145e9735032e522a834361ff`|

## 六类直接出口

|分支|谓词含义|
|---|---|
|执行关联身份|已进入执行检查的记录带有非空 venue correlation ID，但与其提交身份不同。|
|执行方向|将 broker 方向规范化后，与提交方向不同，或不属于许可的买卖方向。|
|执行基线|符合全量条件的执行没有对应 instrument baseline。|
|算术或限额|更新后的 campaign delta 非有限、超过配置限额与数值容差，或与原基线相加后非有限。|
|生命周期未闭合|存在已接受的提交，但既没有合格的完成执行，也没有严格匹配的持久化零成交撤销证据。|
|调用方重新验证|恢复器返回成功，但结果未通过调用方对 CASH baseline map 的完整校验。|

精确固定版本的位置范围保留在同名 JSON 中。`ApplyIbPaperFxCashRestartCatchUp` 为核心恢复器，`CatchUpFxCashRestartCheckpointFromJournal` 为上游调用方。

## 上游输入契约与解释范围

调用方使用初始 baseline 中最大的 observation timestamp 作为截点，只收截点之后、属于当前 agent 工具或 broker 来源的事件，并排除单独处理的 crypto。恢复器识别提交、接受、执行、状态四类生命周期记录，逐阶段核对关联标识、session、account/domain/instrument、连接及服务 epoch、方向和数量。

部分不匹配执行记录会先被跳过；如果相关提交已被接受，最终仍可能因生命周期未闭合报出同一错误码。只有部分成交的记录不会完成这个既定的一次重启恢复合同，源测试也明确把仅 partial 的案例列为拒绝。因此不能仅由“有某种执行回调”推出恢复应成功。

最后的 baseline 校验要求正好覆盖 CASH 合约，身份与币种匹配，数值有限，观察时间和 proof 格式有效，并保持 baseline 加 campaign delta 与 observed balance 在既定容差内一致。

这些检查解释了拒绝所保护的输入不变量；它们没有识别本次服务实际触发的具体分支，也没有证明 gateway readiness timeout 或缺少 tools socket 的直接原因。二进制与 manifest 的对照由 source-health 主报告单列，不从源码审读推断运行时身份一致。

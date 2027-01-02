# da2f0758 图像实验：准备阶段失败的实际记录

这次请求已通过正式 Colab CPU600 路由提交。**原调用没有进入科学源码，8 × B8 图像实验尚未执行。** 适配器和路由的权威状态仍分别是 `unknown` 与 `RECONCILIATION_REQUIRED`；没有科学终态回执，云端停止与资源释放均未确认。

## 已建立的证据

冻结来源是 [science_da2f0758](../science_da2f0758/SOURCE_FREEZE.json)：20 个成员、171,045 字节，冻结 SHA256 为 `da2f07584faacd20e93edf20fdeb5fdeace3dfc958610822732949087472c97d`。提交的完整入口是 195,100 字节、SHA256 `52244984eb48f373c0363dc62a5aaf7b6940e1fa3c43d721e0684f6f68516dcb`。31 项合成控制的原结果仍有效，但它们不代表真实图像模型执行。

[PREPARATION_FAILURE.public.json](PREPARATION_FAILURE.public.json) 保留公开投影及原件身份。完整原始阶段链有 18 条、25,052 字节，SHA256 为 `6094cce71f030c8f922b53a9245b32f4a55d49829a9e2d7e729460506c6644cc`。只读核验逐条检查了规范编码、前序摘要、完整绑定和每个 ENTER 对应的唯一 RETURN 或 RAISE，并与原 ledger 的 payload、源码、profile 和源文件身份对应。

关键控制流是：

1. 原提交仅被 claim 一次。
2. `claim_absence_check` 正常返回。
3. `prepare_execute` 抛出 `builtins.RuntimeError`。
4. 后续读取科学状态文件遇到 `FileNotFoundError`。
5. 原适配器捕获准备异常并直接进入状态刷新；科学包装器调用位于准备函数成功返回之后，因此这次原调用没有进入 `science_wrapper_execute`。

被调用的固定 `prepare_remote` 仅验证并创建 stage / claim；它不执行 payload 中的科学源码。未执行科学的结论来自完整绑定链及固定源码的控制流，而非单凭缺少科学事件或状态文件。异常的具体消息和堆栈没有被原适配器留存，不能进一步臆断其网络或远端内部原因。

## 分开的状态

| 对象 | 已观察到的事实 | 不作出的推断 |
|---|---|---|
| 本地路由命令 | exit 0；17,159 字节 stdout 完整持久 | 不等于云端科学成功 |
| 本次原科学调用 | 构建、模型前向、图像 loss、精确 atom 运算、反传、NDU 求根均为 0 | 不表示整个云账号没有其他工作 |
| 准备阶段的远端副作用 | 仍未知 | 不声称 stage 完全不存在 |
| 科学结果 | 没有本次 RESULT 和九个数组 | 不解释为模型质量负结果 |
| 云端停止 / 释放 | 未确认，原字段仍为 false | 不凭时间经过宣称已停止 |
| 原请求 | 禁止重放 | 不提交同一任务的自动重试 |

## 正式关闭计划的结果

正常 `plan-close-private-stage-cpu600` 返回 exit 2。路由报 `CPU600_MAINTENANCE_INCOMPLETE / MANAGER_PLAN_NOT_COMPLETE`，manager 的首个具体拒绝为 **`ORIGINAL_SOURCE_CHANGED`**。该维护合同的固定源族与这次真实适配器不匹配；本次没有修改 pin、注册表、原科学状态或授权范围。关闭计划的 provider 调用数为 0。三层原回执分别以 3,556 / 4,820 / 2,927 字节及各自 SHA256 记录在公开投影中；完整原文另作私有归档。

## Kaggle 的独立只读查询

[KAGGLE_EVALUATION.public.json](KAGGLE_EVALUATION.public.json) 来自随后一次正常 CPU 可用性查询。2027-01-02 15:39:15 UTC，三个既有配置账号的 refresh RPC 均返回 HTTP 401 / `UNAUTHENTICATED`，`authenticated=false`、`ready=false`。没有建立新的 plan、allocate 或科学提交。原返回的 `remote_effect_unknown=true` 是 refresh 诊断字段，不能扩写成算力额度或科学运行状态。

## 诊断中的额外失败也已保留

第一次本地取证脚本遗漏 SQLite URI 的 `file:` 前缀，导致另建一个文件名含 `?mode=ro` 的 0 字节文件，并以 `no such table: events` 退出。原 `jobs.sqlite3` 没有被该脚本写入。新空文件的创建时间与本次诊断绑定后，原字节被搬入独立失败证据目录，没有删除或替换来源库。修正脚本使用 `Path.as_uri() + "?mode=ro"`，只读原行和原事件，随后完成了上面的来源与阶段核验。

## 可恢复性与下一次执行的边界

私有归档包含完整阶段链、原 ledger 行与事件、三层维护拒绝、原始 operator 回执、完整入口及冻结、正常 Kaggle 查询和诊断失败。归档内的原始远端证据包有 13 个成员、131,044 字节，SHA256 为 `7d2e73e5b0957f3c95cef68c7ee53796d75ec3bcc99da8c4a703cf942a4e9c7e`；版本固定传输、ZIP CRC 与各成员摘要均通过。

此前的 import-only Colab 探针已单独完成并释放。它的版本与参数资格不能代替本次未开始的科学环境验证，也不能证明跨主机浮点前向逐位相同。后续若换到 ROG 或其他正式执行路径，须使用独立请求和明确的新环境、资源合同；旧请求及其未确认资源状态继续单列。此次记录不授权生产采用。

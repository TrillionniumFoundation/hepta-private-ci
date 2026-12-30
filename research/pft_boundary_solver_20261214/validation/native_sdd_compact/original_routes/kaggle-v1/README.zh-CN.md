# 同一原生二进制的第二平台验证：输入权限阻塞

原科学请求 `pft-native-sdd-same-binary-kaggle-cpu-20261214-27970-v1` 绑定 Kaggle qiqian。官方计划成功，执行停在私有输入接纳阶段。最终已观察状态为 `RECONCILIATION_REQUIRED`，只有 `input_upload` effect，**没有计算 submit effect，没有云端 ABI 或原生资格结果**。

官方 `hepta-compute diagnose-inputs --request-id ...` 在原身份和原租约下只读诊断，返回 HTTP 403、`PERMISSION_DENIED`、`denied_permission=datasets.get`、`rpc_action=input_get`，`typed_absence=false`。这是新的实际诊断，不回填成首次 HTTP 交换的完整历史。诊断记录原 router/input 记录 SHA 均未改变、`upload_or_create_calls=0`，未释放原 reservation。

不把 403 当成 404，不修改接纳检查，不换账号或 dataset 标识跨过拒绝。`lease_until=0` 不能替代 `reservation_released=false`。这里保留原生命周期阻塞；未发现并执行适用于这一阶段的有类型释放动作。

`remote/` 保存 plan、execute、两次 inspect、只读 diagnose 的 15 份原始文件，25,508 bytes，包含零字节 stderr；全部按来源工具返回的完整 SHA 和 bytes 核验。`readback-manifest.json` 记录各文件身份。诊断控制进程成功仅表示诊断完成，不表示科学计算成功。

运输 v1 source 保持冻结。并行静态审阅发现其失败摘要可对 `validation=null` 二次异常，以及独立子进程 timeout 总额超过任务预算；`../kaggle-v2/` 保留未执行的纯包装草案及 helper 检查。科学 driver、二进制和三份请求未变。这些修订不消除权限阻塞。

随后独立有限状态参数控制任务使用无附件源码路线，不引用本次被拒的私有资产。本条 native 第二平台结果仍为 `blocked_by_private_input_permission`。

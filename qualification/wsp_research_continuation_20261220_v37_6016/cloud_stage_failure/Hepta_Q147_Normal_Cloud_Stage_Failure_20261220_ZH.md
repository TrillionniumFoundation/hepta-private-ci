# Q147 共同问题编译：正常 Colab 输入阶段的真实失败记录

本次正常 Colab 尝试在第一个 1 MiB Contents PUT 失败。完整原始阶段日志、IOPub、实际提交身份和已注册源码共同证明：**这一唯一尝试没有 dispatch 科学包装器，编译调用为 0**。原云业务仍是 `RECONCILIATION_REQUIRED`；我们没有改账本、重投或声称任务已正常终结。

## 已经完成的普通运输和计划

13 个原输入合计 8,011,250 字节，另外上传原 8,545 字节 entry 和 3,109 字节正常输入 manifest，共 15 件。43 个逻辑发布操作实际发生 45 次调用，额外两次分别对应一次缺失必填参数的明确拒绝，以及一次同 upload ID／offset／数据的幂等传输恢复。所有原失败保留，科学协议和输入没有改变。12 个小文件完成完整原字回读；3 个大文件完成原生整文件长度／SHA 提交核验，随后正常 plan 再验证全部输入。没有把大文件提交回执冒充完整反向下载。

正常 plan 确认冻结源、13 输入、45／46 CPU 秒、60 秒 wall、1 GiB 地址空间及全部 18 个声明产物（含两件普通 attestation）。只发出一次正常 execute。控制器本身 exit 0、输出完整耐久；其业务结果明确为未知，因此控制器成功不等于科学成功。

## 本次自身的完整证据

原始阶段快照共 28 行、39,012 字节。独立 stdlib 元数据检查逐行验证 canonical JSON、完整 hash 链、连续序号、所有 ENTER 与唯一 RETURN／RAISE 对应，并从原 entry、实际 contract、profile、runner、capture policy 重建提交 payload SHA。没有导入或执行编译、模型、优化器或训练代码。

序号 19 是第一个 `archive_put ENTER`；序号 20 是 `requests.exceptions.ConnectionError`；序号 21 是外层 `archive_upload` 的同一异常；序号 22 才是刷新状态的 `FileNotFoundError`。没有任何 PUT RETURN、完整 archive 回读、science wrapper、child 或 terminal receipt 事件。178 字节 IOPub 的准备阶段输出明确包含 `scientific_child_started:false`。

已注册 adapter 在同一 try 中先执行 `_stage_private`，然后才调用 `science_wrapper_execute`。PUT 异常在前一步向上传播并进入异常处理，不能越过顺序进入后一调用。这个源码控制流与本次完整绑定前缀共同支持零科学 dispatch；仅凭远端文件缺失不能作此推断。

## 正常后续观察与保留的未知

同一身份 normal inspect 仍返回未知、submit attempts 仍为 1。只读 stage-inspect 找到与原合同完全匹配的 claim；archive、runner request、runner status 在这次读取缺失。随后正常 management reconcile 返回原 runtime／kernel 仍 bound。因此不能沿用其他历史任务的 runtime 缺失结论，也不能将某次读取缺失升级为历史未创建或正常终止。

第一个 PUT 是否在远端留下部分效果仍未知；`ConnectionError` 的底层原因尚未证明。没有把它归因于包大小、代理、平台中断或账号限制。不存在可验证的科学 terminal receipt／artifact manifest，因此未调用 collect 或 release，也未直接 unassign。

所有账户、runtime 身份、完整原始回执及版本字段保存在私有证据包。此公共目录只提供范围说明、源码摘录和原件长度／SHA 清单。后续备用场地需要独立明确的资源包装与唯一执行准入；这里不宣称任何备用编译已经发生。

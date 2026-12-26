# local event v2 来源与入口独立静审

结论：对本报告固定的准备版本未发现阻断。此次只读源码、保存结果和身份记录，未导入研究模块、未运行 tiny、结构回归、event、PMF、模型或参数操作。

## 修复和来源

新 RUN_LOCAL.py 将 TASK 与 source ZIP/manifest 更新为独立 v2，旧数据 ZIP 身份不变。原 8 个运行模块中 7 个原字保持；adapter_join 是已通过资格的严格 legal-action 索引修复。逐个核对 preparation 的 8 个 runtime pin 与恢复目录实际原字，均一致。

inherited_menu_gate 绑定新资格 RESULT 和 outer 的固定 SHA，要求 source before/after 相等、15 方法和 72 API 的完整计数、4 次原合成 root-forward，以及固定实际首败 world0000 的 554/569 状态、9 原行、6 continuation 和 2 join（1 返回/1 精确拒绝）。它复用保存资格，没有再次调用资格程序。已直接读取保存 RESULT 和可信终态；这不是重做其计算。

新增 previous_local_failure 的两件原字使用 checked 读取并纳入 after；要求旧 TASK、失败类型和 FULL_SIX_ACTION_MASK 原消息、completed_worlds=0、源码/输入 after 相等及可信 exit1。旧 cloud 失败证明门保留，未把 local 运行写成 cloud attest 或重放旧 cloud 任务。

## 数学及输出边界

独立比较了 science+serialization 区间：4635 字节及 SHA 5304eb6f1886efe0fb93f7af3a6b764b7a06f89685c123ca24bdde0b8cdd1c48 与 v1 完全相同。除 inherited_menu_gate/main 外，16 个顶层函数 AST 全同；diff 与实际两文件差分相同。原 complete-world、所有 curve cells、原 PMF/event 序列化、控制 reserve、7MiB 总输出和 after 完成门没有放宽。

通过只表示该固定128个已曝光TRAIN的事件计算完成，不提供新world/TEST/模型/参数写入或生产采纳权限。失败前缀和不完整输出仍只能返回失败。

## 本地外层和资源

外层全文审阅；对两个目录名作反向替换后，与已审 v1 outer 全字节相同。实际 interpreter/1050 stdlib、mapped files、源码/请求/审批 before/after 门保持。inner_exit_code 保存真实返回值，final_exit_code另记外层综合状态。

CPU120/125、AS512MiB、150秒 inner alarm、单CPU affinity/nice19、180秒外层及5秒宽限保持。它是进程级资源合同，不冒称 cgroup 或总聚合CPU限制。outer 应由 root 的精确请求施加墙钟限制；本次未执行或检验资源运行效果。

## 仍须由正式入口绑定的事项

REQUEST.template 仍有 original_cloud_failure_review/previous_local_failure 两项 null；必须以根审的真实路径与 pin 填充并批准，不能直接执行模板。source ZIP 的完整 CRC/成员校验由已审 closed_zip 在正式入口执行；本次静审没有调用 ZIP loader 或科学程序。新源包及证据的 hash 仍须以实际填充请求/原终态最终绑定。

# HIA R4 原始执行源与恢复交付

equilibrated_native.py和METHOD_R4_ZH.md逐字来自已保存NativeRaw包，未修改、未重跑。
R4保持R1固定normal/RHS、lambda和R2合同变换，只用预声明ceil(4096*maxabs(DAD))/4096替换A_scale。
实际结果：完整整数参考通过；一次packed HIA成功；十次F64复制与四次完整forward完成，4993行预测与冻结FP64工件相同。

prepare --r1 R1_DIR生成新协议；reference --sha256 PROTOCOL_SHA只在完整参考成功后授权run --sha256 READY_SHA。
复现应使用新目录、原授权数据及固定依赖，不能向原证据目录重写。三个BLAS线程环境变量均须为1。
依赖见DEPS_SOURCE.csv和R1_DEPS_SOURCE.csv；旧packed资格模块的固定COMPILER路径限制仍存在，改变它须新身份及验证。

## 恢复证据边界

环境重连后原临时目录丢失；本交付从已确认Library保存的NativeRaw ZIP恢复47文件并复核原manifest。
原native/参数/forward收据完整恢复；恢复过程没有运行native、fit或audit。
额外exact审计原JSON未及归档，不能恢复。audit_exact_residuals.py从原工具代码逐字恢复且SHA匹配；未在恢复阶段执行。
EXACT_AUDIT_TOOL_OBSERVATION.recovered.json明确是工具输出转录，不是原始精确分数收据。公开RESULT/REPORT据此区分完整主证据与额外观测。
只有已保存主证据用于确认本次原生规划链；生产owner/CAS、其他目标及模型的接受性仍需独立验证。

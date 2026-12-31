# Razr 026：实际签装与316入口修复

026 已完成同签名升级并读回新 APK 身份，原 316 GPU 配置、两用户保存的偏好和无障碍设置保持。44源控制器已经绑定真实签名、安装和构建原件，独立后台虚拟屏中的 MainActivity 正常显示316权重就绪。新316笔记业务尚未执行 Start，未取得保存、重开或完整清理成功。

## 已完成的实际资格

完整生产JAR的791项HOST回归和正式APK构建通过。合成JAR共2806类，5个现有类修改、2个新增、2799个父类保留原字节。APK共48项内容，45项保持原字节，仅manifest、build identity与classes.dex变化；未增加权限、组件或模型/JNI载荷。ABI零豁免、JSON ABI与synthetic闭包通过。

签名仅一次，安装仅一次。新APK为58,933,363字节，SHA256 82811c45ad2f9732e2619a6bfe07234b55e53fa9d8bed85ddd1ee31f3e68f6ee。安装原件完整读回核对；220条原升级命令有记录。两用户installed/hidden/suspended/stopped/enabled在before/preinstall/after三份原dump一致。安装没有Activity启动、界面输入或清数据，APK无INTERNET权限。

44源控制器的实际HOST预览检查38个内联源链接、185个原定义；固定装配输出53个文件，真实已签装026绑定完成。55项结构与40项原API检查保留原本地HOST fixture来源，没有改写成手机或AI MAX重跑。新拒绝消费者保留原Start、运行时、terminal和释放权限。当前316范围为原UI手动选择工作资料NotallyX、有限引号标题/正文、GPU稠密层与Java StrictMath F64状态。

## Hexagon R4独立真机数值结果

R4使用冻结CUSTOM_SCALAR_FP32及BASIC profile，在升级026之前实际执行。1,344个事件、14,784条dense硬件执行回执和正3004事件均完成；595,392个参考标量零违规。独立读取69,096,868字节原轨迹并重算全部误差，逐文件核验459条原命令的918份stdout/stderr。原native耗时60.378627165秒，在原180秒界限内退出，双次原PID缺席、自有18文件/4目录清理及App/无障碍不变均核实。

这是shell UID下的独立数值实验。硬件precision-observed和hardware-FP32-claim字段保持false；未接入026 APK，也未取得316 NPU App业务资格。原profile日志保存遍历完成标志、事件数量与正3004时值，没有每个节点/父边，不能重放不存在的树结构。原R2失败和所有容差保留。

原App观测窗口1500ms仍需真实验证。单事件11次dense的中位墙时约41.7525ms；64候选的简单外推超过窗口，但实际App候选数、Java/JNI与观察开销尚未测量。027候选需实现明确的双时钟绝对期限、原模型owner生命周期及native retire/drain，保留Java F64状态；不会以扩大期限或删减候选替代性能资格。

## 应用修复与当前未完成项

GeneralAppStartAssetAdmission分离旧资产与316路径，LeasedStemStartAssets验证stem、phone-head、配置来源和原RuntimeGeneration，保留原StartAttempt与handoff。携程修复只在原认证初始化prepare中丢弃完整不一致样本并完整重读一次，保留cookie/Binder/资料身份和原期限。旧025 helper A2释放的独立实际证据仍保留；它不改变旧Start业务失败。

本次026 UI准备中已创建独立后台屏、打开原应用选择器并完成一次目录滚动，主屏/外屏输入为零。尚未核验手动Notally选择、预算改变或业务Start。随后runtime gateway明确返回tunnel_client_not_connected；原会话最终状态与释放请求未读回，不能将租约经过当作清理成功。恢复后需按原任务/幂等记录核对，避免重复安装或不确定输入重放。

## 证据

- package/ACTUAL-SIGN-INSTALL.summary.json：实际签装和原件SHA。
- qualification/ACTUAL-CONTROLLER.summary.json：44源绑定及UI验收边界。
- device_r4/ACTUAL-DEVICE-RESULT.summary.json：独立R4真机及完整离线复核摘要。
- qualification/ACTUAL-COMBINED791.summary.json与package/ACTUAL-BUILD.summary.json：原构建阶段记录。
- release-only025/ACTUAL-A2.summary.json：历史025自有helper释放。

这些公开摘要删除私有定位符与界面/设备身份，原字节SHA分别保留。完整原始记录与操作副本仍在授权主机。通用foundation model、自主RSI、购物/航班、全App验证及最终清理均未完成。

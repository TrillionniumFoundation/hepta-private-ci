# Razr 025 本地后台执行：已签装，316 任务在交接前未启动

025 已完成同签名安装和原 UI 模型配置。新 316 状态备忘录测试的原“开始任务”按钮只点击一次，随后仍未生成业务 task ID，原观察器记录 `PRE_HANDOFF_REJECTION_OUTSIDE_THIS_MEMORY_CONSUMER`。这是未通过的手机业务测试；HOST 资格检查没有替代它。

## 本次实际完成

- 025 APK：58929267 字节，SHA256 `2cf5215b6cae7e38c8273e8f3f5f7c7e9621f4bb64a8f9556b7082fc219ba1c8`。
- 实际组合 JAR 共 2804 个类，26 个类更改、31 个新增；原 024 MainActivity 字节不变。
- 实际 JAR 保留的旧路径 470 项检查通过。实际 025 controller 的 53 + 122 + 60 项 HOST 检查通过。
- 安装保留应用数据、配置和无障碍设置，安装过程没有启动 Activity 或输入手机界面。
- 原 UI 在自有虚拟屏幕内选中并保存 `hepta-leased-stem-gles31-f64-state316-notally`；设置会话按原协议释放。
- 新 025 MainActivity 显示就绪。随后读取的原 048 恢复历史、idle 和归档链接仍一致；历史 native cleanup 继续记录 unknown。
- APK 没有 INTERNET 权限。本地模型与第三方应用各自的业务联网应区分。

## 新 316 任务实际结果

原 Start 的前后配置一致：738 字节，SHA256 `245ecf3417354c9897823be950272e60e4b2129146a7c900d9116c2e1e9893d7`。原 Start 及后续观察均未取得业务 task ID；`business_launch_attempted=false`、`phase=not_started`、`goal_verified=false`。具体拒绝内容尚未从原始拒绝记录和新鲜界面取回。

这次测试没有证明 316 GPU 执行、备忘录完成或新的 NPU 路径成功。旧 control/task_result 文件保持历史身份，没有算作新任务结果。断连时外层 helper 的释放尚未核实；900 秒租约经过不能替代当前资源释放证据。

手机主屏和外屏未接收本次 Start 的输入。原输入属于 Hepta 自有虚拟屏幕；没有采用主屏补救。

## 模型的实际范围

该组合含 39368 个 F32 参数和 30 个 F64 记忆参数，输入为已识别的 32 维数值，递归状态为 316 个 F64 值，readout 使用 71 维特征并输出 28 个头。稠密部分使用 Adreno GLES F32，状态递归使用 Java StrictMath F64；HIA 提供原生数值检查。它还不是通用手机大模型或自主 RSI，当前手机工作流范围为有限的 owned NotallyX 标题/正文任务。

此前 GPU 022 和 NPU 024 的备忘录工作流分别有自己的成功证据。025 的新 316 任务需要独立通过；不能沿用这些旧任务的成功结论。

## 当前三个独立阻塞点

1. **316 普通 Start 路径**：就绪和保存配置已观察到，但原业务交接前未启动。离线已确认继承的 GeneralAppStartModelAdmission 仅有旧 HcsnModel 单载荷 gate，没有 316 双载荷准入。精确原 gate 的 8 项测试件复现通过；实际025配置、已修改的Engine回调和原拒绝记录仍需对照，未宣布手机具体拒绝码。
2. **京东/携程**：京东 024 在可见轮播节点的缺失 child 处没有形成完整观察。携程 024 的首因是权限页切换期间的一次不一致读取，当时仍有约 12 秒原请求余量。两者均未完成真实查询。
3. **Hexagon 新 316 FP32**：R2 finalize 了 12 个图，但首个执行返回 6006；SDK 将其定义为 `QNN_GRAPH_ERROR_SET_PROFILE`。R4 只将 DETAILED profile 改为 BASIC，原数值容差、实际正向 3004 事件及原生退出要求保持。R4 尚未做真机执行。

## 可复核内容与恢复位置

`ACTUAL-PROGRESS.json` 是从原实测回执提取的公开摘要，保留原件大小和 SHA256，不含私人手机界面或签名材料。公开摘要不是原回执的替代字节。

运行环境身份绑定的签装脚本及原始手机记录保留在授权主机；公开索引记录它们的来源与缺项。此次检查点不宣称完整 025 源码发布或最初 Gradle 源码恢复完成。

2026-12-31，设备工具曾返回 `tunnel_client_not_connected`。随后 tunnel 恢复；Mac 与 pocket4 可达，AI MAX 的 SSH 仍失败，返回 `proxy dialer did not pass back a connection`。恢复 AI MAX 后应先读取同一个 316 会话及原拒绝现场，核对真实释放状态；不得重复点击 Start，也不得因租约过期宣称已清理。期间的源码审阅、Git 提交、报告更新和连接诊断没有产生新的手机动作。

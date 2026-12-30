# 从真实波形到原生 Android 触屏写入

在与[原生表单试验](../android_lab/README_ZH.md)相同的隔离边界内，新建 API 36 x86_64 临时模拟器。应用零申请权限，未访问真实手机、已有模拟器、个人应用、账号、通信或外部服务。编译、签名、安装、AVD 名称、API、卸载及临时目录清理均按入口检查。[本轮记录](../results/android_touch.json)保留运行摘要与第一次 Java 8 lambda 编译失败。改用匿名 Runnable 后再构建通过。

- 主机只接收 [FSDD 的固定 120 个样本](../SPEECH_DESK_PROTOCOL_ZH.md)。从波形重新执行四套 HIA 读出，合计 480 个数字，用固定顺序和摘要约束输入。预测经过固定摘要核对后才允许进入应用操作。标签仅用于主机评分。
- [Activity](DraftActivity.java)没有读取预测。每轮独立排列 10 个数字，在键盘顶端显示 9 位轮号。[测试程序](DraftProbe.java)在刚创建的 AVD 使用 UiAutomation 屏幕像素，在帧中搜索标记，校验轮号及十个位置的七段取样。算法不知道 Activity 的排列。已找到的每帧使用相反末位的轮号再解一次，480 次都拒绝。这仅检验轮号错配，不能排除真实系统的屏幕变化或重放。
- 选定后发送 SOURCE_TOUCHSCREEN 的 ACTION_DOWN 与 ACTION_UP，Activity 读取实际坐标、布局和当前轮，写入应用 SQLite。只有重开只读句柄、完整性检查与所有键值按序相符才能通过。没有直接调用按钮回调，没有保留截图。测试夹具及模型预测通过主机传入，端上执行视觉选择和触屏写入。

## 结果

480 次手势入库全部与各自的预测一致。手写父、一次正保护、正负第一与第四代分别正确 70、81、82、83 次，各自分母 120。多个系统重放的是相同录音。必须把识别错误记入任务失败。若以第四代为例，端到端任务成功为 83/120。这个屏幕有已知几何和色彩约束，不支持任意布局或通用应用。另见 [Android 整数推断与桌面像素链](../SPEECH_DESK_ZH.md)。

在研究目录下运行 `python3 -I -B android_touch/run.py fsdd_public_pinned.zip acoustic_guard.so`。需要与[最初的资源说明](../android_lab/README_ZH.md)相同的本地 SDK 与 KVM，另需 CPU Python、NumPy、声学材料和与 [phone_guards.py](../phone_guards.py) 匹配的动态库。每个 APK 临时签名不同，摘要只标识该次运行。测试代码仅供自行创建的隔离 AVD。

# 手填相位权重在桌机与 Android 上重新计算

[手填笔迹对照](../../PEN_HOLD_ZH.md)的 7494 份坐标固定不动，来自 PenDigits 原训练分区，在这里仅作评测。验收问题是跨数值实现重算能否逐条保持，以及两个应用能否真正保存、撤销并读回结果。它不产生独立的识别率估计。该分支的 24 通道基座有单独的[原生 HIA 实现](../../PHASE24_NATIVE_ZH.md)。Android 端执行 Java 译本，未在 ARM 手机上执行 HIA。

## 如何避免只复制输出

[导出程序](../../pen_export.py)将[参数包](../../weights/pen_phase.json)还原为 504442 字节的模型体，包括标记、88 个 64 位定点量、262 条手填曲线的类别、三种倾角的 8 个时刻各 5 个偏移的二元坐标和方差读出。随后是 4 个字节的行数、119904 个原始坐标字节。全包 624350 字节，SHA-256 见 [expected.json](expected.json)。没有查询行标签或逐项预测。对照摘要在宿主判定成功时使用。APK 只含测试代码、清单和此包。

[前向](Ink.java)从坐标计算位置信号与方向项、独立递推两套相位状态，再算八路类别。大比值用商余逐位推进，防止放大后溢出。启用反馈和屏蔽反馈的两套轨迹分别做摘要。各头按原始行序输出 7494 个无符号字节，共 59952 次决定。桌机在写出后分别核算各列摘要，Android 在读回后独立检查每行并重算摘要。与原 HIA 加 NumPy 参考的八组输出以及两套轨迹完全相同。第八列是倾斜扩展的融合，数字和 29659 只用作应用聚合核查。

|目标|实际执行|收据|
|---|---|---|
|桌机 JVM|从无标签坐标重算，计时 8.55 秒，卡包身份和全部输出摘要固定|[jvm.json](jvm.json)|
|LibreOffice Calc 24.2.7.2|独立本地配置、隐藏窗口，保存 ODS 后只读重开，检查行号及八列共 67446 个单元格、表头、COUNT 和 SUM|[calc.json](calc.json)|
|Pocket4 接入的 Droidloom x86_64 API 37|已签名、零声明权限、仅测试用的应用在 Android 内重新计算，写入私有 SQLite，故意把数字改为 99 后回滚，关闭只读重开并逐行比对，最终卸载|[android.json](android.json)|

首次运行未收到肯定的执行结果，卸载检查也失败。复查发现本次唯一测试包仍在，核对设备上的 APK 与编译产物摘要相同且没有运行中实例后，在该包上独立执行成功，卸载返回成功，包路径消失。首次原因没有确定。加强测试器的包摘要、注册和清理检查后，另一次完整重跑通过计算及清理，但收据计数变量被循环复用，导致序列化前报错。修复后从空环境重新完成，最终记录包含首次就绪、首次清理成功。计时包含了安装、检查和清理，两个平台的计时不作速度比较。没有获取用户屏幕或操作其他应用数据。SQLite 的回滚只覆盖同一应用的事务，不能保证别的服务也可撤销。

## 复算

从本研究根目录开始。SOURCE 和 ELF 的制备见上方手填笔迹对照。需要同一数值环境、JDK、Android SDK 35 和 build-tools 35.0.1，ANDROID_HOME 指向 SDK。Calc 环境含 Python UNO。PACKET、NEW 和 FRESH_ODS 均为全新的绝对路径。后两个设备可以分开，在仅连接一台已授权测试用 Droidloom 的宿主上使用相同的 APK、构建收据及期望值。

```bash
python3 -I -B pen_export.py "$ELF" weights/pen_phase.json "$SOURCE" "$PACKET"
cd results/penapp
python3 -I -B ink_desktop.py "$PACKET" expected.json "$NEW"
python3 -I -B ink_calc.py "$NEW/page.bin" "$FRESH_ODS"
python3 -I -B ink_probe.py "$NEW/ink.apk" "$NEW/build.json" expected.json
```

比较轨迹、逐头决定和读回计数。时间、ODS 元数据、随机隔离包名、临时签名与 APK 摘要会随构建变化。没有将签名材料、APK 或逐例输入输出放入研究目录。

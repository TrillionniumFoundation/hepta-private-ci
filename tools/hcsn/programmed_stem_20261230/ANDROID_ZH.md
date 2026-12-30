# 在 Android 运行完整的笔迹预测

将已冻结的 810 × 192 读出逐行按最大绝对值量化到有符号 16 位，保留双精度比例并从量化中心重新算偏置。输入流 HPC1 含 27 个 θ 模态的步进系数与质量、原型类别与权重和 3,498 条原始坐标。**不含测试样本真值。** 评测集来源和许可见 [PEN_PROTOCOL_ZH.md](PEN_PROTOCOL_ZH.md)。此项为公开结果后的移植复核。

[PenDevice.java](PenDevice.java) 在 Android API 37、x86-64 的运行时逐笔计算坐标和速度、带方向的双极驱动、两个 HCSN 状态、全部 θ 模态、差分和最大响应类别。执行位置为 Pocket4 的 Android 环境。桌面 JDK 以 Java 8 目标编译，Android SDK D8 产出 5,104 字节 DEX。Android 测试目录为本次新建，运行结束后移除两个新增文件与目录。没有安装 APK。该次运行的循环耗时 1.516 秒，含顺序输入，排除模型装载、DEX 编译、传输以及结果摘要。单次结果没有功耗或速度比较含义。

|读出精度|CPU 对 F64 同判|CPU 正确|Android|
|---|---:|---:|---|
|8 位|3,494|3,155|未运行|
|12 位|3,497|3,155|未运行|
|16 位|3,498|3,154|3,498 个预测的有序摘要与 F64 一致|

设备侧保留 [运行结果](ANDROID_RESULT.json)。主机 [导出记录](DEVICE_EXPORT.json) 和 [冻结结果](PEN_TEST.json) 有独立摘要。量化效果须在新样本再次检验。Java 版使用双精度指数和累加，不执行 HIA ELF。另有 [图形输入回放](DEVICE_FIXTURE.json)，在桌面和移动 Linux 的隔离 Xvfb 服务器上用真实键盘事件输入先前计算的 20 位数字到自建 Tk 测试表单。Android 仅做该字符串的临时文件读写。此回放不把模型生成的动作帧送给真实应用。

## 复验

在本目录运行以下命令，DATA 指向含原始 pendigits.tes 的目录。使用新的空输出目录。桌面 Java 与 Android 工具可以在不同设备运行。仅限已授权、ADB 仅连接一台目标设备的开发环境。

```sh
OPENBLAS_NUM_THREADS=1 python device_export.py DATA weights/paired.npz sample.bin
javac --release 8 PenDevice.java
d8 --min-api 26 --output . PenDevice.class
sha256sum classes.dex sample.bin
```

若工具版本不同，应独立核对源、字节码与输出。将 classes.dex 和 sample.bin 用 adb push 放入该次新建的临时目录，DEX 为只读。将 CLASSPATH 设为 DEX 的绝对路径，在目标的临时目录内运行 `app_process /system/bin PenDevice < sample.bin`。按顺序输出样本数、预测向量的 SHA-256、循环耗时纳秒数、首二十个预测的十六进制。只清理由该次实验创建的文件。
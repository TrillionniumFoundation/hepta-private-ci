# 复算入口

1. 需要冻结的 leased_stem_20261230 模型目录根（含 tools）、同版 results/lease、已按原 hia_kernel.py 独立编译并有 build.json 的 Linux x86_64 原生内核目录、Python + NumPy 与支持源文件启动的 JDK。先运行 CPU 校验。入口不要求接入设备。所有命令均从实验目录运行。

~~~sh
python3 -I -B lease_check.py "$ORIGINAL" "$LEASE" "$NATIVE"
python3 -I -B check_mobile.py
~~~

首条命令自动导出临时二进制权重，执行 JVM，比较原生仿射核和宿主联合计算。耗时允许变动。第二条命令只复核已封存的聚合收据，检查源码身份、四臂数据库摘要、数字、观测与卸载状态。收据是实验进程记账，没有第三方硬件证明。

2. 构建新副本需 Android 35 SDK 平台、build-tools 35.0.1 和 javac/keytool。仅在空的私有临时副本中构建，确保 lease.dat 和 app.apk 不存在。APK 仅接受固定权重摘要，每次生成新测试包名及独立短期签名。生产密钥和用户数据均不参与。

~~~sh
umask 077
python3 -I -B lease_export.py "$ORIGINAL" "$LEASE" lease.dat
python3 -I -B pixel_build.py app.apk > signed.json
~~~

3. 仅在明确授权的、单一专用 Droidloom x86_64 SDK 37 沙盒中运行新版本的验证。将本次签名的 APK、本次 signed.json 以及同版 pixel_probe.py 按 SHA-256 复核至私有临时目录。签名清单包含临时随机包名，须留在私有目录。主实验已完成的副本不重复安装。

~~~sh
python3 -I -B pixel_probe.py app.apk signed.json
~~~

程序会再次验证唯一设备、配置、签名收据和 APK 摘要。拒绝已存在的同名包。每阶段只操作新装包自己的 Instrumentation 和存储。窗口采集失败直接失败。finally 先读回确切安装包摘要，再卸载本包并核实消失。提交版 build.json 从签名收据移除随机包名，phone.json 由外层传输核验器追加 driver 字段（即启动时已校验的 pixel_probe.py 字节摘要）。不交付 APK、私钥、设备序号、界面截图或数据库。

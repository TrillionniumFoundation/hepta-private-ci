# OpenPI 的 Calc 到专用 Android 状态接力

本次复用[桌面实验](../DUAL_DESKTOP_ZH.md) 所列的 24 例受控 TRAIN 任务。桌面复开 Calc 后得到的 264 行有序数据，经过私有传递进入一次性 Android 测试应用。应用对收到的行做形状和顺序检查，在自己的 SQLite 内按会话键和主体联合索引。它自行执行状态登记、版本查询、撤销并重开核对。它不在手机上重新推理自然语言。原来对地点和否定的误判仍计在桌面报告里。

仅在单台就绪、系统属性完全匹配的专用 Droidloom 环境测试。SDK 37，x86_64，测试包无权限、不可备份，无外部界面操作。登记、撤销、只读重开三次 instrumentation 均核对传输摘要及预定状态。93 次拒答不显示当前值或历史，36 次成功的非空历史均有原轮标记。21 次稿件改变，余下 3 次不写。撤销后 24 次过时查询为空，24 次重复撤销未改值。还核对了临时事务回滚、未知主体和只读完整性。最后按安装摘要校验后卸载，核实包已不可见。三次应用启动和事务回滚不等于断电测试。手机端 install 至清理约 3.16 秒，不含桌面构建、传输和 Calc 耗时。

## 复算

先按桌面说明生成私有 wire.bin、handoff.json。仅在本地 Android SDK 35、build-tools 35.0.1、Java 工具链齐备时构建一次性签名 APK。

```sh
python3 -I -B table_build.py PRIVATE/wire.bin PRIVATE/handoff.json PRIVATE/app.apk > PRIVATE/signed.json
```

以下命令仅限获授权的专用隔离模拟器主机，不得在用户手机或普通桌面运行。先核准软件包、测试源文件及数据摘要、单实例与测试系统属性。三份 PRIVATE 文件与 table_probe.py 须通过同一私有通道传递。重试前单独检查前次状态。

```sh
python3 -I -B table_probe.py PRIVATE/app.apk PRIVATE/signed.json PRIVATE/handoff.json
```

提交物保留测试包源码、包名与聚合，不带设备标识、签名材料、APK、逐行数据或数据库。
# 训练选区在 Android 私有数据库的版本重放

输入限定为同一 SQA TRAIN 投影和固定的 initial、g6 两份坐标输出。pack.py 逐文件核对固定 SHA256。训练参考不进入此流程。压缩数据只有顺序、表尺寸、轮次和两套行列位图。没有表格文字、问题、答案或人员标识。位图对应个体决策，须在专用临时目录保管，禁止发布。

每轮按位号 r·列数+c 编码。共 12,276 问、4,257 段，501 问的两版选区不同。版本 0 为初稿，1 为改稿，2 为已撤回。未改项保留版本 0。每次写入需同时匹配原版本和当前位图。撤回从数据库原始位图恢复，版本不倒退。逐轮序号、表尺寸、轮次、版本及位图都有独立预期的全表摘要。

`check_packet.py` 单独在桌面临时 SQLite 执行三个快照，复算两版选择格为 78,761 和 77,930，版本与位图全表摘要一致。此单项没有接触 Android。应用不在手机上重跑表格模型，也不展示原始表格文本。

## 私有复算

在本目录运行。PRIVATE 须事先创建并限制为本人可见，投影与预测保存在授权研究机。先用 Python 3 生成本机专用输入。

```sh
python3 -I -B pack.py ../../../train1/input.jsonl ../../../base2/initial.jsonl ../../../edit1_bounded/g6.jsonl PRIVATE
python3 -I -B check_packet.py PRIVATE
```

构建要求 Java 编译器、Android SDK 35 和构建工具 35.0.1。构建自动生成唯一测试包名和临时签名，声明零权限并关闭备份。APK 包含逐项预测，只能走本次授权的私有通道。

```sh
python3 -I -B table_build.py PRIVATE/wire.bin PRIVATE/handoff.json PRIVATE/app.apk > PRIVATE/signed.json
```

手机端仅限获准的隔离测试主机、单一就绪测试实例、Droidloom、SDK 37、x86_64。禁止在普通 PC 或用户手机调用。专用主机须重新核对 APK、签名收据、脚本及位图文件身份。仅运行自身 instrumentation，不读取其他应用或屏幕。测试结束按所装 APK 摘要核对、卸载并复核包不再存在。

```sh
python3 -I -B table_probe.py PRIVATE/app.apk PRIVATE/signed.json PRIVATE/handoff.json
```

安装、签名、包信息、原位图、程序内数据库均不公开。收据只报聚合。

## 本次执行状态

专用设备预检时四项环境属性匹配。后续传输请求被系统拒绝，未收到第二个 APK 的构建、安装或运行回执。只认可 local_packet.json 中的桌面位图重算。早一轮 OpenPI 的 Android 成功收据不能替代本题的手机验收。
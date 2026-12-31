# 六槽私有测试面板五阶段宿主驱动

只完成合成终端输出回归。此包不含 APK、签名、真实日志、预测、身份或设备数据。开发测试没有调用 adb、设备或用户界面。模拟通过不证明 APK 能安装、模拟器支持 PixelCopy、端上五阶段可用或清理已完成。

## 版本与范围

只读参考 TrillionniumFoundation/hepta-private-ci 的提交 26a310c2aecd1a17f8dff0e87654d5322cdb5722，目录 tools/hcsn/renewal_organ_20261229/results。上一轮 lombard/action/action_probe.py 的 blob 为 d3b0b0dc4f1cfa6f0647fe3ef8c6d1c74380b901。六槽源码位于 six/app，SHA256SUMS 的 blob 为 77c934b58b7fb60ca1eb323440d3dc558ebefc57。驱动按该清单锁定 七个源文件，包括 SixBoard、SixSight、SixFlow、SixActivity、SixProbe、AndroidManifest 和 six_build。APK 必须是专用测试应用，已由可信的同版本构建器在独立构建机核验无权限与签名。这里不再实现 Android 签名验证。

常规合成回归用 /usr/bin/python3 -I -B six_driver_test.py。脚本将外部程序启动入口改为拒绝，唯一传输对象是 Sim。ZIP 内的 manifest 和 dex 是无效占位字节，临时文件随回归结束销毁。36 个场景中只有一份完整模拟回执成功，35 个异常路径均未报告成功，包括包已存在、环境不符、安装应答丢失、目标切换、内容变化、重复键、截断、阶段错误、命令失败、超时和卸载未核实。成功与失败时都核验了命令行保密、文件权限和原始字节。模拟没有覆盖 Android 系统或工具版本的其他输出格式。

## 授权宿主接口

以下只供运行负责人在此前批准的专用 Pocket4 Droidloom 沙盒上独立复核。未获相应授权时只跑上面的 mock 测试。只允许一个信任的测试宿主、已连接的单一专用模拟器、受信任 adb 和非并发安装环境。服务端已就绪时运行，不能改用于个人设备。软件只能核对自报配置，不足以证明硬件来源。

~~~sh
/usr/bin/python3 -I -B six_driver.py --pocket4 TEST_APK SIGNED_JSON SIGNED_JSON_SHA256
~~~

TEST_APK 是六槽构建产物。SIGNED_JSON 是归档 six_build.py 生成的完整 JSON 原始文件，SIGNED_JSON_SHA256 是构建方在传输之前对原始字节取得并另行确认的 64 位小写十六进制摘要。换行也计入摘要。若不独立建立该摘要的信任，单靠同一来源的包和回执不能验证发布身份。无需传真实标签、原序映射或个人数据。不要把主机 private.json 复制到设备。

标准输出只有一行目录回执，例如 {"directory":"/tmp/six_receipts_随机后缀"}。在运行前打印，便于跨进程中断后定位已留存的材料。目录创建失败或参数格式不对时可能无输出。退出 0 要求五阶段均通过并核实自建包已不存在。退出 1 表示校验失败，退出 2 表示调用或本地写入异常。只获取目录路径或阶段文件不构成通过。宿主还须核验最终 summary.json 和退出状态。

- summary.json 只含固定阶段、完整阶段数、耗时和清理状态，不含逐行内容。仅这一份适合发送给研究汇报端，正式应用能力还需要独立评分。
- phases.json 是实际读取的七个字段按阶段组织的私有 JSON。只有五阶段完整时生成。若中途失败，partial.json 仅保留通过校验的前缀。五阶段均完整但清理失败也可能留有 phases.json，此时总体仍判失败。
- 每次实际调用 instrumentation 后，将标准输出与标准错误的原始字节分别写入对应阶段的 .stdout 和 .stderr。超时保留已有的部分输出。原始记录、private_read、逐项恢复结果、APK 和构建材料全部属于私有暂存，不要打印、贴入消息或纳入提交。目录权限 0700，文件 0600，使用排他创建和同步写入。宿主完成核验后按其私有数据策略清理。
- 运行负责人在隔离评分主机内用原版 six_score.load([phases_json_path]) 取得原始阶段对象，分别传给 six_score.verify(folder,phases,android=True) 与 six_score.recover(folder,phases,android=True)。folder 是原有的、已核对 packet、order 和 private.json 身份的私有目录。仅在独立验证表内评分，严禁打印恢复值。四槽、六槽正确性由获准的离线评价端另行计算。

## 状态和故障

执行前锁定已签名 APK 字节和大小、七个来源摘要、两份只读资产和对应语法。仅对一个 ready 且 ro.hardware=droidloom、ro.product.model=Droidloom、ABI=x86_64、SDK=37 的目标继续。每次定位都要求目标标识一致，标识只存在进程内。先核验唯一随机测试包缺席，安装禁替换、禁授予权限，无屏幕、通知、摄像头或系统触摸路径。按设备上的 base.apk 摘要和专属 instrumentation 名称核对，随后按 ingest、resolve、interrupt、undo、read 顺序各启动一次。每次操作前后重新核验身份，不因超时或未知状态重复阶段。

按可信资产在宿主独立计算语法有效数、转序冲突、触摸与读帧数量、SQLite 版本和有序行摘要、隐藏或显示时的读回码。必须逐字段完全等于真实原始回执，且结束码唯一并成功。原始记录取自子进程，未使用预期值代填。除空行之外，未知终端行、额外字段、诊断或 stderr 均保守拒绝。测试应用的 interrupt 是显式回滚，不可据此声称完成断电恢复。顺序绑定可逆，证明传输一致性，不证明用户意图或授权。

退出路径只在已经确认本次安装且再次核实设备、包路径和 APK 身份后，才最多申请一次卸载自己的唯一测试包，并交叉核查路径与精确包名过滤为空。安装应答丢失、身份变化、卸载状态超时或权限不足标记 manual_review，不能擅自清除不确定归属的包。外部强杀或宿主故障可能打断 finally，缺少最终回执一律视为未确认。设备状态变化与任意用户并发安装之间不存在跨命令原子锁，专用隔离环境仍是前提。

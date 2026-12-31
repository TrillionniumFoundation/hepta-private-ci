# Android 私有窗口视觉操控结果

## 结果与边界

本次终端为专用 Droidloom 模拟器，Android API 37，ABI x86_64。所有内容为手写合成任务。第二版在本应用私有的 Presentation 窗口中显示数字提示，接收自己的触摸，在 SQLite 内保存顺序、重新打开、撤销并复查。全部 251 帧都经 PixelCopy 从本应用的局部窗口读取。View.draw 备用路径触发 0 帧。126 次应用内触摸均由该应用自己的 View.dispatchTouchEvent 派发。没有系统级触摸、系统截屏、其他应用操控或真实用户手机测试。

| 阶段 | 窗口帧 | 应用内触摸 | 核验 |
|---|---:|---:|---|
| ingest | 167 | 84 | 14 个顺序均复原并保存，固定坐标基线 0/14 |
| interrupt | 28 | 14 | 14 个有意未提交的撤销事务回滚，原状态保留 |
| undo | 42 | 28 | 14 次撤销，14 次重复撤销被拒 |
| read | 14 | 0 | 再次打开，原有选择全部清空且版本已前移 |

14 个布局中，14 次完整遮挡均未触摸，14 次有意丢弃的首触均在重新观测后恢复。固定坐标对照也实际派发触摸，草稿随后从库恢复。首阶段额外记到 2 次不满足撤销条件的请求，它们没有修改状态。固定坐标、故障注入、复核动作均计入总触摸数。手机端安装至清理核查约 34.296 秒，未计构建、私有传输和连接器等候。

打开原窗口的首次尝试在首帧检查时抛出 IllegalStateException，0 帧、0 次触摸，具体失败原因没有证据可以进一步确定。保留上级目录中的原实现与 window_attempt.json。首次尝试耗时 7.96 秒。第二版保留相同 Eye.java 和 BoardActivity.java，把界面移至独立的应用私有窗口。两次回执均表明校验了安装摘要、零权限并卸载核验完毕。

## 可复核来源

- 成功版本在 private_presentation 下。pixel_probe.py 在读取单台设备就绪状态之后，核对 ro.hardware、ro.product.model、ro.product.cpu.abi、ro.build.version.sdk，任一不符即停止。其 receipt.json 文本中的 hardware 是模拟器产品名。驱动另按包名和安装摘要核对目标，结束时检查同一测试包已不存在。未保留序列号或账户标识。
- PixelProbe.java 的 initDisplay 创建只承载本应用内容的 VirtualDisplay，并验证 FLAG_PRIVATE。其 see 方法确认窗口与测试面板属于同一视图根，再把矩形限制到该面板。只向这个 Window 发起 PixelCopy 请求。若换成自绘，帧数将另记为 view_frames，现有核验器不接受该情况作为窗口实测成功。
- 选点程序 Eye.java 只接收位图和尺寸。识别器和布局渲染共享七段字形约定，不能由这些数字推出自然图像或一般 OCR 精度。视觉模板、短时记忆和故障范围见 PIXEL_PROTOCOL_ZH.md。PIXEL_GUARD_ZH.md 的附加标记及 PIXEL_DELAY_ZH.md 的新衰减权重均只做过 CPU 侧复算，未混入手机结果。
- 触摸在同一进程的 View 内部执行。四阶段由独立 instrumentation 启动，宿主在各阶段将结果与独立生成的预期数据库行摘要比对。interrupt 表示未提交事务回滚，不是断电。合成提示的两位数字各不相同，因此仅末帧和重复末位的不足也是任务本身的限制。

## 不接触设备的复核

从本目录执行以下命令。接收端只读聚合收据，各项 CPU 测试都在临时目录或内存中运行，无需 Android 设备。首次实现与成功实现同名文件不可混用。隔离测试来源和构建条件详见 PIXEL_PROTOCOL_ZH.md，若核对成功版本的源文件请以 private_presentation 为准。

```sh
sha256sum -c SHA256SUMS
python3 -I -B private_presentation/check_receipt.py | cmp - private_presentation/total.json
python3 -I -B pixel_numeric.py | cmp - cpu_only.json
python3 -I -B pixel_jvm.py | cmp - jvm.json
python3 -I -B pixel_collision.py | cmp - collision.json
python3 -I -B pixel_guard.py | cmp - guard.json
python3 -I -B pixel_delay.py | cmp - delay.json
```

交付包只含代码、汇总、说明和校验清单。没有 APK、签名材料、截图、真实问答或逐项设备记录。复核这些摘要可以确认本地材料前后一致，不构成对远端模拟器的密码学证明。

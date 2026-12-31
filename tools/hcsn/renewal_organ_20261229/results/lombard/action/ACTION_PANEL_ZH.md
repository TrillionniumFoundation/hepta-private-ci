# 由四项制品读回驱动的私有选色面板

## 本目录完成的验证

实际运行的是本地 JDK 21 离屏 AWT、软件解码和独立 SQLite 子进程。四阶段各重新启动 JVM 与 Python 数据库进程。复用的 4 套直接合成制品由原有程序按固定摘要重新生成。没有读取原始人物数据、留出材料或设备信息。此处未调用远端或任何设备，Android SDK 构建、模拟器实跑和卸载见证需另外提供。桌面观察是 AWT 自有缓冲区重绘，不能称为 Android 窗口采集。

- 主组 8 条五词消息，4 条正例覆盖相邻颜色的全部 16 种有序二元转换，允许重复颜色。其余 4 条中，单独交换声音或 PNG 的 2 条因跨模态不一致被拒，四路一起交换相邻词或同时换成下一色的 2 条被预先绑定的顺序状态挡住。拒绝时面板为空，没有触摸或数据库写入。
- AWT 每阶段重新读取 16 个去重媒体载荷，先判读所有独特制品，再应用 40 组引用。文本逐字节核对，ImageIO 解 PNG，FFmpeg 解 YUV420p，检查 4 段视频的 64 个帧与显示时间。WAV 解单声道 16 位 PCM 后用双窗频谱与线性读出。Java 读取器复用原 Grid.java。只有已经读回的四路类别一致、且整条序列状态相等时才进入正常动作分支。
- 每次按下前均重新取本应用的 432×620 ARGB 画面。PanelSight 只接收像素，以颜色阈值、连通域面积与尺寸区分四个目标色、保存、撤回、顺序槽和状态标记。PanelFlow 不能查询控件位置。按钮区域在每次触摸后重新排列。所有坐标来自新像素的连通域中心。未使用固定位置、系统输入或外部应用。
- 第一次启动在 4 条许可消息上各做一次遮挡拒绝、一次临时错序试选、一次错误保存拒绝、一次空草稿复位及一次首触忽略后重试。所有临时错误均在自建负测分支构造。正确顺序经实际按钮保存。第二次在已提交的 4 条记录上分别执行真实 UPDATE 后回滚。第三次执行匹配当前状态的撤回并拒绝重复撤回。第四次核对已撤销空槽。只读数据库连接检查完整性和有序行摘要。没有断电和强杀进程试验。
- 四阶段共 124 次重绘观察，68 次鼠标按下和释放，68 次前置像素定位及 68 次布局变化。4 条保存、4 条回滚、4 条撤回、4 条重复撤回均符合预期。拒绝消息按独特消息计为 4 条，四阶段共核 16 次。独立四词回归另测 4 条消息，含全同色重复，2 条保存，2 条拒绝，58 次观察、30 次点击。另 9 种宿主收据变更全部被识别。

## 顺序和权限边界

发送方用已核验的 HIA Q38 原生核和解释器，先对每条目标消息从零累积 z。每次 d=(2i+1)×2²¹，z 更新为 (z+3d)/4，长度 4 或 5 时每步恰好整除。长度相同且不同的颜色序列对应不同四进制整数，最终状态最小间距在五词时为 12288。消费者用 Java 复算同一关系，只有相等判断，没有从 z 解码动作的路径。顺序状态是可逆的短整数，不是身份、签名或隐私保护。它与媒体一起被信任打包；若两者都被更换成互相匹配的其他消息，内部一致性不提供来源证明。程序代码与两份资产的真实身份需要在构建及部署时独立核对。

临时评分键 blind.json 留在宿主。输入 packet.bin 只含独立分类权重、四套打乱的直接产物及引用；order.bin 只含长度和目标状态。动作消费者对拒绝不发起触摸。填入内存草稿后，面板端也在保存前独立检查长度和状态，避免控制器错按。SQLite 存储仅限新建私有目录。结果摘要按行号、版本和有序选色编码计算，未用摘要作分类。

## 复跑

ROOT 含 grid_voice.py、grid_vocoder.py、grid_envelope.py、grid_linear_reader.py、filter.json 和 linear.json。VISUAL 为既有 grid_visual*.py 所在目录。PRIOR 为上次 grid_mobile_prepare.py 所在目录。CODE 含 hia_q38.py 及 hia_q38.hepta，DEPS 为固定 HIA 编译器根。需要本地 Python、NumPy、Pillow、FFmpeg、FFprobe、GNU ld 和含 jdk.compiler 模块的 JDK 21。OUT 为未创建的临时私有目录。主报告与回归报告只含聚合。可通过 action_prepare.prepare 传入新的 (标签说明,预期序列,四个观测序列) 元组列表复用制品。每个序列用 0 至 3 的连续字符，长度 4 或 5，最多 32 条。

~~~sh
export OPENBLAS_NUM_THREADS=1
sha256sum -c SHA256SUMS
python3 -I -B action_prepare.py "$ROOT" "$VISUAL" "$PRIOR" "$CODE" "$DEPS" "$OUT"
python3 -I -B action_local.py "$OUT"
python3 -I -B action_regression.py "$ROOT" "$VISUAL" "$PRIOR" "$CODE" "$DEPS"
~~~

## Android 适配器

同一目录含专用的零权限测试包，无备份，Activity 不导出。只读本包两项资产。CodecReader 保留原主路 MediaExtractor 和软件 MediaCodec，按输入和输出显示时间逐帧检查，不调用已知失效的 Retriever。专用 Activity 将面板放进本应用的私有 Presentation，虚拟显示使用 OWN_CONTENT_ONLY 和 PRESENTATION，并核对 PRIVATE 标记。采集前确认窗口、视图根和显示归属，PixelCopy 只复制该窗口中的板面矩形。拒绝软件替代画面。触摸在自有面板 dispatchTouchEvent 内完成。失败后不会退到全局截图、坐标注入或其他应用。

固定 Android 35 SDK、build-tools 35.0.1 环境中使用新临时目录签名构建。构建脚本不安装应用。临时签名清单、APK、盲序、数据库和运行日志不进入发布包。仅在专用测试配置复核后才允许另行部署。Instrumentation 类为 org.hepta.chromaread.ActionProbe，分四次独立启动，stage 依次为 ingest、interrupt、undo、read。每次收据包括 packet、order、decoded、media、verdicts、counts、state、phase 和 status。宿主须核实实际安装包身份和卸载；action_score.py 仅核对应用内收据。FOUR 为依阶段名称索引的 JSON 对象，或另传四份依次排列的原始阶段日志。

~~~sh
umask 077
python3 -I -B action_build.py "$OUT/packet.bin" "$OUT/order.bin" app.apk > signed.json
python3 -I -B action_score.py "$OUT/blind.json" "$FOUR"
~~~

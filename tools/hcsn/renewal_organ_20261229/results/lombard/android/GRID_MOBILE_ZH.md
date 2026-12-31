# 四种产物的隔离应用读回

## 范围

Grid.java 是 Android 与 JVM 共用的数值消费者。GridDesktop.java 用本地 ImageIO 解 PNG、FFprobe 查显示时间、FFmpeg 解原始 YUV420p。GridProbe.java 是独立 Android 测试包的适配器，读本包 assets 内存。以下报告仅包含本地 JVM 的真实编译和运行。本执行器没有 Android SDK、D8 或 AAPT2，未在这里构建 APK、接触设备或运行 Android。Android 构建及设备收据需另列。

每组顺序是英文文本、PNG、无声 MP4、WAV。应用先解码打乱顺序的制品池，完成后才读取组合引用。每个唯一制品只解码一次。包内无目标、评分、家族名、文件名或答案表。序号只用于组合已完成的判读。摘要只在宿主核对字节身份，不参与分类。四个类别分别为 blue、green、red、white，编号从零开始。x 表示拒绝。

## 桌面实测

50 份唯一制品包括 5 份文本、12 张 PNG、24 段 MP4 和 9 个 WAV。组成 68 组，只有 4 组未经干预。68/68 组的四项向量均与宿主独立参考一致，不能把这个数当作原任务正确数。四组原始合成制品均四项正确。其他组合中只有恒定蓝色对蓝色事件这一组仍正确。

- 12 组四项一致，其中 7 组语义错误。整组强制改成下一个颜色的 4 组和全部固定蓝色的 3 组错误都不会被四方一致门排除。单项替换产生另外 16 组不一致。
- 40 组至少有一项无效，包括非法 UTF-8、平铺或截断 PNG、静止、倒序、交换相邻帧、单帧改色、错帧率、静音和截断 WAV。视频 24 项中 4 项全段通过，16 项几何或排序错误，4 项时钟错误。失败可提前返回，累计检查了 128 个解码帧。
- 第二套顺序改变全部 50 个资产位置和 68 个组合位置，结果仍全部与参考一致。另对坏魔数、非有限权重、越界池长、数据截断、非法模态、越界引用及多余尾字节做 7 项拒绝核验，均未得到判读串。
- 只使用四个合成声样及既有的开发汇总权重。生成调用 grid_vocoder.edited 与 encode。Java 解固定格式 RIFF 单声道小端 PCM，双正弦窗、512 点 FFT、线性频带、频域与时间余弦投影得到 96 维，乘 linear.json 的 4×97 数组。未读取开发或留出影音。4 份有效 WAV 的 Java 与 NumPy 最大特征差 1.43×10⁻¹⁴ 以下、响应差 4.45×10⁻¹⁶ 以下。根源是词表内独立数值分类，不是人听评测。格式限制为合成器输出的 44 字节头，不承诺兼容任意 RIFF 扩展块。
- 视觉物体根据 ARGB 的色相投票、通道亮度、形心、扩散与前后景变化判定。16 帧必须维持同一色，按 50 ms 递增，并沿规定抛物线正向移动。该契约只适用于本实验 320×192 的图形和片段，不能认证所有画面来源或外部应用交互。

## 本地复算

需要 Python、NumPy、Pillow、FFmpeg、FFprobe 与包含 jdk.compiler 的 JDK 21。ROOT 指向已有 grid_voice.py、grid_vocoder.py、grid_envelope.py、grid_linear_reader.py、filter.json、linear.json 的目录，VISUAL 指向 grid_visual.py 与 grid_visual_read.py 的目录。输入摘要见 grid_mobile_inputs.json。OUT 为新的私有空目录名，准备程序负责创建。不要把临时目录、调试数值、评分键或逐组判读日志放入发布包。

~~~sh
export OPENBLAS_NUM_THREADS=1
python3 -I -B grid_mobile_prepare.py "$ROOT" "$VISUAL" "$OUT" --seed 310703
python3 -I -B grid_mobile_local.py "$ROOT" "$OUT"
python3 -I -B grid_mobile_reorder.py "$ROOT" "$OUT"
~~~

只改顺序可更换 seed。自有新组合用 pack(cases,w,reference,seed) 传入 (家族,事件编号,四个 bytes 组成的元组)，w 为 4×97，reference 为独立宿主的 (模态号,bytes) 判读函数。返回包字节和留在宿主的键。最多 256 件唯一资产、256 组，每件至多 2,000,000 字节，总包不超过 8,000,000 字节。

## 独立 Android 项目

单独构建只需 AndroidManifest.xml、Grid.java、GridProbe.java、grid_mobile_build.py 与新生成的 packet.bin。无需把 blind.json 放到 Android 构建端。签名构建依赖 Android 35 SDK、build-tools 35.0.1、javac、keytool。每次新包名与短期私钥，签名核验并检查零权限，无应用界面、无备份、无网络或系统媒体输入、不进行音频播放。此目录不提供设备安装操作。

~~~sh
umask 077
python3 -I -B grid_mobile_build.py "$OUT/packet.bin" app.apk > signed.json
~~~

Instrumentation 类为 org.hepta.chromaread.GridProbe。一次运行两路，均通过 MediaDataSource 从本包字节喂入。主路要求系统报告的软件 AVC 解码器，使用 MediaExtractor 压缩样本时间和 MediaCodec 解码输出时间双检，按实际平面步长及裁剪框读取 YUV_420_888。第二路单列 MediaMetadataRetriever，先经 MediaExtractor 验样本时间，再按请求时间读最近帧。后者不直接观测解码器输出时间。两个结果不得按好坏相互替换。

宿主收到完整运行记录后，可用下面命令生成纯聚合评分。LOG 支持原始 Instrumentation 成功输出或其平面键值 JSON。VERIFIED 仅表示程序跑完，两路均会提交错误和拒绝。primary_matched 要求软件解码器存在、包摘要及所有主路读回向量与独立参考一致。仍应单独检查 media 中各类失败计数，尤其 decoder_exceptions。程序崩溃、构建失败、无法核实包身份或未运行都不能算作通过。

~~~sh
python3 -I -B grid_mobile_score.py "$OUT/blind.json" "$LOG"
~~~

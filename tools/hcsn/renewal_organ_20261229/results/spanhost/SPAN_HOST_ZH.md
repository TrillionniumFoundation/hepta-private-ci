# 两位置记忆在桌面与受控 Android 宿主的原生验证

## 验证范围

本次桌面运行成功，Android 部分只确认专用模拟器配置、编译和独立验包。第一次暂存请求在解析载荷时失败，未进入安装阶段。随后 H 隧道失联，重试任务没有返回可核验的执行状态，不能确认是否安装、点击、卸载。下文涉及 Android 运行步骤均为待验证的实验设计。此包含已传回的桌面合成输入、桌面参考收据、平台构建收据和独立复核代码。桌面详细运行日志与控件图尚留在隔离环境，另附聚合摘要。没有设备操作完成的主张。

## 可见任务

任务是用 15 条合成位置和等待事件回答钥匙最后在哪里。观察地点限定抽屉、托盘，另有未确认。词义来自原 ProcessField 英文角色和位置读出，只支持约定的短句、十进制间隔、Wait.、Clear. 和 Not 前缀。间隔是离散步数，未映射到真实秒数。宿主把单句地点映射到 A/B，负号和间隔交给数值内核。最后一步没有地点。默认对照和撤回态只展示该步直接证据。选择新读出后展示经过受控延时记忆的结果。没有把稿件、服务操作、用户授权或自由语言理解加入任务。

Swing 通过 JTextArea 读取文本和 JButton.doClick 触发，Droidloom 通过 TextView 读取和 Button.performClick 触发。两端先读自身标签，再把自身控件树绘制到私有画布，检查非空像素、尺寸及画面摘要。无任何桌面或手机屏幕访问，无障碍、摄像头、网络、媒体读取和外部账号均未使用。应用未向用户真实屏幕展示，离屏结果可由合成桌面图复查。测试没有使用真人手机、第三方应用或线上服务。

## 数值与接口

- 取 TrillionniumFoundation/hepta-private-ci 的 2b9dafbb49b0a0d8ecae7b62a087b10cec857848，目录 tools/hcsn/renewal_organ_20261229/results/span 和 results/processhost。原 HIA 编译器来自 TrillionniumFoundation/Hepta 的 632c7a928a762b2de842fed56f4d658ad07ff675，原程序 SHA256 为 193f6b5dc0a4b6cb770d00e04e20e5cf877c952452c1895e3ef9c03a64706446。原生机器码目标文件为 19641eedfa82d97eb12ac6f9fe86a9868cbffb122b94867181b1b6887377254a，桌面和 Android 均使用相同的目标文件，逐字节校验。
- 早期依赖检查发现桌面 ELF 依赖 abort@GLIBC_2.2.5，拒绝原封装复用。Linux 端保留原编译器产出的 ELF。Android x86_64 端使用 NDK 28.2.13676358 重新链接，依赖 abort@LIBC。两端链接产物不同，两次重复构建 Android 内核与 JNI 适配器字节一致。首次 Android 编译也发现 bootclasspath 不支持 LambdaMetafactory，改用普通匿名监听器。JNI 只传参数、检查长度与转发返回值，不计算时序。
- span.bin 为 5296 字节，两个 Q38 阈值和 132 行五元 Q24 直接系数。每个有效事件输入三个小端 u64，依次为间隔、编码和否定位。间隔截到 32，否定置操作为等待。数值程序仍消耗时间。输出每个事件 24 字节，含快慢两列 Q38 及判别 0/1/2。每次先应用清除，从两个 2^37 初值开始。每次成功读取将整段和逐步的三元组逐字节比较，并检查 5 项拒绝条件，包括状态越界、非法操作、非法否定位、非整行输入和错误权重长度。最后一项由 JNI 在调用前拒绝。错误输出只能丢弃。
- 独立 Python 整数参考和最小离散参照检查 16 步仍可见、17 步过期。35 个可观察状态包括空状态、两地点各 17 种年龄。任意两年龄可在较旧者刚过期时区别，不同地点可立即区别，至少需要 6 位。此下界针对相同受控输入和离散输出，不能替代两个原始 Q38 余数的无损迁移。desktop 另对 281 行验证原生内核与精确算术 24 字节完全相等，包含最大 u64 间隔。
- 仍沿用未改动的 GateHost.run 对按代选择、保留、撤回与重开进行排他核验。每个应用操作都从完整合成输入重放数值序列，未在文件中保存脑内状态。原持久标记仍只绑定代号、旧门和输入摘要，额外数值见证在运行收据中。恢复完整旧目录可能重放旧代，无法抵御外部文件回滚。没有宣称断电自动恢复、绝对防重放、物理设备授权或只执行一次。

## 观测与限制

桌面端以 20 个独立 JVM 验证预设流程，11 个应接受，9 个应拒绝。最后一步的当前证据未给新地点，启用时序记忆后回答抽屉，撤回后恢复未确认。span_reference.json 内为程序在全部断言通过后输出的对照摘要，span_desktop.json 在宿主的 SHA256 为 76e254956029537c94165c1d179d74577a5f53673592be547195a5a5d6674ffe，未从断连宿主回收此明细。span_platform.json 由已收回的构建输出逐键重编码并复核原始摘要。

检验对照覆盖当前证据不足、显式否定、重复初始化、重复选择、变更输入、未知地点和迟到操作。桌面额外检查截断权重、损坏收据和两种地点边界。标签按自身字符串核验，图像只核验可见控件确实绘制，不用于独立 OCR。输出关联的是构造的受控语义，不能外推到陌生文本或设备任务正确率。两平台时延的测量边界不同，桌面计独立 JVM 启动与计算，Android 计 am instrument 进程往返，未把安装耗时摊为推理耗时。

## 重建

在全新空工作目录中执行，保留本包和既有结果只读。将下述 Python、Java、C、span_fixture.txt 和原 process_gates.bin 复制到运行目录，保留 processhost 和 span 的相对层级。process_gates.bin 内容为 UTF-8 纯文本，按原字节保存。同目录不带任何 .so、APK、凭证、预测或真实输入。不要把先前运行的可写收据放进运行目录。

1. 取得上述 Git 版本的 HIA Python 模块目录 DEPS（其下有 hepta 子包）和包含 core_small.py、mq_synapse.py 的 CORE。运行 python3 -I -B span_platform.py DEPS CORE，在受控目录重建 span.bin 和两端的原生库。Linux x86_64 使用 GNU ld 2.42、JDK、cc、Python 3.12、NumPy 1.26.4。Android 配置 SDK、NDK 及 build-tools/35.0.1。
2. 运行 python3 -I -B span_native_build.py，然后 python3 -I -B span_desktop.py。进程接口为 java -Djava.awt.headless=true -Djava.library.path=. -cp classes org.hepta.gate.SpanSwing process_gates.bin span.bin span_fixture.txt PRIVATE OP，其中 PRIVATE 必须是自有空目录，按 init、select、retain、undo、reopen 逐次调用。
3. Android 测试包通过 span_apk_build.build(Path("process_gates.bin").resolve(),Path("span_lab.apk")) 构建，并将返回字典写入 span_build_receipt.json。随机包名及临时证书使 APK 每次不同，须核对本次构建的 SHA256。仅限明确获准的专用 Droidloom。将这两文件与 span_probe.py、span_reference.json、span_fixture.txt 放于该专用宿主的新私有目录，在该目录执行 python3 -I -B span_probe.py。必须只有一台就绪实例，ro.hardware=droidloom、ro.product.model=Droidloom、ABI=x86_64、API=37 一致。只安装随机唯一、无权限、禁备份、testOnly 的自有包，拒绝覆盖，逐次核验包摘要，最后卸载核对。禁止使用个人手机和其他设备。
4. 取得完整的桌面与模拟器回执后，可在同一目录运行 python3 -I -B span_review.py，不调用任何设备。此工具要求 span_phone.json 与 span_desktop.json，目前未提供这两文件。画面摘要可能随宿主字体和布局变化。合成图可通过第 2 步重新生成。

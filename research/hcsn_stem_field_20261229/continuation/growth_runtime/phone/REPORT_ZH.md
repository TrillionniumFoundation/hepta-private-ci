# 当前 26/27/28 维 HCSN 的 razr Adreno 推理资格 V1

本轮已在当前连接的 Motorola razr XT2551-3、Adreno 830 上实际执行新的离屏 GPU 推理。原始 26 维编辑前后、27 维增长、28 维增长四套真实保存权重分别绑定，完整 4 通道/20 状态动力学、三时间尺度 memory、特征、11 个数值头和动作选择均在 GPU 上计算。没有 optimizer 或 backward。

## 实际执行身份

宿主为 H 工具配置的 `ai395`，ADB `/usr/bin/adb`，设备序列号 `ZY22LS7WZT`。本轮 durable job 为 `1a2c2835106-49c7-17c28`，幂等键为 `hcsn-growth-adreno-qualification-85cbbb-20261229-v1`；首次运行成功，退出码 0，输出完整且 durable。手机任务目录为 `/data/local/tmp/hepta-hcsn-growth-85cbbb-20261229-v1`。

设备报告为 Qualcomm Adreno (TM) 830、OpenGL ES 3.2、GLSL ES 3.20、Android SDK 36。使用 1×1 EGL pbuffer，没有 native window。构建执行的是独立 DEX JAR，经 `app_process` 运行数值入口；不是安装或启动用户 App。安装、activity 启动、输入、截屏操作均为 0。执行前后 boot ID 相同，所有设备输入文件重新计算 SHA-256 均未变。

设备原始结果 SHA-256：`c6d9a08b249242f8abab340eb5a51157cde27510bf2831259b9b19655cefa480`。实际 DEX JAR SHA-256：`4624bd70e7e0a91bf9c13defbe45550af728c025f04a0939990f3a648d66ab31`。实际 shader SHA-256：`06fe3ed3605966550399da32941c45e13c4009cca18a0c86490ee60e8ab6330e`。

## 覆盖与数值结果

| 权重/维数 | 配置 | 原始事件 | CPU 动作相同 | 最终目标动作 | same-information 规则相同 |
|---|---:|---:|---:|---:|---:|
| 原始编辑前 26 | 27 | 54 | 54/54 | 18/27 | 54/54 |
| 原始编辑后 26 | 27 | 54 | 54/54 | 27/27 | 54/54 |
| freshness 27 | 75 | 150 | 150/150 | 75/75 | 150/150 |
| timing 28 | 195 | 390 | 390/390 | 195/195 | 390/390 |

原始 before 的 18/27 目标命中如实保留。其 GPU 资格表示复现该模型的 CPU 行为，不把尚未编辑的模型写成完成所有目标。

27 维配置为 legacy 27、freshness 48；28 维配置为 legacy 27、freshness 48、affordable 48、timing 72。四组共 324 配置、648 原始事件，配置并不是独立语义任务。这里仍只有两个人工声明的数值新规则；手机语义任务/App 任务分母为 0。

所有组采用运行前固定的绝对误差预算 `3e-5`。四组共同最大 state/features 误差为 `8.919139382612684e-8`，最大 head 误差为 `1.1303325186950985e-7`，最大 clock 误差为 `1.5258789076710855e-6`。每个事件输出 121 个原始 FP32 数值：features 28、实际 heads 44、原始 26 维反事实 heads 44，以及动作、反事实动作、clock、直接规则动作、z=0 标志 5 项。主测试共保存 78,408 个浮点输出；9 组边界×2 步另保存 2,178 个。完整值在 `executed/executed_v1/DEVICE_RESULT.json`，没有只保留主机比较出的动作或汇总。

## 真实模型与独立 CPU 核验

`verify_phone.py` 从原始保存的 `.npy` 重载权重，把它们的 F64 数组字节与实际上传 JSON 中的权重逐字节比较，再重新执行冻结 `StemCell` F64 和版本化 `GrowthRuntime`。648 个重新计算的 CPU 状态、特征、头和 clock 与先前 CPU reference 一致；随后独立逐项检查真实 GPU 输出、动作 argmax、same-information 直接规则、输出 FP32 字节摘要及误差汇总。

| 保存模型 | 原始 .npy SHA-256 |
|---|---|
| 26 before | `f05832a87aa4deac50689bb0ba85a0611644d9dbec2b39886e3330352641b8e2` |
| 26 adopted | `0d6ff3eb4c07402b01c848a5d8adfe2a437e07cf54645a4974357b68ab709625` |
| 27 freshness | `480f42169b1a5764ab01a9d0fe5363157a7438f0c3b431ddfcbee253b6958229` |
| 28 timing | `72664bc62ebea1e37dcc464d902ce18c6751cdf2310e69683ce65530b42a43c1` |

28 维 source model ID 为 `d1e0fa12c66cece920d65d3ad3ac3fba67839ee66b992a00163be716a2f1a9c0`。本轮是同一组保存权重的独立 GLES FP32 算术实现；不是把旧 20261227 手机模型的资格转记过来。

shader 的权重 SSBO 声明为 readonly；每次 dispatch 后把权重从 GPU 读回，与上传 FP32 值逐位比较；执行后再对设备端所有输入文件重新计算 SHA-256。保存模型、上传来源与实际 GPU 使用的精度转换都分开记录。

## 时间元数据和旧域保护

年龄、剩余时间、声明的最坏耗时保留为非负有限 binary64。宿主只进行验证并拆分 IEEE 754 高低 32 位字，没有在宿主算出特征位后伪装成 GPU 感知。GPU 对高低位做无符号字典序比较，分别计算 `age > 2` 和 `cost > remaining`；对这个非负有限域，与 binary64 严格大小关系相同。负零由宿主规范成正零。

额外测试使用 2 秒阈值及 1 秒预算阈值的 nextafter 前值、相等值、后值之笛卡尔积，共 9 组、18 事件，全部输出与独立 binary64 比较相同。没有把 Adreno 缺少 FP64 运算的问题悄悄变成 FP32 秒数合同。

头计算先执行完全相同的 26 列 reduction，新增坐标为 0 时跳过扩展算术。27 维的 102 个 z=0 事件、28 维的 222 个 z=0 事件与各自 GPU 反事实 26 维头逐位相同。另跨模型直接对比共享输入：26→27 的 54 事件、27→28 的 150 事件，受保护特征前缀、44 个头和动作全部逐位相同。

same-information 直接规则基线在全部 648 主事件上与模型动作相同。结果没有证明增长模型优于规则程序。

## 来源与边界

只读定位到 `/home/qq/hepta-razr-hcsn-6e5b8fc16353-20261227` 的旧 GPU 回执和真实 Java/D8/Android 工具链。旧 `HcsnGpuForward.java` 的内容 SHA-256 为 `61cd0ed644b59809cbef9abc13ea5c3db50841f96ad0e1475f8d1b94dcf6132b`。本轮参考其 EGL pbuffer、SSBO 和同步读回的框架；旧 32 状态模型、learned sigmoid clock、旧权重和旧通过结果没有复用为本轮数学。

新 shader 的 Call/Put/Hit、物理秒数 renewal、memory 和读出依据本轮冻结模型实现。GLES highp FP32 的实际数值资格与 Torch GPU、HIA Q24 V1 分开记录。此次网格未覆盖任意微小步长的普遍连续动力学精化，也没有修复已另证的 HIA Q24 V1 量化停滞。

本工作不提供手机图像/语音理解、任意 App 控制、通用器官语义或已集成 Agentd 的声明。此次手机输入是明确声明的测试网格；真实宿主 monotonic 桌面实验在此前独立证据包内。

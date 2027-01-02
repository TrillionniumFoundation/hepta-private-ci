# 原始 Razr HTP 标量算术合同来源审计

本次找到了原始 Dense316Fp32 DSP 源码和固定编译方案，并通过 032 已签名 APK 的留存 payload 清单确认：032 使用的自定义 DSP/prepare 库与原始冻结 R4 库具有相同 SHA-256。这补齐了此前“未取得原始 DSP 源码及编译策略”的证据缺口。它不把先前 HOST F32 参考测试改写成真实硬件通过，也不证明任意编辑权重与硬件逐位等价。

本次仅只读检索 Git 并创建独立 Git tree；没有调用 h、ADB、手机、编译器或 QNN，没有训练，没有签名 APK，没有修改分支 ref。所有设备测试在 MINIMAL-DEVICE-DIFFERENTIAL.json 中标为未实现、未执行。

## 1. 找到了哪份实际实现

来源仓库 TrillionniumFoundation/hepta-private-ci，固定读取提交 68a8dec4c4c85439526cc9c0db959fda7307975e。真正原始源码位于 research/android-background-hcsn/hexagon-dense316-scalar-fp32-r4，而不是仅在 tools/hcsn/mobile_razr_20261227 子树中。

本交付的 original-dsp-source/ 直接引用原始 tree 20be1a343028263b6f560c60da000f70be06e0bd，完整保留 32 份源文件/说明/既有证据及原 MANIFEST.json，共 33 个 blob。其范围是原始来源快照，不是本轮重建的新二进制。

核心文件：

| 文件 | Git blob | 核心证据 |
| --- | --- | --- |
| scalar/dsp/HeptaFp32Ops.cpp | 4aa7921631d30be6a3330eceaa0e86207f540f5c | 真实 Dense316Fp32/Affine32Fp32 标量循环 |
| build.py | 1031f5725b132dd77abd53052bf5902877c53725 | 固定 Hexagon 工具链、真实编译参数和 ISA 检查器 |
| RUNTIME_CONTRACT.md | 1399fd5a88f03258ec63541f654ec1aa44d65dfd | 原始运行时合同和明确的设备资格边界 |
| evidence/registration_qualification.json | 679f6c25e1d04e298f93a58fd61645e5ef79fe08 | 原先 32 个 DSP/ARM 变体审计摘要 |
| evidence/frozen_r4_artifacts.json | c64756d3263215473b1e20a092ad4b7ca097ceee | 原始冻结 DSP、prepare、standalone adapter 的身份 |

## 2. FMA、累加顺序、精度具体到什么程度

Dense316Fp32 使用 FLOAT32 平坦存储，注册 PlainFloatTensor 和 PlainFloatTensor_TCM 的独立组合。每个算子有 16 种 DDR/TCM 组合。支持 64×32、64×64、28×71 三种 dense 形状，输入顺序明确为 W、x、bias。

真实源循环从正零 float sum 开始，列号递增，每次先产生 float product，再执行 sum = sum + product，全部列完成后才加独立 bias。Affine32Fp32 同样把乘法结果存为 float 后再加 bias。

build.py 固定 Hexagon Tools 19.0.04，检查实际 clang-19 的 SHA-256 为 e9117b76564e0c1d2cff53858201da5f88c47eabc8432f084f88f86c447221be。其 DSP 编译参数包含：

- -mv79、-mhvx、-mhvx-length=128B、-mhmx；
- -O2、-fno-fast-math、-ffp-contract=off；
- -fno-vectorize、-fno-slp-vectorize；
- C++17、libc++、QuRT V79 头文件。

这些源码与参数为“禁用快速数学重排、禁用 FMA contraction、禁用隐式矢量化”的构建意图提供了可核对来源。目标参数中的 HVX/HMX 开关不构成实际使用 HVX/HMX 的证据；当前循环及既有 ISA 记录是标量 sfmpy/sfadd。

构建器按动态符号边界检查实际反汇编，要求每类算子均有 16 个 DSP 变体和对应 ARM prepare 变体；拒绝 unknown、half/qfloat、sfmpyacc、vmpy/vadd 等指令标记。已有注册资格记录统计 affine 的 sfmpy/sfadd 各 16 条、dense 的 sfmpy 48 条和 sfadd 64 条，ARM prepare 变体全部返回 fatal，避免把 ARM prepare 当作实际 dense 计算。

需要保留两层区别：本次读到了构建器源码及旧 ISA 资格摘要，没有取得原始冻结 84bc 库的完整原始反汇编 stdout，也没有重新审计该二进制。不能把摘要描述成“本轮实测反汇编”。

## 3. 与实际 032 APK 的身份闭环

本交付 references/032-signed-APK-PAYLOAD.json 是原始完整 payload 清单，blob 0be808bf62149beca3c385648b1534b10953c9fe；references/032-DIRECT030-PAYLOAD-PRESERVATION.json 还提供直接 030→032 保留关系。

| 项目 | 字节数 | SHA-256 |
| --- | ---: | --- |
| 冻结/032 libHeptaFp32Htp.so | 1220984 | 84bcbaad66a2f390e4ef5f8bb889ae3c538691696d11a06ff293b16b04a9a9d2 |
| 冻结/032 libHeptaFp32Prepare.so | 249792 | c50f671416f3f66873365708facfde9264786ee8a23739a87c6e783066b3897f |
| 032 libhepta_leased316_htp.so | 229560 | 5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca |

032 的留存签名 APK 为 110232224 字节，SHA-256 7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905。这里核对的是已留存的构建和 payload 证据，不是本轮重新读取手机上已加载的文件。

原始 reproduction_verification.json 记录的“重建通过”对应另一组二进制：DSP cb8c1bcf… / 1221016 字节，prepare 385f3347… / 249808 字节。原 README 明确说明源路径可能进入编译元数据。不能用这组重建 hash 替代实际冻结/032 的 84bc/c50f 身份。

6 组 grouped HTP 包使用 bf6ba431… DSP 和 6a8b3395… prepare，与这里的原始包不同。即使源码逻辑相似，不能直接继承本次对原始包的身份及运算合同结论。

## 4. 已有真实运行时 FMA 判别，不再造一轮 HOST 示例

references/027-lsq_qnn_bank.c 保留 actual027 使用的 bank 原件，blob 00c6e73e942641fcc7bf174f6b2c88efb8411a1c。原 bank 的 slot11 已执行 Affine32Fp32 判别：

(1 + 2^-23) × (1 - 2^-23) - 1。

逐次 F32 乘加结果为零；融合乘加的结果为 -2^-46。lsq_bank_affine_check 通过真实 bank_dense 调用拿到返回值再作精确比较，失败会 retire 原控制对象；该路径保留正 event3004 以及原绝对 deadline 的要求。

这已经是设备运行路径中的判别代码，不应再以 HOST 的同类反例冒充新设备验证。本次没有读取到当前任务的新 affine 原始返回值，所以没有新增“设备判别已通过”声明。旧代码的 double equality 也不区分正负零，不能将其等同于所有输出逐位相等。

另外，参数原件 lsq_parameters.c 中 lsq_b10 的 28 项均为正零。现有 28×71 readout 的第 70 列已经携带特征 bias 坐标；独立 native bias 仍为正零。F32 编辑器的参考算术与 slot10 比较时，必须保留这一冻结正零 bias 前提，不能推广到任意非零独立 bias。

## 5. 仍未确认的硬件合同

本次未发现显式 denormal 编译选项、DSP FP 控制寄存器配置/读回或实际运行时舍入模式记录，也没有取得 sfmpy/sfadd 在此运行环境下的正式 subnormal 指令语义来源。因此以下事项仍未获得新设备资格：

- 输入、权重及输出非正规数是否逐位保持；
- 当前设备运行时是否使用 RNE，以及正负零的实际返回行为；
- 任意编辑后权重在实际 28×71 dense 位置是否与单独乘加参考模型一致；
- grouped 新包的对应合同；
- 旧 B1 固定 336 个坐标以外的任何泛化、业务或 foundation 能力。

已有 F32 交付中的 profile 继续叫 hepta.phone-readout.scalar-f32-separate-mul-add.reference.v1。原 run-r2 的 hardware/device 布尔标记仍按原观察保留 false；本文件作为后续来源证据补充，不改写原始测试结果。

## 6. 最小真实设备增量

MINIMAL-DEVICE-DIFFERENTIAL.json 固定了一个额外 28×71 Dense316Fp32 诊断图、一个额外 dense graphExecute 的全部输入字、稀疏权重/独立 bias 字和 28 个期望输出字。它在同一次 dense 中放入 7 行有效判别：

1. dense 内部 FMA 与分开舍入；
2. 按原列序的半 ULP 抵消；
3. 改换抵消顺序的控制行；
4. subnormal 输入乘到 normal 输出；
5. normal 输入产生 subnormal 输出；
6. subnormal 权重乘到 normal 输出；
7. 独立 bias 最后加入。

这些是明确标注的人工数值诊断，不是新任务数据、训练样本、独立留出或手机业务测试；期望位模式是解析指定值，没有声称已执行。

重要实现边界：原 bank 固定 graphs[12]、graph_count == 11、slot < 12，不能直接把一个 slot12 请求塞进原 JNI。实现时应有单独、明确的 test-only graph 生命周期，复用原包、profile、lease 与 deadline 检查，且不得替换生产 slot10 权重、改变生产 dispatch 或授予新的 HIA 权限。完整 raw F32 输出必须在转换为 double 之前留存，按 uint32 比较，才能检查正负零。所有 QNN 调用失败、晚返回和 cleanup 结果继续保留。

更早且无需手机的下一步，是由 root 对已有 84bc 原始 DSP 文件作只读 HOST 反汇编：核对文件及 Hexagon 工具链身份，保留所有 32 变体原始 stdout、symbol bounds 和完整命令回执。不要使用重建 cb8 文件代替原件。

即使上述诊断通过，也只证明该具体数据和实际选择的 DDR/TCM 变体。真正编辑资格仍须对被批准的真实数据和真实存储 F32 头运行原设备路径，并重验同一组拟合/保护/评估约束。B1 仍只有 1 episode、4 个正标签和 332 个未知，不能把未知当负例，也没有足够证据训练出通用操作手机的 foundation。

## 7. F32 最终交付挂接位置

既有 65 文件 tree：4b224f8eb47719aca30b2bfd59615e74b2252f05。

建议整体挂到 tools/hcsn/mobile_razr_20261227/phone_readout_editor/qualification/scalar-f32-admission-r2/；实际使用的两个模块同时连接到现有 editor 的 source/checked_scalar_edit.py 与 tools/propose_edit.py。本审计建议放到其同级 qualification/original-htp-arithmetic-contract-r1/。

| 既有 F32 文件 | Git blob |
| --- | --- |
| README_ZH.md | b80f5965f425eee53f024978beef832195e58047 |
| run-r2/RESULT.json | 59f1181dd1d3b1b77a5d290b2641e1147f5f1687 |
| MANIFEST.json | 9e01f96e01d298508c4a294b0fd7a88ab07c8300 |
| source/checked_scalar_edit.py | 1dec1f6e432a73b378d1dfed06ca705aa8b3801f |
| tools/propose_edit.py | a6f92de53c39e081358e8a9bc8208b5dfabf893c |

只读源检查和人工数值诊断不创造业务训练数据，也不表示所有 blocker 已闭合。此次闭合的是“原始 DSP 源码/编译策略无法核对”的来源缺口；设备差分、有效真实训练数据及完整业务验收仍须依照实际证据逐项推进。

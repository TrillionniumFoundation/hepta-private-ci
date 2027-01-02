# razr Snapdragon 8 Elite：HCSN 执行边界与下一步优化

更新：2027-01-01（America/New_York）。设备工作仍由 root 单独串行执行；此文是源码和原始结果的工程分析，没有新增手机基准成绩。

## 设备能力与当前软件路径

Qualcomm 的 Snapdragon 8 Elite 产品页明确列出 Hexagon scalar、HVX vector 与 tensor accelerator，以及 INT4、INT8、INT16、FP16 精度支持。Adreno 公布 OpenGL ES 3.2、Vulkan 1.3 和 OpenCL 3.0 FP。厂商公布的 NPU 性能及每瓦性能改善均为相对前代的比较，不能当作本机 HCSN 的吞吐或延迟。

来源：[Snapdragon 8 Elite 产品页](https://www.qualcomm.com/smartphones/products/8-series/snapdragon-8-elite-mobile-platform)，读取于 2027-01-01；[产品简报](https://docs.qualcomm.com/doc/87-83196-1/87-83196-1_REV_A_Snapdragon_8_Elite_Mobile_Platform_Product_Brief.pdf)。

| 层次 | 已有实际证据 | 接下来需要验证 |
| --- | --- | --- |
| GPU renewal | 当前安装包保留 4092 参数、28×33 readout 的 GLES 模型和固定原权重 | 当前版本的独立 App 业务与编辑后回归 |
| HTP leased316 | 历史 027 Notes 同一任务完成 16 次模型 forward、176 次 dense、195 条 JNI 回执 | 新运行时原 owner 下的数值与资源释放 |
| HCSN 状态 | leased316 为 316 个 F64 recurrent state；flat native 参数为 39368 个 F32 | 新权重的原状态重放与独立 episode |
| HMX tensor | 芯片支持 tensor accelerator；当前自定义 scalar FP32 路径没有 HMX 执行证据 | 精度与算子布局合格后的单独实现、profile 和端到端测量 |
| foundation 能力 | 仓库已有 shared stem、七类 cell/十一角色和权重编辑接口 | 跨任务知识、独立泛化收益及手机上实际业务完成 |

对 HTP 数值路径，应区分 QNN 接口张量类型、自定义 kernel 算法、内部计算精度和实际执行单元。不能仅凭加载 libQnnHtp、FLOAT_32 输入或 profile event 3004，就认定使用了 HMX 或全程硬件 FP32。

Qualcomm 的自定义算子文档要求开发者实现生成的执行函数，并指出 graph execution 内的堆分配会影响稳定性与性能。新 SDK 文档不能自动替代当前固定的 2.37.0.250724 SDK、头文件和编译结果；当前资格流程继续使用实际安装路径的原字节。

来源：[QNN op package generator](https://docs.qualcomm.com/bundle/publicresource/topics/80-63442-10/op_package_gen_example.html)。

## 原 Notes episode 的时间分布

以下数字全部来自同一历史 task `62c324d39d904cf7a1ef61246efe32e8`。源码和原始结果见提交 [079125d24aab6e799b5865233b44f8b4de38bbb9](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/079125d24aab6e799b5865233b44f8b4de38bbb9)。

| 测量边界 | 记录值 | 含义 |
| --- | ---: | --- |
| workflow 开始至最后一次模型选择 | 22,751 ms | 不是完整 workflow 方法返回 |
| 该区间内 14 个数值 event 边界之和 | 967.378 ms（4.252%） | 包含 event 内多个阶段 |
| 同区间 dense native 边界之和 | 491.688 ms（2.161%） | 不包含完整 Java/JNI 发布 |
| 10 个 AX 观测区间的并集 | 13,397 ms（58.885%） | 观测开销是当前显著部分 |
| 模型 owner 记录的 start → ready | 1,853 ms | 包含 nativeOpen 前后工作 |
| nativeOpen entry → 原回执时钟 | 1,417.748 ms | 包含建图与初始 affine |
| nativeClose entry → 正向 cleanup 回执 | 252.568 ms | 原同 owner 明确释放资源 |

这些是一次历史 episode 的记账比例，不能直接作为加速预测，也不能把同一次 episode 的 16 个 forward 当作 16 次独立任务。3004 的实际 SDK 定义包含 accelerator graph execution 及适用的资源等待；该原始记录没有保留可用于区分纯计算的完整 profile 树。

## 已实施的优化方向

第一步先修复 App 任务归属与首次 AX 读取。Calculator032 在 selected-history 预扫描中漏传同次读取的目标 scope；修复保持历史任务、主屏幕、最终 TaskFence 和原 owner 校验。当前原任务恢复与这个生产代码修复是两个独立动作。

第二步测试已准备的 11 → 6 分组数值实现。该候选减少重复 dispatch，不通过更换精度或放宽误差门槛来取得表面收益。实际顺序是旧11 smoke、group6 smoke、旧11 full、group6 full；每一步需要前一次真实资源释放与可访问性 Binder 恢复。原 smoke 12 events/5316 scalars、full 1344 events/595392 scalars 和 atol/rtol 3e-5 保留，配对输出要求 bit difference 为零。当前新的手机数值序列尚未执行。

第三步压缩读取和发布开销。保留每次动作前的全新同屏 AX 与同一 owner 校验，将连续的 capture、节点选择和输入放在同一个有时限的 HOST 调用内，减少远程往返造成的失效。现有 thin batch 已在 HOST 覆盖实际失败终态，遇到 cleanup unknown 即停止整批；还没有把它作为实机批测成功。

第四步才评估 HMX/低精度主干。适合大矩阵的 dense projection 与对 first-passage/reset 敏感的状态推进应分别验证。任何 FP16 或 INT8 路径都需要重新检验原状态轨迹、候选排序、拒绝边界及实际 App 结果；既有 scalar FP32 数值资格不能被沿用。设备型号支持某一精度不等于当前 HCSN 已有相应 kernel。

## 权重编辑与独立验证

原 B1 提取器保留 12 个候选的真实 71 维 features 和 28 维输出，只将四个有真实 dispatch、独立 AX 效果和原 owner commit 的坐标标成正例。其余 332 个坐标保持未知；没有自动补负例或将单次任务切片冒充独立 heldout。

已有 28×71 checked editor 与 native C/header candidate writer，可以在新独立 episode 到齐后直接使用；不需要重复制造另一套编辑器。当前 JNI 会逐 bit 校验编译参数，接受的新 head 必须对应新的 C/header、JNI、Java/config identity、runtime generation 与 graphs。GPU 28×33 readout 不能代替此 ABI。

当前重点是让同一个完整手机系统依次完成真实观测、局部权重修改、独立业务评价和 owner 接纳。仅扩大解析参数数量不会提供新的语义知识，不能作为已经建立通用 RSI foundation 的证明。

数据来源：[B1 数据与 ABI 接线](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/636880c800ecfc8cd019be8491b231b5ff331861/tools/hcsn/mobile_razr_20261227/candidates/027/learning-data/notes-b1-leased316)；最新 shared-stem 研究基线 `ec5fa34814946b74874d32c29412ae292a4257da`。

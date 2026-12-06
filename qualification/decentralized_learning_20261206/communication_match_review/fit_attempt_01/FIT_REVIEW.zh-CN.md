# Communication-match：1176个head与96次选择的独立审计

**68,821项检查全部通过。** 对发布fit `2d29eb9b16916ced738e873e4640cc3de0044298`，独立核对1176个保存head、96次候选选择、全部1186个seal文件、2352份FP32和2352份FP64训练/validation预测。没有调用模型、adjoint、head求解器，没有重拟合或读取本轮fresh。

源码冻结 `89266015a2a99bfd76ed90f2460b6abf0d71d344` 的三个文件已通过GitHub按commit读取，SHA256与本地文件及fit SOURCE.json完全一致。候选seal SHA256为 `eab70d3d9c75f661a7e13614b26047874300fe10188f1bf27723b0cac768061f`。父模型、fit、archive、成本回执、7个实际物理源码及前一轮校准候选closure也分别核对。

所有1176组hidden参数、θ和normalizer逐位匹配其原始封存父候选；不同stride没有修改hidden。128训练/64validation数据与父档案完全一致。保存的FP32设计矩阵均从保存features和固定norm精确重建。全部head32精确等于head64的cast。

对每个保存head，独立计算ridge目标、增强矩阵奇异值/秩、precast stationarity和cast后stationarity，未求另一组权重。全部增强矩阵秩为8。最大precast归一化stationarity为 **4.520378570e-11**，满足原1e-7门槛；最大|head64|为148.842414832。

最大FP32部署stationarity约 **3.613321660e-4**。它是原协议要求记录的诊断量，协议没有将其设为拒绝门槛，审计也没有添加事后阈值。这表明“FP64求解stationarity很小”和“cast后仍同样接近FP64最优点”应分开描述。实际选择使用FP32预测，不使用FP64理论分数。

2352份FP32预测和2352份FP64预测均与独立点积重算**bitwise相同**。此外，分别围绕FP64与更高精度参考检查对应标准点积误差包络。每个训练/validation combined/A/B MSE精确复算一致。

96次选择都严格遵守当前stride baseline B MSE+0.005、原候选顺序和严格更小的combined MSE规则；全部eligibility、入选数量、fallback、所选artifact/hash和方法轮换顺序匹配。没有因为候选在父实验中未入选而漏审。

## 跨实验控制

stride1的全部294个设置与第二轮deployment-matched calibration对应设置比较，θ、norm、head64/head32、训练与validation features/prediction、所有hidden参数的dtype、shape和字节均完全相同，0差异。两份NPZ容器包含字段不同，其整体hash本来就不同；本结论比较的是共同数组内容，而不是错误要求容器文件hash相同。

另一个协作者也独立执行了294对跨研究检查，得到相同结果。本文仍保留自己的294对源文件身份与逐项检查，未用同伴结论替代复算。

## 成本与边界

全部实际计数为2352次FP32 forward、225792个开发episode、1176次head solve；0 backward、0 FP64物理forward、0新增hidden候选。每候选、每方法与全进程计数均精确核对，继承的父搜索成本没有被清零。内层执行wall为198.625528147秒；完整外层资源回执逐字保存在审计JSON中，其包含imports的时间不能与内层时间相加。

状态概率门槛只核对保存的摘要，因为没有保存完整状态轨迹。源代码审阅发生在fit完成后、fresh之前，数值审计在fit发布后进行；均未冒称fit前预审。本检查证明保存结果、算法规则与来源闭合，不证明WAN、动态时延或原生多用户执行已经合格。

完整 `COMMUNICATION_FIT_AUDIT.json.gz` 解压后包含全部68821项检查、每个候选诊断和预测算术记录；`AUDIT_SUMMARY.json`绑定完整解压JSON的SHA256，另提供全部候选、选择与跨研究CSV。压缩只减少体积，没有省略不利数据。

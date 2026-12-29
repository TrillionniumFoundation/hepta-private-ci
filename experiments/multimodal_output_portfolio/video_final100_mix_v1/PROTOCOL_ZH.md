# final100 COPY 混合诊断：固定执行协议

SOURCE_ONLY，0候选导入、0模型、0新数值/forward/H。Root唯一审阅及派发。旧视频训练、资格与选择不重跑。

## 输入与选择规则

父root为/home/qian-qi/ndu-video-copy-residual-a809-282018-v1。只复制原input/video_subset.zip及两个result/*.final.pt到新root的inputs；原目录只读，逐件metadata/bytes/SHA前后核对。原selected *.pt、reload_reference、test_outputs均不加载。

原ZIP 528164 B / 411fb60aefa6047801adea783b5a24bdb56980abf57eb8b4e32898b04c2e1cdb。
HCSN final100 884641 B / 98f4b59ccdb5f93fc2900d4d2e2ab757262a7a0d0e71725fbad882deac9982d7。
MLP final100 875989 B / 15fb33c416d83731539cab2f9abc2abeb7bbd6386c5d4d085b9834cb29bad705。

原依赖9件（7 Python+2 attribution）逐字复用；原video_data.py只作来源审阅，新loader不调用其全split tensors/load_subset/testzip，因为这些路径会读test。

两臂顺序固定HCSN、MLP，seed2973只用于相同构造，随后strict载入final100；参数全部冻结，eval+no_grad，不训练。每臂train的68窗口按原顺序batch8，9F；两个train gamma拟合完，TRAIN_POLICIES.json create-only+fsync后才解压val。每臂val34窗口5F。gamma不参考val目标/收益，val结果不改变gamma、模型、arm顺序或菜单。

## 成功菜单的真实计数目标

2初始化、2原final权重加载、28完整model forward、204窗口呈现、816未来frame输出；0backward/optimizer/FD/NDU根。HCSN56 stem调用、22848样本token；实际nn.Linear hooks预/后分别记录，共742 Linear调用。HCSN/MLP每窗口dense MAC为3342336/344848，102窗口各自340918272/35174496，共376092768。bias加法共9120228。

原HCSN第二block无用的gate/out仍实际执行，不从费用扣除。dense MAC不包括scan、非线性、clamp、范围/finite检查、指标、hash、输入解析、I/O、调度或输出编码；这些都保留在实际完整wall和操作记录中，不宣称同MAC或完整硬件成本优势。

每臂每split对COPY、final100、train-gamma mixture调用原完整metrics，共12次；聚合、每capture、每horizon指标全留。统计保存逐window和逐capture的L0/A/B。2次gamma闭式拟合不等同NDU优化。

## 输出与验证

完整final100 F32预测四件：train每件3342336 B、val每件1671168 B，总10027008 B；原始值不量化/压缩删减。保存这些后，未来纯数据分析可重算混合统计，无需再次forward。COPY和target由原ZIP、固定窗口顺序重建；新结果明确给出dtype、shape、byte SHA。

另保存两TRAIN、两VALIDATION、TRAIN_POLICIES、RESULT、OUTPUT_INDEX，共11个正常科学文件。失败仍保完整已生成prefix和原stdout/stderr。结果包含完整负改善、A/B符号、A=0分支、gamma的binary64 word及所有来源。新预测/gamma在实际执行前均未知。

二次式与直接MSE门固定abs1e-12；original final100 validation的global/2capture/4horizon MSE均用同门与旧原值核对。这个门是接线/算序诊断，不是要求改善；A/B、gamma不得按结果改门。旧全部基线、step0选择及learned=false原件继续引用。

输入、source、参数identity/hash在前后核对；Python模块只由唯一child运行。预/后hook不改变参数、输入或返回值，也不另跑模型。科学结果首错与清理错分开；输出fsync等收口由外层全生命周期硬帽覆盖，不把合作deadline冒称强制进程终态。

## 候选资源与唯一owner接口

候选新root/key：ndu-video-final100-copy-mix-a809-282018-v1。
原ROG解释器/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python，Python3.12.3、Torch2.9.1+cpu、NumPy2.3.5、CPU200%、2Torch线程/1interop、2GiB；需要不同cloud runtime时先另冻binding，不冒充同一运行环境。

建议H180，prepare25s、唯一science90s、capture150s、final170s。源阶段只提供请求，不派发。无warmup，无科学重试。child过观察deadline仍活时保存CHILD_UNFINISHED并监督到真实终态或H硬帽；不启动第二child。

直接证据输入读帽16MiB，科学normal写14MiB+emergency2MiB，单件4MiB；全部预测约9.56MiB。stdout/stderr各受4MiB RLIMIT_FSIZE。候选outer读192MiB、parent write64MiB、tar decoded32MiB/archive36MiB；child写入另外真实测量，不能把parent write计数冒称所有child写入。完整有限allowlist capture与逐成员roundtrip；父原件保持。

NDU接口只输出逐capture经验law、多项式系数和symbolic完整费用阈值。h/rho/lambda/beta、真实效用换算与费用保留null；本次不调用NDU evaluator/root、不选NDU gamma，不声称新holdout或外部视频语义质量优势。

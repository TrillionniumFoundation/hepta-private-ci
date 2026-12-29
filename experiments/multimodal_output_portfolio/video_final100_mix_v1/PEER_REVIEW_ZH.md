# video_final100_mix_v1：完整原件回收与独立保存数据审阅

## 结论

完整原归档已回收并逐件核验。原科学结果为成功完成固定菜单，原 282 项检查全部通过；独立保存数据审计 550 项通过；回收审计 1031 项通过；旧 learned-path 资格与原件接合另 6 项通过。没有发现本轮来源、实际计数、训练系数或保存代数的矛盾。

质量结论仍为负：两个 train 拟合系数在已观察的 validation 上均输给 COPY。4 个 arm×capture 分解全部为负；用同一已保存 train 系数和逐窗口 A/B 计算的 68 个 validation 窗口差也全部为负。没有重选系数、试算 validation 最优系数、计算新的 NDU 风险或新增模型入口。

本审阅只执行 stdlib 的 JSON/字节/整数/Fraction 核验、AST 阅读和保存 F32 字节的范围扫描。没有 import 科学候选、Torch 或旧模型，没有新的 F/B、训练、控制求解、NDU 求根、FD、参考 oracle、H 进程或普通 Git ref 写入。原科学运行由 Root 唯一派发。

## 固定来源

| 原件 | 身份 |
|---|---|
| 源包 | Git blob 4dd7affedafa71fd7ef8c770123c39abf05d088a；661179 B；SHA256 a2c836337b49007e60d75fb71f7c8d5da66904ed0e6c4db99cd615af32d53242 |
| 正确 owner 包 | Git blob 5289895e972ddb404fef3fc1b914aa9e3aa2cfc8；1528720 B；SHA256 3884d00a232587595fab10039ea4a41a922e80abd6f7af9f0332aeabebb9ab62 |
| 原 H | rog/1a2c2f48700-49c7-18a9c；request digest 516d4d2220153bdaf8039998cba154324f3949a7ada22dc0765614db9708054a；fingerprint 字符串 5867430698496113626 |
| 原 RESULT | 451828 B；SHA256 ad95dd525abbf0efa2d588e49f6eb12fb8697e2007ddc79991d0da03321f1308 |
| 原 OUTER_RESULT | 59728 B；SHA256 208dfadba22e21b52c1fa0fc03a53ee42f0b32119a1a36cea4ad8248e9acc5e3 |
| 原 ARTIFACT_INDEX | 19012 B；SHA256 a5340595c4948dd606dfdcb753e4d8e619e312ad333f5dacde8298aa98f60c3b |
| 原 tar.gz | 11174588 B；SHA256 62781c62b49c19030e4e63f7653ab5fc642a2dd30de42aaf5ae59c574ccb1c59 |

原 H 状态为 succeeded / exit 0，output_complete 与 output_durable 均为 true；stdout seen=stored=1388 B，stderr seen=stored=0，无截断或日志错误。保存的实际科学时间为 0.7609003510006005 秒，outer 为 2.4792706290027127 秒；这些是原运行记录，不是本次审阅重新运行的时间。

源码按原 SOURCE_FREEZE 的 18 件逐字接合，部署包含 freeze 自身共 19 件。outer 的 22 件 source/control 前后记录包括另 3 件 control 文本；不能误称 22 个科学模块。3 个原私有输入、3 个新目录副本、2 个解释器身份和 launcher 的 Torch/NumPy 身份记录前后相同。参数清单为 HCSN 22 张量、MLP 6 张量，before/after 的形状、原数据 hash、对象标识、版本与梯度 presence 原字一致；全部 requires_grad=false，gradient_is_none=true。没有把外部 Torch 库或解释器 ELF 宣称为已归档正文。

## 完整运输与原件保存

读取固定版本：

66306:27205295:11174588:1798567140019271867:1798567140019271867

共 171 页，第一页复用 Root 已保存的原响应；其余均按原 offset / limit=65536 / expected_version 读取。每次返回立即保存完整工具响应和解码块；最后一页 offset=11141120、长度33468、EOF=true。最终远端 file_info 的 size、SHA256、version 与拼接文件一致。不存在未回收页。

一次 8 路读取中，29/30/31/32/34/35/36 页首次返回 SSH connection closed（工具标为 INVALID_ARGUMENT，remote helper exit255）；7 份完整失败响应保留。后续仅对同版本相同偏移作只读补取，未启动任何新科学进程。其余响应、重试后成功块与完整运输索引均保留；后续并发降低后恢复正常。

独立验证单个 gzip member、CRC、解码长度 13383680 B、tar 安全相对路径/常规文件类型/无重复及尾部填充。41 个实际成员共 13349729 B，全部与原 outer 索引的 bytes/SHA256 一致；两个可选失败文件明确缺席。没有解压内层 ZIP 的 test.rgb8；本审计只读取 ZIP 中央目录，连 train/validation 像素也未重新解压。

完整原包位于同目录 VIDEO_FINAL100_MIX_COMPLETE.tar.gz；完整 41 文件位于 originals/。peer JSON 包包含完整文本原件、源闭包、审计程序与结果、运输索引和失败原响应；七个二进制成员保留在完整原包和 originals/，不是摘要代替。TRANSPORT_INDEX.json 列出所有本地分块原件的完整身份。

## 固定菜单与计算核对

SOURCE_FREEZE 的计数与原 RESULT attempted/completed、outer 实际计数完全相同。审计没有直接接受预填 MAC：它逐个核对 742 个 Linear 记录的输入形状、参数形状、rows、in/out_features、是否存在 bias，再用整数乘加独立求和。

| 项 | HCSN residual | MLP residual | 合计 |
|---|---:|---:|---:|
| 完整 forward | 14 | 14 | 28 |
| window presentations | 102 | 102 | 204 |
| 未来帧 presentation | 408 | 408 | 816 |
| Linear calls | 616 | 126 | 742 |
| Linear 矩阵 MAC | 340918272 | 35174496 | 376092768 |
| bias adds | 7859712 | 1260516 | 9120228 |
| HCSN stem calls | 56 | 0 | 56 |
| HCSN sample tokens | 22848 | 0 | 22848 |

train 每 arm 为 68 窗口、9 个 batch；validation 每 arm 为 34 窗口、5 个 batch。2 初始化、2 个既有 final100 checkpoint 装载、2 个 train gamma 拟合、12 次原 metrics 调用；0 backward、0 optimizer update、0 test pixels、0 NDU roots。保存的 826 条完整 forward/Linear/stem 记录均 started/returned。816 是重叠窗口中的预测帧呈现数，不是 816 个独立视频样本。

这个 MAC 项是完整的已记录 nn.Linear 权重矩阵计算；HCSN 内部其他运算、逐元素运算、输入/权重装载、框架和硬件开销不能被它冒充为总 FLOPs 或货币费用。已有源码与本轮合同都保留正 gamma 的完整神经模型激活成本。不能按 gamma 乘缩模型费用；本次离线诊断即使某策略选 COPY 也已经实际做过固定 28F。

## A/B、训练系数和固定评价

固定预测为 COPY 的 a 与保存 final100 rollout 的 b。混合发生在整个预测完成之后，p=a+gamma(b-a)，并不将混合后的图像反馈进 rollout。原评分保持每 capture 17 个重叠窗口、4 个未来时刻、3 通道、32×32 像素的既定等权方式。

保存 L0/A/B 的逐窗口平均、逐 capture 平均与各 horizon 平均全部接合；以保存二进制浮点数的精确 Fraction 检查 L0+2 gamma B+gamma² A 与原直接 MSE。最大差为 161/73786976294838206464，即 2.1819568721270777e-18，使用的是原冻结的 1e-12 容差。没有放宽容差，也不将这项保存代数接合称为逐像素实数证书。

| arm / split | L0 | A | B | 保存 gamma |
|---|---:|---:|---:|---:|
| HCSN train | 0.008044944132723938 | 0.0006961500671756999 | -0.0006040099400377698 | 0.8676432977852819 |
| MLP train | 0.008044944132723938 | 0.0001692540827153552 | -0.0001804421340997781 | 1.0 |
| HCSN validation | 0.0003829452809911789 | 0.00020868120991320637 | 0.0000011559422169050965 | 同 train |
| MLP validation | 0.0003829452809911789 | 0.00014517117088874877 | -0.000007250253295244063 | 同 train |

只对 train 重建原已保存的分支和 gamma：HCSN 为 interior、MLP 为 right_endpoint，二进制64 word 与原政策字段一致。没有对 validation 作 fit。TRAIN_POLICIES 原件与 RESULT 的政策对象相同，写入顺序在任何 validation 预测之前；冻结源码的 fsync 返回后才调用 validation 解压。科学实际归档读取顺序也恰为 manifest、两 attribution 文本、train、validation，不含 test。

## 必须保留的负结果

| arm | split | COPY MSE | final100 MSE | train-gamma mixture MSE | COPY − mixture |
|---|---|---:|---:|---:|---:|
| HCSN | train | 0.008044944132723938 | 0.007533074319824099 | 0.007520878956454478 | 0.0005240651762694597 |
| MLP | train | 0.008044944132723938 | 0.007853313947239739 | 0.007853313947239739 | 0.0001916301854841991 |
| HCSN | validation | 0.0003829452809911789 | 0.0005939383753381954 | 0.0005420474077565772 | -0.00015910212676539836 |
| MLP | validation | 0.0003829452809911789 | 0.0005136159452894396 | 0.0005136159452894396 | -0.00013067066429826076 |

validation 的逐 capture COPY − mixture：

| arm | capture | 差值 |
|---|---|---:|
| HCSN | boat | -0.00012182779194014378 |
| HCSN | hockey | -0.00019637646159065313 |
| MLP | boat | -0.00013749257338544307 |
| MLP | hockey | -0.00012384875521107832 |

SAVED_AUDIT.json 保留全部 68 个 validation 窗口的原 L0/A/B、固定 gamma、有号差与精确保存数有理表达。所有 68 项为负。训练并非逐 capture 都赢：MLP 的 horsejump-low 差为 -5.160463318335667e-6，也原样保留。此前 validation 已被观察，这不是新 holdout；没有重新将同一验证集包装成新泛化证明。

旧 AGGREGATE 的 164944 B / 9f017a52… 原件保持；旧两 qualification JSON 与原 ARTIFACT_INDEX 逐字身份接合，learned_path_qualified=false、trained=false。原 selected_step=0 不因本次 train 内拟合改善而改写。新结果的完成标志只证明固定诊断完成，不证明 learned 输出优势。

## 完整预测字节

| 文件 | bytes | SHA256 |
|---|---:|---|
| residual_hcsn_state.train.prediction.f32le | 3342336 | 7ee221b41b424c48e1950ffa3cfeeca1ba610988043d3e78bd8f90f6753d191a |
| residual_mlp.train.prediction.f32le | 3342336 | 4b904415afeaa9e77b9827470393209695c314974445fb9da3f797acff0fa807 |
| residual_hcsn_state.validation.prediction.f32le | 1671168 | 01aa1a2a763262ec901178abe6ec8fce59563856cabc1a0756c70cc2daef76b6 |
| residual_mlp.validation.prediction.f32le | 1671168 | f317d973261039094b84fea3a8c6b4d43c805a8de3f863f2158a081578e05386 |

总计 10027008 B、2506752 个 F32 坐标，本次逐个扫描均为有限数且在 [0,1]。后续若另行授权保存数据诊断，可用这些已有字节，无需为获取 b 再作模型 forward。本审计没有重算每个像素的 A/B；独立核的是完整保存 A/B 的层级均值和二次代数，原程序的像素计算由已封源码与原实际调用记录约束。

## NDU 与范围

capture 经验 law 的 train 权重为 1/4、validation 权重为 1/2，均按原 capture 定义保留；不能冒称真实人口 conditional law。每个 atom 的 [-L0,-2B,-A] 系数都与原统计接合。clock、rho、lambda、beta、质量单位换算、COPY 成本、正 gamma 完整激活成本和 NDU-optimal gamma 都仍为 null；NDU_evaluations/root_calls 均为0。

因此本轮只得到固定真实输出的 MSE 诊断与完整证据，未得到 NDU 最优 gamma、净 NDU 收益、生产资格、全模态质量优势或外部语义质量证明。COPY/均值/静音/bigram 等其他任务基线也不因本结果而被删除。

## 审计程序自身的保留记录

AUDIT_SAVED 第一稿在 AST.literal_eval 读取不需要的 READ_CAP=16*1024*1024 时拒绝 BinOp，发生在0项数据检查之前。原稿、完整失败结果和工具回执保留。最小修订仅将字面量读取限定为本审阅需要的 TOLERANCE/BATCH/ARMS/SPLITS/EXPECTED；没有执行源码表达式或改科学源、原输入、固定菜单、容差或结果。修订后完成上述 550 项审阅。

归档 helper、主 saved-data auditor、历史资格接合脚本、所有检查结果和实际工具回执均在 audit/。本审阅产生的数值仅为保存数据的身份、整数计数和原公式的一致性核验。

## 格式门独立状态

另一个正常 fmt 的 SOURCE_ONLY 包为 22a3f8dae206418b9eb92260eb184932ccab2ae3，覆盖114e61e…→98898ccd 的53提交/203文件；48个 experiments Python 不在原 formatter自动scope。Root 随后报告唯一正常入口在 git fetch 的240秒准备线终止，fmt_attempts=0。这个准备失败与视频科学成功分别保留；本审阅没有重启格式命令，也不称 research Python 已格式化。

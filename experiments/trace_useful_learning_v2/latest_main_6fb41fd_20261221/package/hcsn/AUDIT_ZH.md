# main@6fb HCSN 原生训练与结构化编辑只读审计

审计日期：2026-12-21（America/New_York）。固定来源：TrillionniumFoundation/hepta-private-ci，提交 **6fb41fddbb9edfe4cadf98ae42bd99bb59107c6f**。通过 GitHub plugin 固定 ref 文件接口取得；没有混入搜索所示后续默认分支的文件。

## 核心结论

项目已有真实原生反向训练，也已有无需新增 body BP 的实际内部参数编辑。后者在保存实验中只获得固定训练面板的小幅改善，开发集反而变差，尚无替代 BP 的质量或训练时间优势。不能把这些成果概括成“只有静态算子、没有内部学习”，也不能扩成“无 BP 训练目标已经完成”。

本轮只读核对源码、方程、原执行回执和保存结果复核文件，没有运行模型、solver、训练或编译。原实验的 PASS 没有转记为本轮新实验。封包时另发现当前 checkout 与封存协议的源码身份失配，详见第六节。

## 一、四个模块的实际执行与结果

| 模块 | 实际操作 | 观察结果 | 资格边界 |
| --- | --- | --- | --- |
| qvi_sensitivity_20261221 | 原生JVP、手写reverse VJP；三路线真实25步SGD | 相同受限更新轨迹数值一致，开发CE略降，正确数1135→1134 | 梯度实现与固定子空间训练；没有准确率或替代reverse的优势 |
| inverse_force_20261221，v2 | 输出解析CE目标、轨迹逆控制、约束回归流程 | 四尺度均在逆sigmoid可达性阶段拒绝；0回归、0接受更新，最终模型原字不变 | 输出目标下降未越过轨迹可达条件 |
| reachable_inverse_20261221，v3 | 全特征共同径向收缩、原生forced轨迹、共享系数回归、patch及自由前向 | 四尺度×256例可达；16个upper-cell回归KKT有效；四候选fit CE都升、正确数195→194，全部拒绝 | 该面板的可达性阻塞关闭，自主body任务下降仍失败 |
| feedback_edit_20261221，v4 | 复用v3 effective32方向，四个固定负向点真实patch/前向选择 | 四点通过fit gate，选−1；fit CE 0.8309538351994313→0.8307883245565140，195/256不变；开发CE 0.8831986418328500→0.8836217731406153，1135→1133 | 有真实内部fit编辑，无新增body BP/JVP/VJP或回归；泛化和总训练优势未成立 |

来源：[原生训练报告](snapshots/tools/hcsn/qvi_sensitivity_20261221/TRAINING_REPORT.md)、[v2结果](snapshots/tools/hcsn/inverse_force_20261221/RESULT_REPORT.md)、[v3结果](snapshots/tools/hcsn/reachable_inverse_20261221/RESULT_REPORT.md)、[v4结果](snapshots/tools/hcsn/feedback_edit_20261221/RESULT_REPORT.md)。

v4的32个允许raw坐标确实改变，其余134坐标逐位不变，并非把假设feature CE冒充已实现网络CE。但fit CE相对降幅仅约0.019918%，没有新增正确样本；开发集两个指标都变差。只有原协议选中的−1接受开发评估，不能替其他三个未观察的开发结果填写收益。选择只依赖fit；开发公布后仍保留原选中checkpoint。

## 二、有限算子、完整反向路径与真实训练

HCSNQ001是固定8个Cell、每Cell40个active bin和8个refractory bin、166参数的离散概率律。跨Cell传递归一化边界，Call/Risk观测留在本地；事件量是概率质量流的期望，不是逐样本二值spike阈值。局部Call/Risk解析场、固定边界观测求解、8×8 head目标求解和每个upper Cell的8系数回归，是可核对的有限算子。它们不自动解出动态全局最优控制QVI，也不自动完成跨层信用分配。[数学对象及边界](snapshots/tools/hcsn/qvi_sensitivity_20261221/CONTINUUM_AND_TRAINABILITY.md)

reverse.rs则有真实离散反向传播：从logit cotangent穿过readout、保留时间步的概率迁移、移动边界、新边界reset、FIFO、观测和初始deposit，返回全部166参数及所有输入frame的梯度。只有一次逆序时间遍历，不是逐坐标JVP；没有自动微分依赖不等于没有BP。[反向推导](snapshots/tools/hcsn/qvi_sensitivity_20261221/REVERSE_DERIVATION.md)、[源码定位](CODE_LOCATIONS.md)

**166坐标梯度资格不等于166参数训练。** 实际pilot固定head90，将76个body参数更新限制在固定4维DCT子空间；25步、batch32、学习率0.01，800个不同训练样本。原fit样本17的166坐标×两差分步长，共332项通过；更新路径另有200行数值比较。reverse、4个JVP和中心差分训练同一CE目标，后两者仍使用梯度。[机器结果](snapshots/tools/hcsn/qvi_sensitivity_20261221/TRAINING_RESULTS.json)

四个目录没有新的、经过同质量计时验证的“隐式求根替代BP”训练器。其他分支的stationary implicit、连续伴随或不同HCSN模型不能混入这次测量；项目既有条件化连续梯度理论也不能被说成不存在。本轮未重审其完整依赖链。固定40/8运行、固定网格敏感度一致与一般连续极限资格分别陈述。

## 三、下降目标、可达轨迹和共享系数实现是三道条件

固定head令 \(A=WW^\top\)，取
\[
d=(A+\lambda_f I)^{-1}W(e_y-p).
\]
softmax CE满足 \(\nabla_f^2L\preceq A/2\)，故对 \(0<\alpha\le1\)，
\[
L(f+\alpha d)-L(f)
\le-\alpha[(1-\alpha/4)d^\top Ad+\lambda_f\|d\|^2].
\]
这是精确目标feature的有限步下降；数值求解另有残差修正。它使用输出CE解析导数和固定head，不能称全流程零导数。[v2 METHOD](snapshots/tools/hcsn/inverse_force_20261221/METHOD.md)

v3每个样本用同一个 \(\beta\) 缩放全部8个feature，并逐时间检查 \(q^*=q^0+s\beta\delta q\) 的严格内点裕量。共同缩放保留下降方向；逐feature任意缩放不能直接继承证明。没有与checkpoint无关的统一正步长下界；接近sigmoid端点时可保证步长和收益都可能趋零。[v3 METHOD](snapshots/tools/hcsn/reachable_inverse_20261221/METHOD.md)

下一独立条件是全体样本和时间共享的32个effective系数能否实现轨迹。v3确实完成四个候选的回归和自由前向，结果为负：

- 16个回归gain下界均未激活，系统条件数约6.22–6.60，KKT自由残差不超过约8.88e−16。
- 回归只消除约8.1%–10.7%的anchor forced-drive MSE。
- 实际feature变化与目标的全局cosine仅约0.043–0.068。
- 四个真实候选平均CE全上升、正确数均少1，最终返回原模型。

这些不能归因于本次gain约束激活或病态线性解；也未单独辨认共享表达限制、固定ridge度量和forced-to-free变化各自贡献。不能推出其他目标构造均不可能，或降低lambda必解决。[v3保存结果复核](snapshots/tools/hcsn/reachable_inverse_20261221/SAVED_RESULTS_AUDIT.json)

v4反向探测的fit成功依据是四次新的真实自由前向。正向端点变差本身不证明负向必成功，也不证明原点导数符号。它仍使用标签和全局任务前向反馈，继承方向又含父实验的输出CE信息。[v4 METHOD](snapshots/tools/hcsn/feedback_edit_20261221/METHOD.md)

## 四、实际成本与对照口径

| 运行 | 保存时间 | 解释 |
| --- | ---: | --- |
| 四维SGD reverse训练 / route总计 | 1.257203984 / 3.450078111秒 | route含setup、初末开发评估、输出 |
| 同轨迹四JVP训练 / route总计 | 2.751608548 / 4.958473737秒 | 800 retained forwards、3200 JVP |
| 同轨迹中心差分训练 / route总计 | 5.229031688 / 7.395399533秒 | 6400扰动forward已含在7200训练forward内 |
| inverse v2科学进程 | 4.808201613秒 | 提前拒绝，0回归、0成功更新 |
| 同32 raw坐标VJP-SGD参照 | 5.549568622秒 | 24×32训练样本、24更新；非等查询/几何/质量 |
| reachable v3科学进程 / 成功尝试含编译归档 | 6.163063237 / 11.790481888秒 | 四候选全部拒绝；两次此前构建失败另存 |
| feedback v4科学进程 / 含归档 | 16.409220390 / 19.671796413秒 | 新1024 fit +1495开发 =2519次forward，复用父方向/二进制 |

依据：[pilot执行回执](snapshots/tools/hcsn/qvi_sensitivity_20261221/TRAINING_EXECUTION.json)、[v2执行回执](snapshots/tools/hcsn/inverse_force_20261221/EXECUTION.json)、[v3执行回执](snapshots/tools/hcsn/reachable_inverse_20261221/EXECUTION.json)、[v4执行回执](snapshots/tools/hcsn/feedback_edit_20261221/EXECUTION.json)及相应保存复核中的成本层次。

相同SGD轨迹的这次比较中reverse训练段最快。pilot在desktop Linux运行；v2/v3/v4在workspace Xeon8573C运行，不能混作同主机基准。pilot正确数1135→1134，数值一致性PASS不是质量gate。

v2短耗时包含提前拒绝而没有支付的后续工作，4.808/5.550不能构成训练加速比。v3有1280 retained forwards、2775 omitted评估、81920 forced law调用、327680 phase调用，这些与forward样本数是不同单位。baseline完整VJP还计算随后弃用的冻结坐标和输入梯度，不是优化过的upper-only反向内核。

v4没有重拟合方向或编译worker；4个patch、4个fit批次、inspect和一次开发评估均计账。父方向发现、v2/v3失败、可达性、回归和验证不是免费。owner/worker/process/归档时间嵌套，不能相加；第二次v3磁盘故障的完整外层时间未知，不能计零。没有完整累计端到端时间，也没有同质量重复交错计时的time-to-quality优势。[v4保存结果复核](snapshots/tools/hcsn/feedback_edit_20261221/SAVED_RESULTS_AUDIT.json)

## 五、数据、模型身份及能力边界

原始fit输入5999例；逆编辑使用固定256例，索引(37*i+17)%1000。1495例development此前已暴露，不是独立测试；保存记录称未打开official test。v3由v2的fit不可达结果驱动，v4由v3失败方向驱动，均为明确adaptive continuation。

本包不复制模型、数据或结果大ZIP；现有SHA身份列于[BINARY_AND_ARCHIVE_BINDINGS.json](BINARY_AND_ARCHIVE_BINDINGS.json)。这些是原记录绑定，不是本轮重新下载大二进制的校验。文本快照则逐文件实际重算Git blob与SHA256，见[SOURCE_MANIFEST.json](SOURCE_MANIFEST.json)。

这里没有用户数量增长、Cell自动增生、开放网络并发训练或新foundation model实验。结果可为有限Cell适配、反向fallback和候选验收提供证据，不能承担自发组织和通用模型涌现的证明。

## 六、封包时新增发现：当前checkout与封存源码pin失配

38份原字快照逐一重算Git blob，与固定6fb响应全部相等。仅作内容身份检查，12项声明source pin中有2项引用失配，指向同一文件：

| 字段 | 值 |
| --- | --- |
| 文件 | tools/hcsn/qvi_sensitivity_20261221/training_common.rs |
| main@6fb Git blob | 0010eba03114e207b19a000f76a13d50db6d73af |
| main@6fb字节数 / SHA256 | 4953 / b23015a2ba27fd0059d65ed01a9ca943a4d3e277eb6eb9b41d0eaa0241225c97 |
| v3/v4协议要求SHA256 | 701577d4b2c9bed77c6112132d1ddfbe99dfe38ed78d47bf601230af495671d8 |
| 原v2/v3执行输入记录长度 | 5014字节 |

v3的v2_sources和v4的sealed_sources都要求后一SHA。run_reachable_inverse.py154–159行、run_feedback_edit.py49–54行会在worker/model工作前抛错。**固定6fb checkout按现有README直接准备当前源码，会被自身source identity gate阻止。** 这是确定的源码与协议复现条件失配，不是本轮新启动的失败训练；没有执行owner制造重复失败。

历史执行回执绑定所需5014字节版本，不能由当前失配反推历史实验失败。当前tangent/reverse与若干历史输入也不同，完整矩阵保存在[SOURCE_BINDING_CHECK.json](SOURCE_BINDING_CHECK.json)。没有假设差异必然只是格式化，也未把当前SHA倒签到旧测量。

后续复现应从相应冻结输入归档恢复确切版本到独立布局、保留原协议；若采用新源码，须独立记录新源码/协议和执行身份。不能删除或放宽identity gate，或改写历史协议来令旧观测看似属于当前字节。本包封存时未实施任何修复；后续恢复交付须独立版本。

## 七、本轮审阅范围

SOURCE_MANIFEST逐项给出Git blob、字节数、SHA256、来源URL和review_scope：全文取得不等于逐行完整源码审计；关键代码按CODE_LOCATIONS说明审阅。CONTINUUM_AND_TRAINABILITY主要审第1、7节，其余理论未重新证明。

verify_snapshot.py只用标准库核对保存的文本身份，不导入实验模块。其passed仅指快照与固定Git blob一致，不表示v3/v4复现gate全通过。原SAVED_RESULTS_AUDIT的PASS是历史保存复核，没有计作本轮新native、solver或训练结果。本轮没有重新展开全部历史ZIP或复算全部预测。

可用于综合报告：HCSN完成了原生全参数敏感度实现、固定子空间真实梯度训练及依赖已训练head和继承方向的内部fit编辑。可达性与局部约束求解有进展；共享系数实现任务、独立泛化、同质量总成本及开放系统规模收益仍有独立未闭合条件。v4的正向fit证据与开发集负证据应同时保留。

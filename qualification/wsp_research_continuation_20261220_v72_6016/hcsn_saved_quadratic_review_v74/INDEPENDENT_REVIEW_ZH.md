# HCSN v3 保存二次型诊断：独立执行前审阅

客户端审阅日期为 2026-12-20。新二次型求解、实际残差下界计算、模型执行、反向传播、参数写入均为 0。本次只审源码、读取既有归档并核对身份和字段维度。

## 结论和修订闭合

初版数学核心通过，但存在两项执行前缺口：先哈希 ARCHIVE.read_bytes() 后再按路径重开 ZipFile，没有绑定实际消费的同一份原件；协议承诺的每尺度四单元等权合并与 anchor→ridge→floor 分解尚未实现。这两项已交 root，修订后均闭合。

最终判定为 **PASS_AFTER_SOURCE_IDENTITY_AND_AGGREGATE_CLOSURE**。修订只增加已验字节的 BytesIO 读取、精确汇总、额外复核字段、长度断言和失败信息处理；没有改变输入、16 个系统、约束域、矩阵求解方法、科学预算或质量结论。完整初稿和修订稿、两份 diff、逐字节 SHA 绑定均保存在本目录。原审阅发现没有被覆盖。

## 输入身份与量纲

归档 RESULTS.zip 实际 1769490 字节，独立 SHA-256 为 f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73，与固定主线 4b6c03b80ab767a9fcb6e31372df0736a8d61284 的身份记录一致。8 个输入成员均已核对：4 个候选，每候选 COLLOCATION.json 与 REGRESSION.json；每候选 4 个上层单元，每单元 20480 行、8 个系数，尺度顺序 1、0.5、0.25、0.125。只读维度核验未执行回归。

归档生效 force_solver.py 的 SHA 为 cb1d6ba33ebe6a10fb88ed4a991d3b4b7612faa98a4525a8d41d69d7045cae29，force_collocation.rs 为 ca2a0402c0bc5b0e457e611b00ff07ee885d062a7fd971c9b2888f3f6ab0aa8b；与审阅的 restored source 逐字节相同。归档另含 preexec_v1 的历史 solver，它不作为本次生效来源。

原 collocation 累加 G=Σxxᵀ、h=Σxy、y²=Σy²，y 是 sigmoid 反解得到的 drive。x 的后两项为带固定符号的 phase observations，对应后两个正 gain。故 q(c)=(cᵀGc−2hᵀc+y²)/n 是 drive row 的平均平方残差，单位不是 CE。原 ridge 在标准化坐标 β=Dc 下计算同一残差，再加 λ‖D(c−anchor)‖²；当前诊断去掉该正则项，比较同一个保存二次型中的 anchor、实际 ridge 拟合点和无 ridge 约束最优点。它没有把原正则项重复计入残差。

## KKT 和求解完备性

每个 JSON 浮点经 binary64 解析后由 Fraction 精确保留该二进制值。逐元素对称核对、LDLᵀ 的所有 d_j>0 及全部元素重构，证明的是保存矩阵的精确正定性。正定矩阵的自由主子矩阵仍正定，固定次序无 pivot 消元的枢轴非零；无约束解还核对 Gu=h。

约束 c₆,c₇≥ℓ，ℓ 为 binary64(1e−8) 的精确有理数。令 r=Gc−h，则 ∇q=2r/n。下界写为 ℓ−c_i≤0，驻点要求 ∇q−μ=0、μ≥0，因此 active 坐标 r_i≥0、free 坐标 r_i=0。源码符号正确；记录的 gradient_half_unnormalized 就是 r，不是除 n 后的完整梯度。

两个下界共有四个 active subsets，源码全部穷尽并核验所有 gain 的原始可行性、free 驻点及 active 梯度。严格凸与线性可行域保证有效 KKT 点是唯一系数最优点；零乘子边界可能使多个 masks 描述同一点，不能另称 active mask 唯一。anchor/ridge 的 8 维长度与相同 gain 下界均已显式核验，所以 floor≤q(anchor)、floor≤q(ridge) 的精确断言正确。

## 精确汇总及范围

修订按原尺度顺序对 4 个单元的 Fraction 值求平均，保存 anchor、ridge、无约束 floor、gain 约束 floor，以及 anchor−ridge、ridge−floor、gain 约束附加残差和以正 anchor 为分母的比例。4 个单元的 n 都是 20480，故等权平均也等于该尺度 81920 个 cell-row 的总体均方残差。若未来行数不同，这个等同不能沿用。

每个尺度有自己的 forced states/目标统计；这些平均是尺度内部诊断，不是跨尺度共同可实现性定理。remaining fraction 在保存二次型负最小值时可能为负，不能按概率解释或裁零。无约束系数可以有不合法的 gain；受约束结果才对应所声明的有效系数域。所有系数只写入诊断结果，没有写回模型。

即使保存二次型最小值严格为正，也不等于原精确逐行矩阵的正残差证书：原统计经浮点累加，而逐行原值和累加误差界未完整保存。G 正定仍不能单独保证 augmented statistics 对应真正的平方和；负最小值必须保留。更不能把此结果升级为自由轨迹 CE、分类质量、HeptaTrader NDU 或训练替代优势。既有 v3 四项自由运行 CE 都上升、全部拒绝的负结果须保持。

## 预算和失败信息

固定工作量为 16 个 8 维系统：16 次 LDL 和 80 次线性求解，不导入模型、NumPy、Torch 或原 solver，不生成新样本。CPU 20/22 秒、wall 60 秒、AS 256 MiB、单文件 4 MiB 未增加；新汇总同样经过有理数输出位宽检查。

合作式 CPU 18 秒/wall 58 秒检查和 SIGALRM/SIGXCPU 可捕获异常会进入 finally 保存已完成前缀。修订协议已经撤回“硬终止必能写完整结果”的过强承诺；硬 kill、环境故障或写出失败仍需外层回执如实报告，不能补成功结果。一个不影响正常执行的记录细节是 SIGXCPU 目前沿用“60 second wall budget”异常文本；如发生超时，必须依真实信号/外层回执区分 CPU 与 wall 原因，不把该文本当成实际墙钟证据。

## 证据文件

INITIAL_REVIEW_BINDING.json 绑定初版、归档、8 个成员及源文件匹配。FINAL_REVIEW_BINDING.json 绑定修订版和上述结论。INITIAL_* 与 REVISED_* 保留两版，*.diff 保留修订。此次审阅没有运行 analyze_saved_quadratics.py，实际 16 个系统是否完整完成仍待唯一正式执行回执。

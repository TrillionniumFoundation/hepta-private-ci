# 单事件精确跳跃梯度：本次加法整合审阅

## 已整合的范围

本目录保留公开来源分支 `research/pft-joint-transport-20261229-9712` 的固定 head `7976ff9cb95879163d0eb0cb7150477beb18eac9` 中全部 19 件原文件，共 101,704 字节。原路径、原 Git blob 和原字节均保留；仅另加本说明和 [整合来源清单](INTEGRATION_PROVENANCE_20270101.json)。这是一组材料的加法整合，原来源分支仍有其他分歧内容。

本次发布前以 main `568c2bc90ec6acc2283d3c89fbeff34e8fc19c8f` 的完整祖先目录树逐层核查：目标 `hcsn_single_event_v1` 目录不存在，19 件原文件及两件新说明的路径均可加法引入。此前还对 main `759ceeb6eccbc48d07fcca843f4df304f6e1cd0c` 的完整叶树做过比较：19 条路径与 18 个非空原文件 blob 均未出现。空 stderr 的通用空 blob 不算独有实现。

## 源码与数学审阅

全文审阅两份代数核心、literal checker、完整数学接口、既有 peer、执行协议及准备、启动、终态和结果记录。peer 列出的其他背景来源仅核对身份元数据，未据此声称本次重审所有背景证明。背景相对链接仍属于原来源分支语境。

`event_pullback.py` 与 `phase_event_geometry.py` 只使用标准库，checker 只调用这两个同目录核心。定义 gamma = g_t + nᵀ f_minus、v = f_plus − R_q f_minus − R_t、b = L_minus − L_plus + ell_t + ell_qᵀ f_minus，则源码的 S = R_q + v nᵀ/gamma 与 B = R_theta + v g_thetaᵀ/gamma 保留完整 saltation 和事件参数项。伴随跳跃为 lambda_minus = Sᵀ lambda_plus + ell_q − (b/gamma)n；显式参数项为 ell_theta + R_thetaᵀ lambda_plus + (lambda_plusᵀv − b)g_theta/gamma。两侧 running、junction、时间、guard 和 reset 项均已核对，矩形 reset 不需要逆矩阵；负横截允许，gamma = 0 拒绝。

Phase 几何是确定性事件 g = z0 − h、R = (r,a0,z1,a1)。14 个原列与新增 h/r 两列的语义必须由调用方绑定；相同的 4×16 形状本身不证明坐标来源。连续参数密度、初态、终端及分段总梯度贡献也已静态核对。

精确性针对输入 int、Fraction 及有限 float 的存储值。guard_value 必须精确为零，事件严格位于连续段内部；核心不定位事件根，不把近似 residual 投影为零。实现有 8×8 状态维、32 参数、64 段、8192 位及 20000 显式有理原语门；原语计数不覆盖 GCD、临时整数、解释器、序列化和整个进程成本。

## 此前已经实际完成的资格

[原始 RESULT](actual_result_v1/RESULT.json) 为 16,861 字节，SHA256 为 `778f38580562f4948c400963e2fcd1cb886f418bdc53b3e7432a58c21f16b3f8`，与原 ROOT_ACCEPTANCE 对齐。记录包含 18 组、174/174 检查、20 次 API 尝试、12 份完整返回与 8 份拒绝 trace；本次读取并核对了这些原始记录，未重新执行 checker。

23 项来源身份检查全部相符：freeze 7 条、启动前 8 条、运行后 8 条的字节数和 SHA256 均一致，前后列表完全相等。显式算术 attempted、returned、accepted 计数分别合计 1000。原进程 exit 0，stderr 0 字节；whole launch real 0.16 s、user 0.12 s、sys 0.02 s，原记录的峰值 RSS 为 null，继续保留。

矩形例的 lambda = (8,0)、事件梯度 = (10,6)，Phase h/r 梯度 = (−4,2)，连续参数密度 = (37,51)，总梯度 = (25,40)，与先前静态推导相符。准备、连接失败和 prepared 文件保留历史状态；完成状态由 [实际结果说明](actual_result_v1/README_ZH.md) 衔接。本次新增科学执行、ODE、事件定位器和云资格调用均为 0。

## 能力边界与后续使用

该材料提供可复用的确定性局部事件梯度代数。174 项 literal 检查不证明 Brownian 首达导数、真实事件位置、事件拓扑稳定、金融继续域、ODE 或伴随误差、native 接入或真实任务收益。它与 R19 完整概率状态、预定时钟、已知模型的 matched-control 构造分别承担不同任务。

同一来源分支的 Phase 轨迹 bridge 与 local-once 执行材料属于单独审阅和整合范围，未包含在本次 19 件原件中。原源码及历史资格不因本次整合而被重写，也不把此前真实运行冒充为本次新实验。

# 固定 Pythia 输出头的 Gaussian 追加单元

本目录在真实 Pythia-14m 固定输出头和旧 R17 hidden captures 上，构造一个追加 Gaussian 残差。父头保持原字节，不执行 backbone，不重新生成文本。tiny 通过不代表真实质量通过，首跑原始结果另存 `result.json`。

部署 logits 为 R(x)=xWᵀ+Σⱼ exp(−‖x−zⱼ‖²/(2w₀))Cⱼ，H₀=1。W 是固定 50304×128 F32 无 bias 输出头。z 按原顺序取 32 个保护点、8 个编辑点；宽度是全部 780 个无序锚点对距离平方中位数的一半，仅依赖几何。目标 logits 在全部词表上做最小欧氏投影，要求指定 token 的 margin≥1。保护点 RHS=0，联合 Gram 只解一次，条件数上限10¹²，不加 ridge、不调宽度。

只保存投影差 D 的非零列并集。最坏情况全部词表列都活跃。固定 Gaussian 核下，各列最小 RKHS 范数插值唯一；有限点约束不等于唯一恢复任意神经网络历史权重。

## 数学与数据范围

线性旧头是调和函数。连续 heat 延拓须取 w(t)=w₀−σ²t>0 和质量因子 (w₀/w(t))^(d/2)。softmax 概率需要额外二阶 Itô 项；全空间线性头无界，不能套用 Y 有界的旧定理。本实验只计算部署时点，没有模拟 FBSDE 或认证浮点 PDE 残差。有限保护锚点不保证其他输入不变。

target 为8行 teacher-forced 缓存目标输出；protection 为32行，缺少完整 next-token 标签，所以不编造 NLL。old_fit 为256行/128篇文章，仅评价，不以其标签拟合；old_diagnostic 为128行/64篇文章，是已经观察过的旧留出，明确不是新鲜测试集。两组源文章集合不相交；没有按诊断质量选择候选。

## 保存、评分与方向

预声明三条实际保存回放：F64参数/F64运算、F32参数/F32运算、F32参数/F64运算。前两条分别给出插值参考与真实低精度端点，第三条只分离参数舍入和运算舍入。F32 路径的距离、exp、乘法及加法保持 F32；评分对实际端点用 F64 stable log-softmax，全部50304类归一化。这不是有向舍入证书，KL 的微小负舍入值保留。

每行保存 Eₚδ、δᵧ、F′(0)=Eₚδ−δᵧ，δ 为实际端点 logits 的差，F 是两端点之间实数射线 NLL。它不是重新缩放参数后逐次 F32 舍入函数的导数。平均 F′(0)>0 时，凸性排除该同方向任意正步长降低平均 NLL；减小步长不自动修复错误方向。这些只读诊断不改变候选。

文章风险先平均固定两行 NLL 改变量，再取最差四分之一文章均值。旧 mean/CVaR≤0、mean KL≤0.01 门限仅明示诊断，保留失败结果。

## 成本与资源

n行、d=128、V=50304、a=40、s个活跃列时，父头仍需 O(ndV)、归一化 O(nV)，追加残差 O(nad+nas)，新增系数 as 和中心 ad。构造还需全词表投影排序、Gram及Cholesky/两次求解。时间、CPU/RSS、原头乘法、Gaussian、残差和评分分别报告，不宣称多机加速或消除原模型成本。

保存 schema `hepta.constant-heat.sparse-residual.v1`：centers/variance/columns及≤1024列 coefficient blocks，每件≤3MiB。reader 足以核对本次可信 save→readback 的绑定、dtype、覆盖和哈希；不是通用不受信任模型准入器，外层必须绑定 manifest 身份。

若正式 profile 明确允许，可一次读取固定公开模型到内存。offline profile 不能用 urllib 绕过意图；本轮使用协议允许的 desktop 现存只读父头，核 raw-F32 与完整文件前后哈希。输出均在 CWD。cloud transport 有16×3MiB硬上限，超额保留失败。45MiB不可压缩合成分卷读回通过，科学调用为0。

## 冻结证据

环境重连丢失未提交的旧草稿。三个原NPZ从固定Git提交恢复且哈希一致；实现明确重建为 recovery-v2，不冒充旧源码字节恢复。见 [PROTOCOL.json](PROTOCOL.json)、[FROZEN_MANIFEST.json](FROZEN_MANIFEST.json)、[GITHUB_INPUT_RECEIPTS.json](GITHUB_INPUT_RECEIPTS.json)、[TINY_TEST_RECEIPT.json](TINY_TEST_RECEIPT.json)、[PREFLIGHT_RECEIPT.json](PREFLIGHT_RECEIPT.json)。

八项tiny首次通过：独立 scalar Gaussian、穷举 active-set 投影、Schur对联合解、实际F32/F64保存与损坏拒绝、三种safetensors dtype解码、独立全词表NLL/KL、F′有限差分，以及文章尾部/无标签保护口径。没有加载真实父头或求解真实锚点。真实候选的保护、编辑与分布质量由首次原始结果判定。

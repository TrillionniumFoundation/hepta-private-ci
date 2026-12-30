# NDU 矩阵无关伴随、训练接口与 HIA 接入审计

本包完成三项可核验工作：给出有限 Reset fuel 的稀疏伴随求解及误差界；把现有训练代码实际更新的参数和导数接口核清；把 HIA 当前原生能力与完整 NDU 求解所需能力逐项对应。理论、源码审计和实际执行记录分别保留各自身份。

## 1. 已闭合的数学问题

对同一固定图、固定策略、参数基点和精确前向值，完整线性化为
\[
dV=A\,dV+b[d\theta],\qquad J=\nu^\top V,\quad
\nu\ge0,\quad {\bf1}^\top\nu=1.
\]
Flow 行非负、只连同 fuel 层、行和不超过 \(0\le\bar\kappa<1\)；Reset 是严格降低 fuel 的单位边；Stop 为零行。重复 child 的系数必须求和。若最高 fuel 为 K，则
\[
\lambda=(I-A^\top)^{-1}\nu,\quad
DJ=\lambda^\top b,\quad
\|(I-A)^{-1}\|_\infty\le C_K=K+(1-\bar\kappa)^{-1}.
\]

伴随从高 fuel 向低 fuel 求解。各层采用共同 n 次 Neumann 展开，并只传播实际保留的 Reset 访问时，
\[
r=\nu+A^\top\widehat\lambda-\widehat\lambda\ge0,\quad
\|r\|_1\le\bar\kappa^n,\quad
\|\lambda-\widehat\lambda\|_1\le C_K\bar\kappa^n.
\]
若 \(B_b=\max_i\|b_i\|_*\)，梯度截断误差不超过 \(B_bC_K\bar\kappa^n\)。

主稿、作者强化附文和独立 peer 均收在 matrix_free_adjoint。主稿最终 blob 为 aa7acb2f35a74c48f6967e1b75e46d6db494c536；强化附文最终 blob 为 e39043a7981694961564a912f4cae6a0b47bc97e。独立审阅已关闭稀疏实现可能隐藏 nN 工作量、空 Flow 时缺少 kappa 非负条件，以及强化附文首段行帽文本错误。旧版本原文保留于 history。

实现复杂度要求明确：以 Flow 目标坐标为稀疏增量支撑，跳过空 Flow 块，使用已分组的非空层索引，代数成本为 \(O(nE_F+E_R+N)\)，另加完整参数 VJP。索引建立、任意 dense oracle、P 维梯度输出、AD 与模型激活另计。这里没有硬件速度或浮点误差已通过的声明。

本定理解决固定可微分支上的线性响应；动态策略最优性、真实条件 law 校准、神经参数全局最优以及自然数据质量不由这一线性定理自动给出。

## 2. 现有训练入口已核清

main_fc449899_training_interface_v1 固定审计 main 的 fc44989916a2832869db235845924ad403825b2d。26 件源码/报告正文读取与 40 份原 Git 返回保留在包内。

实际训练更新了输入投影、HCSN 主体和 decoder；带 context 的实验另更新 context head。当前任务混合为 64 图像加 64 语音样本，外层经验概率固定为 1/128，rate 固定为零。故该入口只传播 value cotangent 合法，不能把未学习的经验权重误报为缺失 law 导数。

底层隐式算子已经具有 value、logits、rate 的一阶导数。令
\[
S=\sqrt{1+\operatorname{Var}_p(y)/h},\quad
q_i=p_i[1-\beta(y_i-m)/S],\quad
\psi_i=y_i-\beta(y_i-m)^2/(2S),\quad D=H'(U),
\]
则已有局部接口对应
\[
\partial_{y_i}U=q_i/D,\quad
\partial_{\ell_i}U=p_i(\psi_i-\mathbb E_p\psi)/D,\quad
\partial_rU=h/D.
\]
现有 HCSN 时间递推尚未构成每个决策节点都有 NDU backup 的控制图。后续需要请求内部条件生成 law、共享参数的完整图 VJP、实际成本项、Stop/Reset 以及数值误差传递。固定模型下改变 128 个任务权重，只是任务重加权，不等于学习条件生成分布。

原实际结果不删减：共同 beta=0.1 的测试 NDU 下，原始 NDU 臂 -0.2771299194832766，原始 mean 对照 -0.27712947687622347；context NDU 臂 -0.2780505511791248，context mean 对照 -0.278047655408285。因此这些 NDU 臂没有优于其对应 mean 对照。原始语音臂由初始 MSE 约 0.00023034 升到约 0.00075221；context 语音臂由约 0.01693990 降到约 0.00111995，但两类最终误差仍高于静音基线约 0.00016266。这里引用固定旧运行，不是本次离线阶段的新训练结果。

现有计量记录算力工作，但 rate=0 和常数偏移并未把完整执行成本从 NDU 中扣除。不能用计量字段存在代替目标函数包含成本。

## 3. HIA 的实际作用与接入缺口

hia_capability_audit_v1 固定读取：
- Hepta 809f3523b585a33f2229db941de052cce9b35be8；
- hepta-runtime 41091c355af0eb91dc3d9eff1bc72ef3944e4ac2。

当前 Core 有原生整数、布尔与字节控制流，存在真实机器码和执行生命周期。封闭 binary64 SSE2 profile 实现 add64/mul64；专用 GEMM 为 2×128×N、1≤N≤512 的固定形状；另有整数 Core 实现的有限 binary64 add/sub/mul/div/compare。它们提供可建设的基础，但不等于通用浮点 tensor、GPU、自动微分或完整 NDU 算子已经接入。

审阅的 MCP service_compile 不转发 binary64_sse2 参数，hia_emit 的封闭 schema 也无此字段；Python 构建接口具有该 profile，不能据此声称当前部署 MCP 已支持。现有 Rust NDU adapter 是 Q32 的 instant+discount×continuation 及有限候选选择，不是本研究的隐式 H 逆、log-cosh、概率 active-set 与完整伴随。

应优先完成经当前公开 ABI 可实际编译、执行并复核的算子集合，再接其梯度、outward 数值边界和模型工作负载。当前具体源码审计没有证明通用 sqrt/log/exp/tanh/log-cosh、概率 law cotangent、循环伴随或 GPU kernel 具备完整原生资格。

旧 runtime management 诊断出现一个 39 位提交字符串，本包另附 erratum。正确的 40 位当前审计身份已确认；旧六源与该提交的完整等同性仍为 null。旧报告原文与历史 unknown 状态没有被勘误覆盖。

## 4. 仓库与交付范围

本包的父研究提交 f2e1a33219bde7a7f3c988ddbda7807435cea2ea 已将 canonical 三套方案中缺失的 94 个原源码 blob 恢复到其标准路径；对研究分支的 37 个完整 direct tree 复核得到 227/227 路径、mode、blob 均与固定来源一致。这是研究分支源码路径闭合，不是 main 合并或 owner 实验通过。

前一 9cdbdf556473335befb5fcc22bd21ebf1551769b 仅保存 CP53 的已上传部分与完整待发布清单。工作区离线时，完整 CP53 的其余本地文件未取到；本包没有把这项部分保全改写为完整发布。将来恢复后须在届时当前研究分支 head 上重建组树计划，不使用陈旧父提交。

本次组装时另观察到 main 已从 fc449 新增三个线性提交，到 ecbec8d2b56780f706d6e0d5b44fc528086f6700，新增六件 law-constrained training 文稿与 peer。它们的增量审计另行追加；本包的训练代码审计仍明确固定在 fc449，不借用“最新”一词扩大读取范围。

本包中的 agent 原报告若写“Git mutation 为零”，所指为其先前的只读审计阶段。其后得到授权的 immutable blob 保全、root 组树提交与 ref 更新是独立交付阶段；原封套和保全索引同时保留。

## 5. 尚待闭合的实际依赖

- 执行环境目前离线，HeptaRuntime 通道曾返回 tunnel_client_not_connected；最新读取尝试仍未取得所需余下字节。GitHub 读写通道可用。
- stable-law cotangent 检查器已有成功 job 与已读取 RESULT/RECEIPT，但 3,413,684 B 原件归档仍只保全前 589,824 B；完整 ZIP、内部原件及 root actual 准入尚未闭合。不得重跑来替换未取回的旧原件。
- canonical owner v1r1 源码修订已有独立 delta peer，但新 owner 未执行；saved-reader 的 COS-B01 deadline 重入错误仍为 HOLD，修订后的完整源码/peer/实际验证尚未完成。
- 循环伴随 exact checker、矩阵无关参考实现和动态控制契约需要完成各自源码审阅及实际验证；论文证明不代替程序运行。
- 全模态对齐数据、真实条件 law、语义质量与完整资源成本、强基线及跨 seed 效果仍需真实实验闭合。

本包提供可复核的研究推进与代码接入事实。没有启动小时续研任务，没有把无人值守长实验算作持续研究，也没有把尚未运行的程序标为通过。

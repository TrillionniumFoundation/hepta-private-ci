# 自然四模态三臂：源码审计与初始 phase 接线

**本目录是执行前候选；尚未运行成本试跑、自然样本训练或评价。** 旧的四份未发布计划在本地环境复位后丢失；这里根据已经审阅的定义、重新取得的精确上游源码和当前四个已发布模块重建，采用新文件身份，不声称恢复旧字节。

## 1. 已经存在的实物与精确复用点

已完成的 E64 bank 包含 16 个真实上下文、各 8 个训练与评价上下文，四模态各 768 维的冻结编码向量。公开的 [E64 汇总](../ndu_natural_p16_20261223/e64_verification/evidence/first_run/EXECUTION_SUMMARY.json) 与独立审阅回执说明了原件身份和格式范围；它们不证明下游生成质量。本地复位未删除原 owned host 的 bank。最新单个 BANK_MANIFEST 的存在与 SHA 观察，只支持该清单当前仍在；运行前仍须全 295 文件的只读身份核验和私有持久原件安排。

真实 codec、生成头、策略和反馈动态均来自 [typed_v2 原源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0da0c244afc878464e9e68d2667eeb763213cf32/experiments/multimodal_output_portfolio/control/continuation_20261217/neural_media_worker_typed_v2)。本次不改这些原源：

| 原模块 | 实际可复用内容 | 本轮补充 |
|---|---|---|
| neural_media_model.py | 四个 typed adapter、16 维状态、四个真实输出头、5 动作策略、读取实际反馈的 advance、连续联合 surrogate | 用显式完整参数枚举替换只更新原 weights 的 propose；仅在 initial 后接 phase |
| neural_media_codecs.py | 文本字节/EOS、32×32 PNG、16000 PCM WAV、4 帧 32×32 AVI；固定解码、反馈、质量和费用 | 每个原始 payload 在解码前写入私有输出 |
| neural_media_tree.py | 每上下文 76 次实际生成、9 个策略节点、73 个终叶，1024 整数质量；目标只在生成后交给 evaluator | 保存全部原字节和叶记录，保留严格区间输入/输出 |
| empirical_entropic_interval.py | 原 192 位区间核心，固定有限分布的 entropic CE | 字节固定复用，保持原接受阈值 |
| neural_media_worker.py | 固定样本顺序/划分和受限原件读取工具 | 不调用会提前读取全分区目标的旧 load_bank；新 Bank 先筛 split |

完整路径、Git commit、Git blob、SHA256 见 [UPSTREAM_SOURCES.json](UPSTREAM_SOURCES.json)。这一步既有真正的四类可序列化输出，也仍是低分辨率小样本生成实验；没有加载基础 encoder、没有 encoder 权重训练或自然语言大模型扩展声明。

## 2. 三臂只改变 initial 路径

原网络先计算
\[
h_0=\operatorname{concat}_{m=1}^4\bigl(\tanh(W_m e_m+b_m)\,\mathrm{mask}_m\bigr)\in[-1,1]^{16}.
\]

plain 直接把它交给原策略/生成头。其余两臂使用
\[
s_0=-0.2+0.1\,\operatorname{reshape}(h_0),\qquad
\widetilde h_0=(s_K+0.2)/0.1,\quad K=4,
\]
其中两层各四个二维 cell、macro dt=0.1、每步两段 RK4，严格沿用主线 PhaseNetwork 的层序 sample-and-hold 语义。初态在 [-0.3,-0.1]；后续轨迹由已固定的物理/风险通道与合法 body 参数决定，不承诺始终停留初态范围。

phase_fixed 的 24 个 body 参数保持固定，但对输入的 VJP 继续传回 typed adapter。phase_trainable 额外更新 bias_0[4]、U_1[4,4]、bias_1[4]；U_0 固定为零。仍由原 advance 处理实际已解码反馈；没有替换成新控制器，也没有把 phase 重复塞入每个反馈步。

| 臂 | 存储参数 | 活跃梯度参数 | 初始 phase |
|---|---:|---:|---|
| plain | 827123 | 827123 | 无 |
| phase_fixed | 827147 | 827123 | 固定 K=4，body 固定 |
| phase_trainable | 827147 | 827147 | 固定 K=4，body 活跃 |

原 base 先按 seed=3126701 初始化，之后才挂 phase。固定与可训 phase 的完整初始 base/body 参数字节逐一相等；plain 的 base 前缀也相等，但 plain 和 phase 的初始输出 law 不被假定相同。三臂各自保留初始与最终评价以分离初始状态变化和训练变化。

engine 是被共享并按只读方式使用的 Python 对象，**对象本身可变**；每次物理调用通过 live signature 拒绝配置变异。clone 重新建参数容器并显式复制全部参数，不 deepcopy engine。Torch F32 参数/隐状态跨到 NumPy F64 的物理 forward/VJP，再经有限性检查返回 F32；这里是通常数值 AD 的一阶链式导数，不是 IEEE 舍入、整数策略或 codec 的导数。fixed-H 连续 profile 不包含 reset/age renewal，也不保证训练后仍保留 Hopf/振荡结构。

## 3. 全局目标与原有 surrogate 的明确边界

实际序列化路径的四项质量为 \(q_m\)，原终端联合质量及回报为
\[
G=(\operatorname{mean}_m q_m+\min_m q_m)/2,\qquad
R=G-c_d,\quad c_d\in\{10/64,15/64,19/64\}.
\]
在固定 8 上下文和每上下文 1024 整数质量上计算
\[
\mathrm{CE}=-\log\mathbb E[\exp(-R)].
\]
这是 \(\eta=1\) 的 entropic NDU 特例；73 叶全部枚举，不做路径 Monte Carlo。

梯度仍来自原 soft_partition 的连续软策略/软反馈/软质量 surrogate。候选生成后，必须重新执行真实输出头、codec 和原整数策略，再以原严格区间 gate 接受：new CE 下界减 old CE 上界大于 \(2^{-32}\)。这允许 surrogate 有偏差但不把它称作实际序列化 NDU 的精确梯度；四轮中的拒绝、零接受以及负评价都原样保留。

单次更新把所有活跃块纳入同一个全局范数，步长 \(1/(8\max(1,\|g\|))\)。原参数投影到 [-4,4]；phase U_1 到 [-1,1]，两个 bias 到 [-4,4]。在投影前检查新值有限，避免 clamp 掩盖溢出。固定 phase 的 body 梯度记为“未请求”，不是伪造为零；输入 VJP 仍执行。

## 4. 实际执行与完整保留

每臂固定 4 次全训练批候选更新。5 个训练实际批次是初始一次和四个候选；四轮完成后才允许首次打开 eval 目标，再执行初始/最终两个评价批次。每臂总计 56 树、4256 个原始 payload、504 次策略调用、4088 个叶评分、4 份完整活跃梯度和 5 份完整 checkpoint。全部候选 checkpoint 包括被拒绝的候选。字节相同的媒体允许 content-addressed 去重，但不省去头计算、序列化、解码或叶评分。

原件、完整 stdout/stderr、失败前缀和每次区间输入/输出保存在新建私有宿主任务目录。若 hard kill 在写文件中间发生，收件程序还需遍历实际目录；完成文件 manifest 不能冒充所有中断文件的清单。超资源/时间/输出上限是失败，不能静默删掉结果以伪装成功。

[run_worker.py](run_worker.py) 的 pilot 分支只加载 train8，做一次完整 soft forward/VJP、完整梯度保存、clone/checkpoint 往返和一次 8 上下文实际树批次。它不调用 update、不读取 eval 媒体或 embedding、不算 target-informed oracle。阶段资源只是候选，尚未测得实际时间或 RSS。详见 [PILOT_PROTOCOL_DRAFT.json](PILOT_PROTOCOL_DRAFT.json)。

## 5. 固定预算与真实成本

三臂保持同样数据、轮次、两次输出 refinement 预算；这不等于相同计算预算。原 fee 没有为额外 phase 工作收费。每次 initial phase 的固定额外工作为 256 cell RHS、288 scalar channel evaluations、64 RK4 cell substeps、80 affine MAC；原完整树的 dense affine MAC 是 14562270，且遗漏非线性、codec、区间、I/O 等开销。报告同时列 wall/CPU/RSS、实调用计数与原件体积，不能凭 MAC 宣称全部成本相同。

若另行指定每上下文确定费用 c，有代数恒等式 CE(R-c)=CE(R)-c；本轮不从评价收益选择 c，也不据原 fee 下的结果宣称全成本最优。含全原字节的每臂保守归档上界为 97073484 B，低于 96 MiB；三臂合计上界 291220452 B。具体分项见 [STATIC_RESOURCE_ESTIMATE.json](STATIC_RESOURCE_ESTIMATE.json)。1 GiB 私有可用空间检查是当时观察，不是空间预留。

## 6. 冻结前的真实剩余项

候选已做文本/AST 审查及标准库控制流、失败前缀、源码门槛 mock 检查；这些检查没有导入 Torch 或打开自然样本，不能充当数值资格。Torch 初态边界的真实执行资格、当前环境完整身份、当前 295 文件 bank 身份及持久保留、train-only 成本试跑都必须单独闭合。优先使用具备实际合格依赖和私有数据合同的 Colab/Kaggle；已有 NumPy 作业不能推出 Torch 可用。既有 owned host 已实际执行 E64 的 Torch，但仍须验证新依赖闭包和资源，不把旧成功直接当新 worker 的执行资格。原 v6 的 SciPy wheel 缓存存在也不等于该环境已安装或导入 SciPy；等待本轮实际资格回执绑定四包真实版本。

三臂请求在首次正式 eval 前一并冻结。主比较为最终 phase_trainable 减 phase_fixed 的 held-out 序列化 CE；对 plain 和各自初始状态的比较均同时保留。8 个固定 eval 上下文不支持总体 CI、全局最优或基础四模态大模型收益声明。最后的 target-informed fixed-generator oracle 只是原有诊断，不部署、不参与训练选点。

媒体、embedding、权重和逐上下文结果的公开权限仍未获准；本目录只提供通用源、协议、身份摘要与随后单独审阅的聚合结果。原 private bank 留在已授权私有宿主，不通过公开仓库变相披露。

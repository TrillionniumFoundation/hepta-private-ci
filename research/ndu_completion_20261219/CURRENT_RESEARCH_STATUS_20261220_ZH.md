# Encoder、联合生成过程与全局 NDU：当前研究状态

本轮起始标识2026-12-20；本次更新2026-12-21，America/New_York。原始文件名及执行记录保留UTC日期。最新已发布科学记录截至 `c37101407e0c298bbbba8fed5abe74510eb90489`，每个实验分别绑定自己的源码、参数、数据、退出和费用口径。

完整问题定义、理论、实验、仓库审阅及原件边界见[统一审阅报告](OUTPUT_PORTFOLIO_AUDIT_ZH.md)。此前详细阶段记录保留在[更新前固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c37101407e0c298bbbba8fed5abe74510eb90489/research/ndu_completion_20261219/CURRENT_RESEARCH_STATUS_20261220_ZH.md)，其中“当时尚未”不代表当前仍未完成。

## 1. 原目标和当前判断

方向在明确的受控生成模型下可行：encoder产生初始信息，控制器管理同一请求的联合生成轨迹，选择模态推进、精修、反馈和STOP；全局NDU评价联合载荷与全部费用。Merton提供动态控制的组织方式，不能直接把金融资产权重套到GPU时间或模态token份额上。原仿射NDU、entropic CE/OCE与一般递归偏好是不同目标，需显式定义。

目前已完成有限图文模型中的训练、控制、反馈、预算和原生路径验证。真实8B骨干、自然音频/图像codec、视频、一般递归训练和生产七owner闭环仍有实际缺口，不能把有限模型最优性或小矩阵兼容性升级为全模态大模型完成。

## 2. 联合与选中轨迹训练：负结果完整保留

先前12组完整树训练完成7,200更新。后继9组选中路径训练完成5,400更新、691,200随机轨迹，Torch资格4,191项通过；完整18张量Adam时钟不等于所有数组改变，2207_path_zero的四个image_refiner张量保持初值。9组正式作业和保存审计均实际退出0。[训练结果](selected_trajectory_training_results_20261221/RESULTS_ZH.md)

359开发输入已复用，新增54批概率律、3,231实际路径；三种selected方法相对旧joint的随机/greedy期望均负，全部216配对与2,160类别比较保留。actual为一次固定采样，不替代期望。[完整评价](selected_trajectory_evaluation_results_20261221/RESULTS_ZH.md)、[90,008项保存检查](selected_trajectory_saved_audit_results_20261221/REPORT_ZH.md)

| 新方法减旧joint，pooled ΔJ | stochastic期望 | greedy期望 | actual样本 |
|---|---:|---:|---:|
| path_zero | -0.002593570572 | -0.002376857010 | -0.002246742458 |
| path_loo | -0.003445132390 | -0.003393278400 | +0.001898587254 |
| event_bound_loo | -0.003469175674 | -0.002900199658 | -0.000711405242 |

先前joint相对generator_only的随机增量+0.000191102176，greedy增量−0.000092659739；并未因新训练而消失。旧冻结confidence在另一批3,823外部输入上曾有平均净值正增益，但这些数据已经使用、权重也不同。[旧联合评价](joint_low_cost_evaluation_results_20261221/RESULTS_ZH.md)、[外部输入结果](low_cost_control_20261220/external_writers_results_20261220/RESULTS_ZH.md)

## 3. 共享完整图训练：反向更快，前向更慢

另6组dense/shared完整图配对完成3,600更新，同初值/批次、AB/BA/AB顺序、不读validation/test。三对最终训练J在保存精度相等，最大参数差4.7184e−15，第一处字节差均在step1。shared整fit分别17.02/17.16/17.25秒、dense19.26/18.77/18.75秒；shared前向三对均更慢，反向均更快。3对共享主机结果不是普适或显著性结论。[全部配对](factorized_exact_paired_training_results_20261221/RESULTS_ZH.md)

全部训练/诊断forward为97,342,186,752 MAC，backward未知。127文件885,215,722字节原轨迹在ROG；元数据归档不包括全部raw。保存摘要检查不重新运行模型，也不把两实现各自演化点的梯度比较写成同一点的一般证明。

## 4. 理论：完整score、共享前缀和递归责任

原完整轨迹TV/greedy差界和pathwise+score推导已完成。新增共享随机前缀资格唯一执行145案例、1,849原子、4,018 Fraction检查，实际outer与child退出0。单请求Monte Carlo副本须保留一次共享前缀score，对整个score直接LOO会偏；实际多分支联合部署又必须使用联合回报和全分支成本。[推导](shared_stochastic_prefix_20261221/THEORY_ZH.md)、[完整结果](shared_stochastic_prefix_results_20261221/RESULTS_ZH.md)

非线性递归值的敏感性不自动等于物理路径到达概率，近似critic/伴随及其偏差仍需完整合同。portfolio-risk的CE/OCE是显式风险偏好扩展；新增分层六fit在三个seed的CE5均低于IID，均值差−0.004228923。该分支仍枚举320叶，不与selected实现拼成一次完成实验。[风险增量审阅](portfolio_risk_dae_increment_review_20261221/REVIEW_ZH.md)

Merton时间分配公式要求同一物理时间和合法共同滤过。不同异步时钟作用于同一Brownian样本，不能自动写成相关√a创新；此限制和反例在早期理论已有，本次报告补清适用条件。[时钟与资源分配](conditional_bridge_20261219/MERTON_RESOURCE_ALLOCATION_ZH.md)

## 5. HIA：融合核和75-worker完整路径已执行

旧18 actor、标量F64及96字段融合资格各自绑定旧权重；raw96保存审核通过4,305,026项检查。后继完整路径先有限资格、后唯一75-worker正式执行，286,725正式路径+2,400暖机、578,250记录行，全部退出0。四动态配置正式路线相同：STOP35340、T21905、TI100、I/IT0。79,350原生调用均为严格整数，没有自然fallback。[融合审核](low_cost_control_20261220/raw_f64_actor_saved_audit_results_20261221/RESULTS_ZH.md)

| 配置 | 平均完整记录窗口wall μs | 正式Linear MAC |
|---|---:|---:|
| static T | 96.269000 | 515,646,240 |
| legacy F64 softmax | 126.379707 | 425,903,840 |
| direct F64 logits | 119.734524 | 425,903,840 |
| guarded NumPy | 155.289316 | 425,903,840 |
| guarded fused HIA | 139.569241 | 425,903,840 |

HIA比同策略guarded NumPy快10.1231%，但比direct F64慢16.5656%、比static慢44.9784%。全部15组、75worker、20有向比较公开；窗口含状态与完整记录，生成器仍为NumPy F64。早期48-worker时间负结果继续保留，不能跨不同窗口计算加速。[完整结果](low_cost_control_20261220/raw_f64_wholepath_results_20261221/RESULTS_ZH.md)

完整878文件431,958,234字节原件留在ROG，根侧独立核51项元数据、分层清单和75/15聚合，没有重新解码全部raw trace。新模型或新训练权重不自动继承旧profile资格。

## 6. 自然模型与云资源

Omni-Diffusion固定HF版本2233ee1含1,260个BF16 tensor、8,037,762,367元素，四分片payload16,075,524,734字节。已取得10小资产与4头部，未下载完整权重或校验4完整分片SHA。音频相关921键为917个encoder和4个projection。[头部与资产](omni_checkpoint_assets_results_20261221/RESULTS_ZH.md)

两次固定NF4源码执行：32MiB单文件合同下安装失败、probe未启动；正式申请128MiB合同后Tesla T4小矩阵兼容性成功。NF4对反量化参考按预设容差通过，对原权重误差0.1385088保留；不代表8B加载或真实生成。音频frontend、真实依赖ABI、1260-key meta和严格流式加载正在准备，音频/图像输出codec及视频能力另有缺口。[NF4原始结果](omni_nf4_compatibility_results_20261221/RESULTS_ZH.md)、[音频修复合同](omni_local_audio_compatibility_v2_20261221/PROTOCOL_ZH.md)

新作业科学进程已停止，正常release退出2；后继唯一成功只读观察在12:23 America/New_York未找到原endpoint，原bound记录保持。不能宣布release历史成功；旧v4未知历史也没有由新作业覆盖。[端点观察](omni_nf4_endpoint_observation_results_20261221/RESULTS_ZH.md)

## 7. 仓库、主线与门禁

全树14,307路径/6,918 Rust的盘点固定于dd25。main另补审6007681的6commit/10patch，其中没有补齐NDU训练或七owner真实输入；旧全树计数不能标成6007新计数。[全树审计](repository_review_20261220/AUDIT_ZH.md)、[main增量](main_6007681_delta_observation_20261221.json)

固定2bc的原四项回归、infer-core默认125通过/1原ignored、agentd补齐既有codex前置程序后332通过/6原ignored、Bazel锁检查实际通过。首次缺前置程序、TIMEOUT/OOM等历史保留。固定BASE a7c6/HEAD6bbb的原blob-size脚本完整2,607文件、65.942611秒、exit0；初次600秒超时保留，中间只补187个缺失blob。这些结果均非最新head/main required checks。[固定原生门禁](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7662afd25e3a06f73333d2401dac1418cc4827af/research/ndu_completion_20261219/native_final_gates_20261221)、[完整大小门禁](blob_size_gate_results_20261221/README_ZH.md)

PR #8660保持研究整合入口，当前尚未把这一事实表述为main已合并。完整理论、实验、资格和结果各自使用固定版本链接，避免研究分支移动后把旧验证继承给新源码。

## 8. 下一项实际完成标准

| 工作 | 已完成及当前缺口 | 完成判断 |
|---|---|---|
| 自然联合状态 | 有限encoder/反馈/预算理论完成；Omni源与头部已审，真实hidden/cache/动作合同尚未执行 | 同一真实任务的输入、载荷、时钟、费用和版本逐事件对应 |
| 模型接入 | T4小矩阵NF4成功；完整分片SHA、实际音频frontend与全部参数落位尚待执行 | 全键严格加载、真实多模态生成及可完成STOP，费用和输出均可查 |
| 训练和NDU | 12完整树、9selected、6配对fit分别完成，selected期望低于旧joint；一般递归伴随与近似偏差未闭合 | 固定同一目标和合法核，正确梯度、真实成本及独立任务收益 |
| HIA与实际费用 | 融合路径比guarded NumPy快10.1231%，比direct F64/static仍慢；生成器仍NumPy | 对剩余开销与原生算子逐项计量，同任务同窗口取得实际收益 |
| 独立评价 | 外部3823和开发359都已复用，无自然四模态泛化结论 | 固定新任务单位、全部正负结果、质量与完整成本联合报告 |
| 产品与主线 | 固定2bc门禁通过、6007增量静态审阅；七owner完整业务及main required checks未闭合 | 相同候选/预算/来源贯穿真实调用、持久完成与恢复 |
| 云历史 | 新科学已停止、当前原endpoint缺席；bound管理记录及旧v4历史效果/释放未恢复 | 按原身份权威记录闭合，不以新成功覆盖旧未知 |

更多有限检查不能代替自然媒体输出，模型加载也不能代替正确控制目标。已完成结果、负结果、原件缺件和未闭合目标分别保留。计算资源继续优先HeptaRuntime Colab/Kaggle，未新增定时续研任务。

## 9. 保存和恢复

完整原件按每次实际执行分包：共享前缀全资格已存Library；NF4两次运行和checkpoint/端点元数据已存Library；selected训练、配对训练和whole-path的体量较大原轨迹保留ROG，对应Library小包准确标为元数据/检查点或资格范围。报告第九节给出各包成员与字节边界。没有从小包推断已包含所有权重、wheel、runtime或全部raw。

# 远端增量、已有研究与真实语言数据审计

审计日期：2026-12-22（America/New_York）。本文件是本轮共享场泛化研究的来源审计；只读取远端 Git 引用、相关源码/结果、官方数据集元信息及现有缓存清单，没有运行模型、训练、下载语料正文、打开数据行/目标标签或推送 Git。本文只对列明的仓库、引用及目录负责，不把关键词搜索无结果解释成“全组织不存在”。

## 一、可用连接与固定版本

GitHub connector 的 fetch、fetch_file、search 和 compare 接口可用，已实际读取私有仓库。HeptaRuntime 的受控 ROG 主机可进行有界只读元数据检查，模型及 WikiText2 缓存确实存在。没有因初始工具集展示不全而判定仓库不可访问。

| 对象 | 实际读取的提交 | 增量结论 |
|---|---|---|
| hepta-private-ci / research/pft-dual-risk-20261221-95e8 | b4289a7a16c664519d00f005fd2f8836020f1f94 | 与上一轮记录相同；本轮不重跑其已完成实验 |
| hepta-private-ci / main | f3f73e2a24371ddea2d72e50733649bb4c50d298 | 已有新的 WSP 共享头、强 BP 对照、持久 owner 与 NDU 实现 |
| hepta-papers / journal/jmlr | 8ff027649cbb557a27554eb40de5450cd34a3087 | 相对 90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb 新增一提交，变更位于 Neural_Expectation_Operator_measure_learning，papers/LLM_theory 未变 |
| hepta-papers / main | 05bd4ed6914c89140d718297c8cd4e6280578aa6 | 与 journal 分开记录，不能混同分支内容 |

上述引用是读取时的固定快照，不承诺其他并行作者之后没有提交。源码链接均绑定完整 SHA。[R1][R2][R3][R4]

### 目录覆盖与 AGENTS

本地从 pft-work 执行 rg --files -g AGENTS.md，只发现根 AGENTS.md，已读取。远端同一研究 SHA 的 research 目录和 research/pft_boundary_solver_20261214 完整目录清单均没有额外 AGENTS.md。continuation_20261222 是本轮新目录，在此前远端目录清单中不存在。另读取 continuation_20261217、20261219、20261220、20261221 的递归 Git tree，分别有 685、717、1569、1002 个条目，返回 truncated=false，路径中未出现 AGENTS.md。此处是完整目录元数据核对，不代表这些条目的每一份正文都已审阅。

本轮仅新增研究审计 Markdown；没有修改 Rust、Python 数学实现、配置或现有冻结结果。Library 技能明确既有 Git 项目文件留在原仓库，不另复制到 Library。

## 二、必须接续的已有结果

### 2.1 共享核完整交叉熵理论已经存在

研究分支的 shared_kernel_field_v2 已经给出共享矩阵 RKHS 场、完整词表交叉熵、正定/退化 Gram 的区别、唯一最小能量解、耦合 KKT、完整 Fenchel gap、未观测表示的 NLL/KL/TV 扰动界、有限特征共享充分量和近似 Gram 的对偶误差。它还把明确指定的无噪声二次控制问题化为静态边界优化，并给出固定扩散、Brownian 滤过和期望终端约束下的条件 FBSDE 推导。[S1]

已有实现只检查词表 3–5、至多 4 行的确定性合成 fixture。原执行有 337 项检查，保存解后续独立复算有 713/713 项通过；后者没有重跑求解器、模型或随机 FBSDE。其报告保留了约 1e-15 的浮点负 gap，明确没有把它当作严格向外舍入包围。[S2]

因此，“完整 softmax 共享场”“条件 FBSDE 关系”“跨 cell 耦合”“共享充分量”不能重新宣称为本轮首次成果。本轮应补的是该理论在真实、跨文章、训练/选择/测试分离的数据上的具体模型与质量证据，以及同目标基线和真实通信成本。

### 2.2 平方误差共享读出传输已经完成，8 个候选全部未通过质量准入

main 的 wsp_representation_transport_20261221_a467 使用冻结 E6/H48+bias 表示，只写 196 个 W2/b2 参数；4 个已有 BP teacher × 2 个预设 ridge 系数，共 8 个候选，所有结果保留。训练数据为 177 个已暴露开发 world、76,984 个状态，按 world 等权，world 内状态再等权。[S3][S4]

目标是固定表示上的加权平方 logits 拟合加 ridge，使用 Cholesky、独立线性求解、KKT 及序列化实际头复核。KKT 残差约 1e-16、独立参数差约 1e-13，仍然全部 quality_admission=false，production_adoption=false。新增拟合 CPU 8.08937 秒、wall 17.3419 秒，不含既有 teacher 的 10,000 Adam 步成本；原记录没有把既有 teacher 训练当成免费。

这说明“能精确求解既定凸问题”和“该问题带来预期质量收益”是两项不同结论。重做一次 ridge 传输不能填补本轮的真实语言任务泛化缺口。

### 2.3 真实共享权重实现已有正结果，但新环境尾部风险未闭合

B49 初始共享头可行性结果保留了 10 个精确向内约束违规和 1 个实际动作失配。后续 exact_active_repair 以 49 个真实 F64 参数构造候选，保持 147 个保护 word 和原半径，1977 个约束全部通过；parent/candidate 各执行 1236 次真实头计算，teacher 动作失配为 0/1236。[S5]

这是真实共享权重实现固定 teacher 的正结果。它复用已暴露的 177-world teacher，teacher PMF 通过动作相同继承；没有因此产生新世界质量证据，production_NDU=false。

随后 fresh512 的固定对照中，B49 平均质量与 pooled loss CVaR95 的方向不同：[S6]

| 分组与 law | 相对 parent 的 Δmean | 相对 parent 的 Δpooled loss CVaR95 |
|---|---:|---:|
| all / learned | +0.009016003 | +0.008410957 |
| all / independent | +0.010415864 | +0.007942948 |
| iid / learned | +0.000316018 | +0.001500037 |
| iid / independent | +0.000514405 | +0.001395753 |
| ood / learned | +0.017715988 | +0.015877202 |
| ood / independent | +0.020317323 | +0.015172763 |

六项 pooled loss 尾部指标都恶化。原表的均值 ±1.96SE 是描述性区间，并非同时覆盖保证。这些世界现在已经暴露，后续不能在其上调参后再称盲测。

### 2.4 更强 BP/语法监督对照已存在

wsp_scan_strong300 固定 5 类方法、每类 2 个学习率、各 300 Adam 步，总计 3000 步、40 个 checkpoint。65 个训练例为 one-jump+64 replay；训练 CE 可以极小，但官方联合 dev selector 在各方法族均选择 parent，new=0/2568、old=996/1000。全部成本为 CPU 1192.841637 秒、wall 622.690814 秒。[S7]

另一项 grammar300 加入 2000 个规则生成标签，选中 LR=0.001、step300 后 new=2556/2568、old=952/1000，破坏 44 个 parent 正确旧例，改变 757862 个参数。其新增训练输入有 684 个与历史 new test 重叠；原记录明确暴露历史及非重叠子集范围。CPU 5875.298697 秒、wall 2948.06094 秒。[S8]

WSP 257 坐标 replay 的已有高分不能直接用来宣称普遍优于 BP：监督、语义先验、输入查询、历史暴露和发现成本不相同。本轮同目标 autograd L-BFGS 应共享同一冻结特征、数据、完整 softmax、保护项和正则项，另列 feature 生成与首次依赖成本。

### 2.5 持久 owner 已有实现，不能把新建循环当新闭合

wsp_f32_cost_owner_v6 使用 SQLite 持久事务、intent、quality key 和预算；running/unknown 预留在进程死亡和换 key 后仍保留，完成的精确 key 缓存避免重复 native/quality 调用，boot ID+CLOCK_MONOTONIC 支持持久 deadline。[S9]

r2 记录 12297 次 native invocation，保留整个对象回滚，0 次模型 forward、0 次训练、0 次新质量采用。HIA 执行固定 native page/word 运算，Python 仍负责规划、SQLite、hash、质量和预算。该结果支持单 owner 工程机制，不能推成去中心化训练、全 HIA 求解或语言质量收益。

ROG 原目录为 /home/qian-qi/wsp-hia-integration-20261222-a467/f32-cost-owner-v6-r2/。r1 的 150ms watchdog 实测 151.864706ms；r2 预留清理后为 141.198133ms。失败与改进同时保留。

## 三、NDU 与优化器映射的既有范围

NDU_FBSDE_SPEC 已明确区分推理/环境时间 t 和学习时间 s，要求把 momentum、replay、context、anchor、route 等相关状态纳入 Markov 闭合；有限步 Adam、异步与拓扑跳变不能直接视为扩散过程。[S10]

同一规范要求：低维闭合需要与额外历史/优化器状态的预测能力及条件矩比较；共同噪声 rank1 假设需要联合 bracket/残差证据；gauge 变换须同时运输 optimizer state 与 update rule；参数范数成本是选定正则，不能自动解释成函数距离或物理资源。

COVARIANCE_REGRESSION 的已实现核心是中心化条件矩及 ZΣ=B，只有 Σ=dtI 时才退化成 B/dt。它包括 Cholesky、单位/profile、原坐标/白化坐标和 Q24 转换；数值残差并不建立条件识别、优化器闭合或 FBSDE 的训练有效性。[S11]

utility.ndu/STATUS 的 request-local 只读调用链和确定性候选确实存在，但 learned FBSDE production、独立收敛、writer activation、目标主机 qualification 仍有未完成项。[S12]

本轮新证明可以具体补“同一完整 CE+固定保护 KL+μ 正则目标”的任务级稳定性、残差到参数距离、固定表示与 base-logit 漂移界、实际生成元误差下的控制代价界。当前审计没有发现这些内容已经在所读 NDU 文件中形成同一完整定理；该表述限定于已读文件，不是仓库不存在性证明。

## 四、已有真实 Pythia 语言实验与可复用代码

### 4.1 论文仓库已训练实际 Pythia，不应称此前只有玩具

论文 journal/jmlr 的 fresh_control 对 Pythia14M 的 14,067,712 个变化参数执行过 72 个 T4 rollout，语料为 Alice、Sherlock、Pride，固定独立 token-loss panel 为 512 context。新增独立单位是随机优化器路径，语料是复用的公共 token cohort。完整词表语言损失、真实 gradient/HVP、动态参数更新及成本都有保留。[S13][S14]

scale_control 又在 14M 与 70M 完成 44 个固定 rollout，比较校准 myopic 与 rolling controller；这是四步 tracking+effort 目标研究，不能直接解释成新文章上的普通微调泛化优势。[S15]

evolving_adapter 使用 GPT-2/Pythia70M 冻结特征缓存，联合训练 B,w,v 与 amplitude。其 16 个组常量 logits 修正具有对缓存完整词表损失的精确归约，已做 72 条轨迹与独立重构；它不是每个输出 token 都有独立 rank8+bias 系数的同一模型类。[S16]

### 4.2 私仓 PFT 旧数据主要是 Alice/TinyShakespeare，已明确暴露

matched_readout_training 比较 SVD 与真实 autograd/strong-Wolfe L-BFGS，复用 Alice offset1024 的三项长度 9/17/33 case、16 个保护行和固定 H/P/R，目标为保护子空间内的平方残差。原 README 是登记阶段文档；后来 recovery 结果位于独立目录，不能以旧 README 的“尚未执行”描述当前全局状态。[S17]

functional_kl_actual_v1 的新 32 行转移数据来自 TinyShakespeare，旧 64 行被明确改为开发 KL 校准集，不能再作为独立质量证据。[S18] 后续 local_parameter_field 的 actual_v1/prepare_data.py、dense_actual_v1/dense_data.py 复用多个已暴露 panel，新增 IID64 仍是固定语料位置抽样。[S19][S20]

本轮读取的四个 continuation Git tree 没有 wikitext 路径；默认分支针对 private-ci 与 papers 的 wikitext 搜索无命中。该搜索不覆盖任意分支正文，也可能受搜索索引影响。ROG 的有限源文件扫描达到 300 个文件、3,476,515 字节上限，未在已扫描 Python 文件中发现 wikitext/Salesforce；因此只能说“此次所审的既有实验未发现同一 WikiText2 文章级 rank8+bias+保护 KL+同目标 autograd L-BFGS 设计”，不能声称全仓首次。

### 4.3 可直接借鉴的源码

| 源码 | 可复用部分 | 必须改变/重新冻结的部分 |
|---|---|---|
| dual_risk/fresh64/runtime.py | pinned eager CPU/F32 loader，完整 hidden/logits observation，参数/buffer 身份检查，计数和完整恢复 | 原安装器写 28 个目标词行，不能当成本轮全词表 rank8+bias 安装器 |
| local_parameter_field_v1/theory/dense_actual_v1/dense_observations.py | 每行完整 50304 parent/candidate logits，NLL/KL/风险统计，实际 F32 字节与范围核对 | 原 33 个 disjoint local gate/active cell 结构须替换；共享场一般在旧局部支持外也会变化 |
| papers/LLM_theory/experiments/fresh_control/run_fresh.py | 实际 NeoX 函数化参数、完整词表 loss、gradient/HVP、计时与计数分离 | 原目标是动态控制，数据为既有缓存 cohort，不是本轮文章划分 |
| matched_readout_training/matched_readout.py | 同一输入、同一目标、共享预条件、真实 autograd 与失败保留的比较口径 | 数学目标是平方残差，不能直接代替 CE+保护 KL |

runtime.py Git blob 为 475d48a3ba6964d75b2afd5285fbbc8253df6e93；dense_observations.py blob 为 8dd7fb5c95f7d1e76fdb07079510c5b60a8bdd64。[S21][S22]

原 Pythia embed_out 是 untied、无 bias 的 50304×128 头。若本轮加入 50304 个 bias，必须明确作为新增常数特征/适配模块，不能声称完全保持原始无 bias 头的参数类。若 rank8 的投影固定，仅优化 50304×8 系数和 50304 bias，共 452736 个自由系数；若两个低秩因子都训练，μ 二次正则不能自动使该双线性参数化全局强凸。

## 五、官方 WikiText2 的精确固定数据身份

来源为 Salesforce 官方 Hugging Face 仓库，仅查询元信息。[D1][D2]

- dataset：Salesforce/wikitext
- config：wikitext-2-raw-v1
- immutable revision：b08601e04326c79dfdd32d625aee71d232d685c3
- text feature：string
- 官方元信息 download_size=7747362，dataset_size=13526093
- 原始语料为 Wikipedia Good/Featured 文章；本轮不声称其未被基础模型预训练见过
- 36718/3760/4358 是数据行数，不能用作文章数

| 官方 split | 行数 | 固定路径 | 压缩文件字节 | 官方 LFS SHA-256 |
|---|---:|---|---:|---|
| train | 36718 | wikitext-2-raw-v1/train-00000-of-00001.parquet | 6357543 | e83889baabc497075506f91975be5fac0d45c5290b6b20582c8cd1e853d0c9f7 |
| validation | 3760 | wikitext-2-raw-v1/validation-00000-of-00001.parquet | 657209 | 204929b7ff9d6184953f867dedb860e40aa69c078fc1e54b3baaa8fb28511c4c |
| test | 4358 | wikitext-2-raw-v1/test-00000-of-00001.parquet | 732610 | 5f1bea067869d04849c0f975a2b29c4ff47d867f484f5010ea5e861eab246d91 |

固定下载 URL 的模式为：

    https://huggingface.co/datasets/Salesforce/wikitext/resolve/b08601e04326c79dfdd32d625aee71d232d685c3/wikitext-2-raw-v1/train-00000-of-00001.parquet

validation/test 仅替换对应文件名。此次没有请求这些 Parquet 文件的内容。API 给出的 Git blob ID 分别为 train f0ce4bc13873f9e74671a2fbf874f54f85110fc1、validation 41c5457d2df9e8f98a0629fe0039de49edbba387、test 6ba58cb2514e5816aa401f841c34a0e3a6b727b4；这些是 LFS pointer 的 Git 身份，不能替代上表实际文件 SHA-256。

### 文章切分与选择规则须在读取测试前冻结

官方元信息不能直接给本轮所需的文章边界。因此 train32/protect16/dev16/test32 的单位必须由显式、预先固定的文章解析规则产生，不能把前 32 行改称 32 篇文章。应冻结标题/空行/子标题归并、短文章资格、每篇两个目标位置（63、127；零基）、上下文截断、train 与 protect 的来源/去重、dev 的选择规则、失败不替换规则，以及测试只评估一次的完整流程。

每篇两个 token 不是两个独立文章样本。报告应按文章平均再对文章平均；对 dev/test 的统计推断以文章为单位，不能把 32×2 当作 64 个独立任务。公共 benchmark 的 held-out 仅指未用于本轮拟合/选择，不能声称预训练分布或历史所有研究上的绝对未见。

## 六、已存在的缓存与官方 Pythia pin

### 6.1 ROG 的数据缓存已存在，可复用

只读 stat/list 证明以下路径及三份文件都存在，文件字节与官方元信息相同：

    /home/qian-qi/.cache/huggingface/hub/datasets--Salesforce--wikitext/snapshots/b08601e04326c79dfdd32d625aee71d232d685c3/wikitext-2-raw-v1/

HF snapshot 中三文件是缓存符号链接。此次只读取文件元信息，没有绕过 h_read_multiple_files 的文件类型限制去读取其内容。实际使用可通过已授权正常 dataset loader，并独立核对内容 SHA。

Arrow 缓存也存在：

    /home/qian-qi/.cache/huggingface/datasets/Salesforce___wikitext/wikitext-2-raw-v1/0.0.0/b08601e04326c79dfdd32d625aee71d232d685c3/

| 文件 | 文件字节 |
|---|---:|
| wikitext-train.arrow | 11068328 |
| wikitext-validation.arrow | 1160224 |
| wikitext-test.arrow | 1306200 |
| dataset_info.json | 692 |

唯一读取的缓存内容是 dataset_info.json（SHA-256 47ce56e8a2ca0183a37850cbce75cec29f64a1f61da978386c2a0598da4a6f66），其 split 行数、schema、字节统计与官方 API 相符。没有打开 Arrow 或 Parquet 数据行。既有缓存本身也不能证明这些文章从未被旧研究使用；本轮的可承诺范围是预先冻结的新分析流程。

### 6.2 Pythia14M 官方身份与现有模型目录

官方精确 model revision：[D3][D4]

    EleutherAI/pythia-14m
    cf967c0a9a04383db6f7b1108d86b2962634b4ac

官方 metadata：

| 文件 | 字节 | 内容身份 |
|---|---:|---|
| model.safetensors | 28143920 | LFS SHA-256 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1 |
| config.json | 698 | Git blob d79c7e3f60eb0966575057b690330e3d6d4fcd5c |
| generation_config.json | 111 | Git blob 59134f8bfb20c3e1fcb4365e72d1958a2ee4e3b9 |
| tokenizer.json | 2114042 | Git blob eb39a3d940ed41b696b46287f39ba3b76aad03f6 |
| tokenizer_config.json | 4834 | Git blob f4028db2dc43c02072d73bb93b4cdadf162588a3 |
| special_tokens_map.json | 441 | Git blob 7fb88369a36878182d8a7d1d9249cca0f6093b1a |

ROG 已有模型目录且上述文件名/字节均吻合：

    /home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/model/pythia-14m

旧执行源码曾使用的环境路径：

    /home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python

本次仅核对模型目录元信息，没有读取权重字节，故“文件大小相同”不能代替执行前 checkpoint SHA 验证；环境路径亦需要运行前正常版本预检，不能只凭历史路径判定已兼容。

官方该固定提交的说明指出，2026-02-27 之前此模型地址曾承载 deduplicated Pile 模型，后迁至 pythia-14m-deduped；当前固定 revision 对应标准 Pile 版本。不能只凭未固定 main 或名称相同认定同一模型。[D4]

### 6.3 元数据审计执行记录

| 检查 | HeptaRuntime 主机/任务 | 权威终态 | 内容范围 |
|---|---|---|---|
| 官方 HF 两个固定 revision metadata + 缓存根清单 + 已知模型文件 stat | rog / 1a2a05c1ed3-d253-dd91 | succeeded / exit 0；stdout 3039B、stderr 0、未截断 | 无语料行、无模型张量 |
| 缓存 split 文件 stat + 有界 PFT Python 源文件关键词文件名检查 | rog / 1a2a05efed6-d253-ddeb | succeeded / exit 0；stdout 15977B、stderr 0、未截断 | 最多 300 个 .py、12MB 上限；实际达到 300 文件/3476515B，未覆盖全部任务目录 |
| dataset_info.json | h_read_multiple_files / rog | 完整 692B，truncated=false | schema 与 split 统计，非标签 |

最初一次启动请求的 executable 为相对名 python3，被运行器在 admission 前以“必须为绝对路径”拒绝；随后使用 /usr/bin/python3，同一业务读取身份启动成功。没有发生模型运行、重复训练或未知状态重发。

## 七、本轮具体应补的证据与结论边界

1. **真实跨文章共享场**：同一固定投影与同一组 50304×8+bias 系数服务训练、保护、dev、test 文章；不为每个测试任务重新拟合。
2. **目标一致**：μ、固定保护 KL 方向/权重、任务级平均、初值、精度、停止规则和成本账户写入不可变协议。完整 50304 softmax 不能换成目标词子集后仍称相同目标。
3. **选择独立**：只用 dev 冻结候选选择与并列规则，保留全部候选和失败，再一次性报告 test；以 article 而非 token 构造不确定性。
4. **同目标强基线**：真实 autograd/L-BFGS 与解析梯度/L-BFGS-B使用同一固定特征、保护项、μ 和数据；bias-only 是不同模型类的消融，不能混成纯优化器比较。
5. **真实部署读出**：保留缓存求解值与实际 F32 模型+适配模块的完整 logits、NLL、KL、残差及舍入差。原 backbone 固定的实验不等于全模型训练。
6. **去中心化性能另证**：已有持久 owner 和条件矩核可以复用；多 worker 仍要实际交换共享梯度/充分量，报告通信字节、延迟、陈旧误差、故障恢复和同质量总时间。将中央进程拆成文件或长循环不自动构成高效去中心化训练。
7. **FBSDE 不冒充优化器身份**：本轮 CE+μ 的唯一解来自选定模型类与正则。输入/输出本身未确定 backbone、核、扩散、滤过、代价、控制类或历史权重。合成条件 FBSDE 结果与真实 optimizer 的生成元闭合须继续分开。
8. **科学负结果保留**：已有 B49 平均提高但尾部恶化、全八 ridge 不准入、BP old/new tradeoff 都说明“blocker 闭合”不能预先定义成全为正。新实验可闭合的是一个明确假设的判断，不应承诺有限预算必然获得普适性能优势。

本次审计本身已完成源核对、固定官方数据身份、定位现成缓存、列明已做过的实验，并将尚需本轮新增的真实证据与既有成果分开。没有把源码检查、缓存存在或数学唯一性计作新语言质量结果。

## 来源索引

[R1]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214
[R2]: https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f3f73e2a24371ddea2d72e50733649bb4c50d298
[R3]: https://github.com/TrillionniumFoundation/hepta-papers/tree/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory
[R4]: https://github.com/TrillionniumFoundation/hepta-papers/compare/90d1b6fcc988c905336ac3ea69e6476a4bd4c8bb...8ff027649cbb557a27554eb40de5450cd34a3087
[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/theory/shared_kernel_field_v2/SHARED_KERNEL_FIELD_ZH.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/audit/shared_kernel_field_review_v1/INDEPENDENT_RESULT_REVIEW_ZH.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_representation_transport_20261221_a467/README.zh.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_representation_transport_20261221_a467/FIT_RESULT.json
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_b49_exact_active_repair_20261222_0b80/PUBLIC_SUMMARY.json
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_b49_fresh512_confirmation_20261222_0b80/PRIMARY_18_TABLE.md
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_scan_strong300_20261222_a467/STRONG300_REPORT.zh.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_scan_grammar300_20261222_a467/GRAMMAR300_REPORT.zh.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/research/wsp_f32_cost_owner_v6_20261222_a467/README.zh.md
[S10]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/docs/learning/NDU_FBSDE_SPEC.md
[S11]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/codex-rs/hepta-ndu/COVARIANCE_REGRESSION.md
[S12]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f3f73e2a24371ddea2d72e50733649bb4c50d298/docs/modules/utility.ndu/STATUS.md
[S13]: https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/experiments/fresh_control/README.md
[S14]: https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/experiments/fresh_control/PROTOCOL.json
[S15]: https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/experiments/scale_control/README.md
[S16]: https://github.com/TrillionniumFoundation/hepta-papers/blob/8ff027649cbb557a27554eb40de5450cd34a3087/papers/LLM_theory/experiments/evolving_adapter/README.md
[S17]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261220/matched_readout_training/README_ZH.md
[S18]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261220/functional_kl_actual_v1/README_ZH.md
[S19]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/actual_v1/prepare_data.py
[S20]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/theory/dense_actual_v1/dense_data.py
[S21]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/fresh64/runtime.py
[S22]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b4289a7a16c664519d00f005fd2f8836020f1f94/research/pft_boundary_solver_20261214/continuation_20261221/dual_risk/local_parameter_field_v1/theory/dense_actual_v1/dense_observations.py
[D1]: https://huggingface.co/api/datasets/Salesforce/wikitext/revision/b08601e04326c79dfdd32d625aee71d232d685c3?blobs=true
[D2]: https://huggingface.co/datasets/Salesforce/wikitext/commit/b08601e04326c79dfdd32d625aee71d232d685c3
[D3]: https://huggingface.co/api/models/EleutherAI/pythia-14m/revision/cf967c0a9a04383db6f7b1108d86b2962634b4ac?blobs=true
[D4]: https://huggingface.co/EleutherAI/pythia-14m/commit/cf967c0a9a04383db6f7b1108d86b2962634b4ac


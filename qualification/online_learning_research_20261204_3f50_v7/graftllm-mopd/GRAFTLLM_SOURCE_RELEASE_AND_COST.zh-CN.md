# GraftLLM：固定公开源码、方法覆盖与成本边界

## 结论与阅读范围

GraftLLM 对本项目有用的结构是：把异构教师的行为先转换成**同一个目标模型参数空间内的专用更新**，保存独立增量，再明确选择要使用的增量。它不提供“异构原模型权重无需训练即可无损合并”的证据；本次所读代码也不能据此宣称完整教师生成、训练、压缩和路由已经可复现。

固定公开仓库为 `duguodong7/GraftLLM`，commit `dfb5d4181e8035ba1e210fb4c7327cf41d63ef71`。本次完整读了指定六文件，共 20,603 字节，逐件重算 Git blob、SHA-256、大小；原取得记录仍保留。本次没有扩大成全仓审计，没有导入其 Python、运行 shell、调用模型或安装依赖。

论文主依据是 [ICLR 2026 官方 proceedings PDF](https://proceedings.iclr.cc/paper_files/paper/2026/file/32ebb6b560ee58abbdae834e5f37cb5d-Paper-Conference.pdf)：完整读 §3、§F，另读 B.3 和 §6.3–6.4 的相关段落。固定 [arXiv 2505.18502v3](https://arxiv.org/html/2505.18502v3) 用于交叉辨识版本。两者表格编号不同：本文使用 proceedings 的表 17/18。OpenReview 当前 PDF 请求遇浏览器验证；作者个人站 PDF 是匿名审稿版，均不冒充这次成功取得的正式版本。

## 1. 论文中的流程究竟在哪里消除了异构性

§3 的 delta 是经过 SFT/DPO 后的目标模型与原目标模型之差。因而参数相减发生在共同目标坐标系内。§3.3 先解压，再把 delta 加回相应基底；可学习路由或手工任务映射，通常 top-1。B.3 的显式路由使用五个目标模型的 loss 作监督，并训练约 21M 参数的分类器；隐式融合和保持实验采用任务类型映射。[官方论文 §3、B.3](https://proceedings.iclr.cc/paper_files/paper/2026/file/32ebb6b560ee58abbdae834e5f37cb5d-Paper-Conference.pdf)

由上述定义可直接推得三个实施边界：

1. 源教师可以异构，不代表产生后的 delta 可以不经转换地应用到另一个任意基底。delta 的张量命名、形状和数值意义都依赖它的目标参数空间及确切基底。
2. 保留原基底、按请求只选一个模块，有助于保留“回到原模型”的能力。但“可卸载”不是同时激活所有模块时行为保持的证明，也不是训练数据从所有日志、缓存、其它权重中删除的证明。
3. 若按已知任务手工选模块，评价系统已经提供任务标签。不能把此结果直接替换成未知任务上的自动识别、混合任务分解或任意 SkillPack 组合能力。

这些是从方法定义导出的接口要求，既不否定论文的实验收益，也不替代独立任务评估。

## 2. 六份公开源的实际覆盖

所有链接固定到同一 commit，行号见 `SOURCE_INDEX.json` 的实际全文记录。

| 源文件 | 实际可见行为 | 不能从它单独推出的结论 |
|---|---|---|
| [README.md](https://github.com/duguodong7/GraftLLM/blob/dfb5d4181e8035ba1e210fb4c7327cf41d63ef71/README.md) | 指向 LLaMA-Factory、alignment-handbook，描述 SFT/DPO 训练设置 | 未钉住这些外部依赖的实际版本、配置和全数据；不是一次完整运行回执 |
| [run.sh](https://github.com/duguodong7/GraftLLM/blob/dfb5d4181e8035ba1e210fb4c7327cf41d63ef71/run.sh) | 设置 8 个 CUDA 设备后进入 LLaMA-Factory，后台启动一条中文 SFT 命令 | DPO 命令在注释里；此中文示例不是其它任务的 SFT→DPO→压缩→路由评估端到端入口，也不等待后台训练终态。论文 §F 的中文设置本就省略 DPO，不能把这一点本身称为实现错误 |
| [load_delta.py](https://github.com/duguodong7/GraftLLM/blob/dfb5d4181e8035ba1e210fb4c7327cf41d63ef71/Adaptive-Compression/load_delta.py) | 加载基底与训练后模型，求 attention/MLP 权重差，完整 `torch.svd` 后截断，保存 `.base/.U/.S/.V` | 不包含所述 embedding/head 剪枝，不包含当前函数内的混合位宽 GPTQ，不包含 router；不是所有模块统一的完整 SkillPack 导出器 |
| [test_svd.py](https://github.com/duguodong7/GraftLLM/blob/dfb5d4181e8035ba1e210fb4c7327cf41d63ef71/Adaptive-Compression/test_svd.py) | 基本重复模型加载/分解函数；main 覆写 CLI 路径后载入、保存模型 | 文件名不是测试资格；main 没有断言，不是 unit test 或原模型保持的证据 |
| [gptq.py](https://github.com/duguodong7/GraftLLM/blob/dfb5d4181e8035ba1e210fb4c7327cf41d63ef71/Adaptive-Compression/gptq.py) | 对带 U/V 的 layer 收集二阶输入统计，阻尼、Cholesky、逆矩阵、再分解，逐列量化与误差传播 | 不是教师数据生成、SFT/DPO 或完整压缩调度器；外部 `quant`、`utils` 和自定义 layer 未在六文件中完成审计 |
| [run_svd.sh](https://github.com/duguodong7/GraftLLM/blob/dfb5d4181e8035ba1e210fb4c7327cf41d63ef71/Adaptive-Compression/run_svd.sh) | 指定本机模型路径，实际启用 `load_delta.py --use_svd` | merge 调用被注释；本脚本没有调用 GPTQ、router 或终端任务评估 |

### 2.1 分解入口的数值与存储事实

`load_model` 的两个模型以 bfloat16 加载；代码先相减，随后才在 `decomposition` 中转 float32。不能把此路径描述成从原高精度 checkpoint 直接获得精确实数 delta。`decomposition` 先调用 `torch.svd`，再切前若干列，因此这里没有“只计算 r 阶分解”的实现证据。

`dim_attn` 先赋给局部 `dim`，随后所有匹配权重都被分支重设：MLP 为 1400，其余为 1000。CLI 的 `--dim` 在这条实际路径中不起所声称的可调秩作用。若某矩阵较小，切片本身会保留其实际可用列数，不能据此声称始终恰好返回 1000/1400 列。

序列化还保存每个选中矩阵的 `.base`，不是只保存低秩增量。对一个 m×n 矩阵，单这一组键对应的逻辑元素数包含 mn 个 base 元素及约 r(m+n+1) 个因子元素，尚未算 dtype、其它模块或容器开销。这个文件不能直接拿论文“压缩模块相对原参数”的百分比做实际磁盘大小声明。

### 2.2 `--merge` 不能单独充当已验证的解码闭环

`load_delta` 的实际动作是 `model.load_state_dict(delta, strict=False)`；它既不做 `U diag(S) Vᵀ`，也不在函数内把结果加到 `.weight`，没有检查返回的 missing/unexpected keys。

这给出一个明确而有条件的兼容边界：**如果目的模型仍是只暴露普通 `.weight` 键的未改装模块，上述 `.base/.U/.S/.V` 文件并不会由这两行代码自动变成原权重更新**。若仓库另有替换过的 Transformers 层或不同格式的 `compressed_delta_path`，它可能补足这个步骤；本次六源并未读到这部分，必须标为尚未验证，不能断言全仓没有实现，更不能把静态疑点写成实际运行失败。

## 3. 成本必须按阶段核算

官方 §F 报告：隐式数据 158,667 条（94,539 SFT、64,128 DPO）；显式设置为 8×A800、约 9 小时；表 18 列 GraftLLM 为 132 GPU h＋8 min、压缩 163 min、推理 1.03×。§F.3 明说量化用 C4 校准，所列模块压缩时间省略数分钟剪枝/SVD。这些是各自实验口径，不能相互换算为统一总成本，更不是 Hepta 实测。[官方论文 §F](https://proceedings.iclr.cc/paper_files/paper/2026/file/32ebb6b560ee58abbdae834e5f37cb5d-Paper-Conference.pdf)

对本项目可实施的成本账应至少有以下独立项。这个分解是本次审计建议，不是作者已经完整提供的总账：

| 阶段 | 应计入的实际工作 |
|---|---|
| 数据构造 | 源教师各次生成、不同随机种子的候选数、外部 reward model 或规则执行、筛选、失败/重试 |
| 目标模型训练 | 各专用目标的 SFT、DPO；checkpoint 选择和验证；所依赖的原模型预训练是另一个既有成本 |
| 压缩 | 两模型加载、差分、分解、剪枝、校准数据读取与 forward、二阶矩阵、量化、质量搜索 |
| 路由准备 | 特征计算、五个目标模型的 loss 标签、分类器训练与验证；手工任务路由则计入任务标签来源 |
| 使用 | router/任务判定、包读入与解压、选中模型实际 forward、并发驻留、切换和缓存 |
| 独立验收 | 留出任务的实际效用、旧能力保持、压缩前后差异、路由错配、多模块组合及后续基底变化 |

`gptq.py` 的计时尤须限定：`fasterquant` 在 layer 搬移、权重复制/转 float 之后才设置 `tick`；这个 host 区间并未从之前的 `add_batch` 校准调用开始，不能覆盖其完整成本。异步 GPU 残余可能落入后续同步，这不等于已建立严格的分阶段 GPU 计时。末端虽有 CUDA 同步，但传给 `print_loss` 的时间在函数调用之前就求值，所以 `print_loss` 内的额外 forward/SNR、随后 scale/zero 整理也不全在该值里。它不是端到端压缩计时。

源码中的二阶矩阵按列宽 c 分配 c×c，包含 Cholesky、求逆、再 Cholesky；普通稠密成本有 O(c²) 存储和 O(c³) 分解/逆步骤。完整 SVD 的成本也不因事后截取 r 列自动变为只依赖 r。这里只作算法规模分析，不宣称它相对某条实现更快或更慢。

## 4. 对 Hepta 可直接复用的边界

适合复用的是**结构和验收顺序**：来源行为→目标模型内的专用候选→保持/独立效用评估→基底绑定的压缩包→明确 router/profile 选择。为每个包保存原基底、参数布局、解码规则和实际评估身份；基底更新后重新检查，不能只保留旧包的签名或 digest。

不适合移植成当前结论的有：无需 BP 的训练速度、任意源模型的原参数直接相加、压缩后必然保留所有知识、已知任务路由等价通用判断、单包可卸载等价彻底遗忘、1.03× 推理等价全生命周期总成本优势。

Hepta 的有限 Q24 action head 可以采用不同于 SFT/DPO 的监督 ridge 训练，这不与上述模块化结构冲突。但 GraftLLM 本身不能作为该无 BP 训练器的精度、性能、current authority 或链上效用资格；这些仍须本项目原 caller、真实候选和独立验收闭合。

## 5. 明确未做的工作

没有运行第三方源、训练、推理、GPU、测试或 benchmark；没有审完整 LLaMA-Factory/alignment-handbook/Transformers/GPTQ 依赖；没有取得或校验教师数据、模型权重、实际 router checkpoint 和实验原日志；没有宣布完整 release 可复现或不可复现。六文件覆盖、版本区别和上述条件性接口疑点均保存在独立索引中。

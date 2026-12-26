# Hepta 全模态动态控制审计

本次冻结在 main 的 `5bb826a44b29a15edfb3edafcae25be5f0c24461`，研究引用均用提交固定。审计范围和可复算脚本见 [inventory.json](inventory.json) 与 [inventory.py](inventory.py)。

## 覆盖口径

主线 18,918 个路径、18,199 个不同文件对象、320,557,735 字节。逐路径读取 Git 对象重算身份，统计目录、扩展名与关键词。全远端 5,902 个分支头、5,898 个提交、5,862 棵不同根树，递归校验了 94,986 个不同树对象。各分支头共引用 323,667 个不同文件对象。后一个数字属于目录普查，尚未逐字审读所有分支的文件内容或历史。对训练推理有直接关系的实现另作接口与反例审计。下表的“相同”要求子树对象完全相同，不依赖分支名。

|目录|主线路径|含此目录的分支|不同版本|与主线相同|
|---|---:|---:|---:|---:|
|experiments/multimodal_output_portfolio|57|2792|204|30|
|hepta-neuron|137|5899|327|95|
|hepta-ndu|60|5899|151|184|
|hepta-bellman-operator|26|5899|59|30|
|hepta-agentd|170|5899|1267|39|
|hepta-infer-worker-host|70|5899|415|105|
|hepta-learning-ledger|54|5899|121|251|

库存复算使用一次冻结的全部 heads 裸库和含同一 main 对象的工作库。运行 `python3 inventory.py BARE REPO tips.tsv`。输出中的 ref 和表 SHA256 用于核实是否为同一快照。服务器继续接受提交，未来重新抓取分支的统计会变化。

## 研究与交付之间

- [物理状态](../../../codex-rs/hepta-neuron/src/hcsn_qvi.rs)有 8 个单元，各含一个边界、40 个存活格、8 个等待格及一个逃逸质量。每个单元有一条概率守恒约束。主线接口接 5 维输入和 166 参数，输出 10 类。新实验取其中 76 个动力学参数，额外学习边界初值和动作头，不把新布局交给旧二进制解码器。[多模态 stem](../../../codex-rs/hepta-neuron/src/multimodal_stem.rs)有独立的定点投影与身份约束。
- [主线 NDU](../../../codex-rs/hepta-ndu/src/feedback_generation.rs)和[联合动作估值](../../../codex-rs/hepta-bellman-operator/src/joint_action_table.rs)已有预算与动作接口。估值须保存即时结果和后继的联合性。[联合递归](../../../codex-rs/hepta-bellman-operator/src/joint_entropic.rs)的冻结 continuation 不能自动得到带参数生成律的全图梯度。Agentd 源目录本轮未直接匹配这些模块名，不能由此推出没有间接调用。仍需普通任务上的真实决策、预算、受信评估、采用或拒绝、重启及消费凭据。
- [8 组学习](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99cbcc1219f90aea4a2cfc452483291685f869ae/experiments/multimodal_output_portfolio/hepta_initial_state_20261225/EIGHT_RUN_VALIDATION_RESULTS_ZH.md)显示 conditioned 的四组均选零深度，最好的 0.669916 仍低于 direct 两组的 0.733812 和 0.732364。梯度存在和计算值得支付是两个假设。
- [查询训练恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99cbcc1219f90aea4a2cfc452483291685f869ae/experiments/multimodal_output_portfolio/query_head_branch_training_20261225/failed_run_recovery_v1/results/first_finalize_q1/RESULTS_ZH.md)在两个已用上下文中，训练后查询 CE 0.499342 仍低于训练静态 0.508347。原进程退出 1，日志恢复退出 0。没有在本研究中重跑首次作业或打开保留的 517 集。
- [自然四模态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99cbcc1219f90aea4a2cfc452483291685f869ae/experiments/multimodal_output_portfolio/natural_local_execution_20261225_418/RESULTS_ZH.md)在 8+8 个已经使用的 EPIC 场景中，训练选择 memory anchor。评估侧 pooled CE 0.555140，保留受损输入 0.730211。上游是持续 16 维状态的另一个模型。不能把它的差值解释为 400 维状态的因果效应。
- [HIA 证据](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/99cbcc1219f90aea4a2cfc452483291685f869ae/experiments/multimodal_output_portfolio/PROGRESS_STAGE272_ZH.md)支持固定整数后验及受限接口。主线 20 个 .hia 路径是数量记录。优先让 HIA 消费版本绑定的动作表、屏蔽不可行操作和执行预算扣账，逐例对照高精度动作与拒绝结果，再单测传输和端到端代价。没有据此认定已可接管张量训练。

## 本分支的计算核

[qvi_torch.py](qvi_torch.py) 复现移动边界、Call/Risk、输运、首次到达、等待队列与新坐标系重置。把同一输入对初值的导数和每次驱动的导数一起回传。参考为冻结分支的 NumPy 全律手工伴随。[CPU 检查](qualification_cpu.json)包括 0、1、9、32、65 步，检查 45 个批样本的全部终态坐标，另用独立方向差分检查导数。最大绝对误差为状态 2.45e-15 以内、梯度 2.28e-15 以内、方向差分 1.75e-8 以内。局部数值检查不能证明任意参数、任意步数或所有硬件一致。

先取回 `99cbcc1219f90aea4a2cfc452483291685f869ae` 的 Git 对象，运行 `python3 bundle.py qualify /tmp/check_gpu.py`。该脚本检查冻结参考源码摘要，生成仅含代码的 CUDA 资格程序。用有 PyTorch 和 NumPy 的 CUDA 环境在空目录运行程序，结果写入 result.json。CPU 复核可把该提交的 hepta_initial_state_20261225 加入 PYTHONPATH 后执行 `python3 -c 'import qualify; print(qualify.check("cpu"))'`。仓库内不发布私人原媒体、向量、逐例输出或账号资料。

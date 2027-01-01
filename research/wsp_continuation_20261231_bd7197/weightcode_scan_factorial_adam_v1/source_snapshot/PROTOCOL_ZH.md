# SCAN 三因子全组合消融与参数匹配 Adam：固定实验

## 研究问题与已知事实

固定 Gen-Verse/Weight-Intelligence@401fe225f9553156a6f34bfa723dc965ee33a096、HF 4c27541829737b8a4c438634d12792043409706d、session s9be29c2c302e4daa。此前唯一官方重放已产生作者完全相同的子模型，新增任务2563/2568，旧任务996/1000。此处在这些结果公开以后预定新干预，用于解释三个参数修改及其交互，并与固定梯度轨迹比较；不把它包装成未知结果的首次验证。

E 是 tok_emb.weight 第7行（jump）的128个参数，H 是 head.weight 第3行（I_JUMP）的128个参数，B 是 head.bias 第3项。其他803718个参数完全固定。三组坐标来自作者原编辑的已知作用位置，给予梯度参考相同定位信息。直接修改采用已经核过哈希的原子模型值，没有重新拟合三个因子。

## 全因子干预

固定顺序000、001、010、011、100、101、110、111。0取原parent整tensor，1取原child对应tensor；额外严格位比较保证各tensor中只有上述坐标允许改变。000精确等于parent，111精确等于此前作者child。只计算一次base预测并缓存；其他七格各评测一次。111的完整readout必须与原实际RESULT一致。

在固定新、旧任务集合上计算各主效应、二阶交互和三阶交互。对选择的因子集合J，定义交互为其他因子的均匀平均下J方向有限差分；通过正确条数的精确有理数给出。构造类别可相互重叠，不作为独立数据相加。八格是同一模型上的确定干预，不是八个独立种子。

## 梯度参考

使用原模块 weightcode.baselines.fit.seqgrad 的未修改 adam_checkpoints。两次调用：lr=1e-3和1e-2；每条轨迹固定在10、30、100、300步导出快照；seed=0，CPU F32，Adam betas=(0.9,0.999)、eps=1e-8、无weight decay、foreach=False。训练数据为官方1条jump与64条旧任务经验，完整batch，原OUT位置平均token交叉熵。只对同257坐标保留梯度，原SG函数对其他参数设requires_grad=false，并对三个mutable tensor施加零一mask。快照返回后再用uint32逐字核对所有禁止坐标，检查有限性、shape和native F32类型。

原SG每条轨迹只建立一个模型和优化器，通过300步返回四个快照。成功控制流意味着600次backward、600次Adam更新、608次训练loss forward。它们来自原源码和两次实际成功返回，不冒充逐step运行时hook。 每条SG轨迹成功返回后立即fsync独立的trajectory_return事件，再逐个检查和保存四个快照；快照全部落盘另写snapshots_persisted。失败时attempt、return、已保存和已评测计数分别解释，未返回轨迹的实际已执行步数保持未知。前置原SG.seq_parity再执行1次Torch forward与1次NumPy forward，必须满足作者的F32 parity界。模型构造和固定seed涉及RNG，但加载后全部起始参数与parent一致，没有生成新数据。

两条轨迹完成、快照坐标文件持久化后才重构测试标签并做新读出。原全模型结果与语法已知，故这不是前瞻性未见输入泛化。预定主参考是lr=1e-3、300步；其他七点全部披露，不按测试表现选择胜者，不把八快照当八个独立seed，也不据单个配置宣布传统训练的最优上限。

## 数据、评测与计数

官方load_scan_evidence检验65条原经验与其已存预测；SG.seq_parity在这65条上核对原NumPy与Torch。随后test_rows沿作者固定身份路径重构新2568和旧1000条；评测保持原NumPy forward、1024行宿主batch和内部512行chunk，指标使用作者K.part_summary与construction_masks。

预期NumPy调用：经验1、parity1、base4、七个非基线因子组合28、八个Adam快照32，共66次，57218行、130个内部512行chunk。宿主forward意图与返回逐次fsync。成功时要求计数完全相等。parent在开始、训练后、评测后canonical SHA相同；所有355个输入与所有冻结源码在前后均逐字复核。

保存16个257词F32坐标替换包，而非16个完整模型副本。保存所有16格/快照的int8预测与base缓存，便于复核配对指标；不存完整logit。完整原parent与官方child保留在原固定路径。坐标包是replacement，不能将float32差分再相加视作必然精确还原。

## 可比性与成本

相同parent、相同257个可修改坐标、同65条有监督经验和同评测函数；计算预算与输入暴露不匹配。官方无梯度编辑还枚举完整语法、用13203条旧命令输出校准bias并探测964条jump组合。原程序的结构知识和这些无标签前向不从成本中隐藏。这里的梯度参考只用65条经验，因而必须将结论限定为此固定、信息披露完整的比较。

原22.0669秒update、当前两条训练轨迹、NumPy读出、哈希/fsync和全部准备工作分别记录。并行/嵌套区间不相加为总端到端成本。不得把两条轨迹中同一elapsed复制到四个快照再累加。原LLM搜索成本和完整源码研究成本没有在此次执行中测量。

## 执行和失败

仅一个Root稳定幂等键，source/readback与独审通过后才创建实际admission。固定ROG原Python3.12.3、NumPy2.3.5、Torch2.9.1+cpu及92项runtime key文件；这些不是完整OS/stdlib/所有加载库映像。原353项输入加已成功child/result共355项，532712258 B，含公开基准数据，不读取Pocket私有数组或交易标签。

资源：4 CPUQuota、物理MemoryMax=2 GiB、worker AS=8 GiB、CPU 2400/2401秒、owner工作CPU20/21秒；总成功墙时600秒，绝对清理604秒，外部provider605秒。owner先给子进程更大hard上限，spawn后再收紧自身；保留cgroup实际配置、CPU区间、WNOWAIT/pidfd和原进程组回收。NumPy线程4、Torch线程4、interop1。所有任务路径create-only，不覆写旧实验；失败不自动重跑、补跑或选择性隐藏，保存已完成坐标包、意图、失败与外部终态。

本实验不产生Hepta生产采用、订单、Pocket收益或全局NDU合格结论，也不改动原SDK、当前训练进程或其checkpoint。

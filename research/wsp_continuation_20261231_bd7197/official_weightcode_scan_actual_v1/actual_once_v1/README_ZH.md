# 官方 WeightCode SCAN 单次复现实际结果

固定上游 Gen-Verse/Weight-Intelligence@401fe225f9553156a6f34bfa723dc965ee33a096，HF 4c27541829737b8a4c438634d12792043409706d，原 session s9be29c2c302e4daa。唯一程序 centroid_meanrow_floor.py 保持原字节，未再调用 LLM 或搜索候选。

## 实际结果

803975 个参数中改变 257 个，涉及 tok_emb.weight、head.weight、head.bias。子模型 canonical SHA256 为 6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0，与作者记录一致。新任务 2568 条，整句正确率 0 → 2563/2568 = 99.80529595015575%；旧任务 1000 条，996/1000 → 996/1000，没有新损坏或修复。

父模型在编辑前、编辑后、读出后 canonical SHA 均保持 9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc。353 个既有 source/data/runtime 输入的前后字节身份一致。外部 job 1a2d096d056-5600-5b 为 exit 0、output_complete、output_durable，owner/worker 完成，全部直接子进程回收，未遗留 adopted child。

## 调用与成本

主持侧事件日志记录 10/10 forward 返回、7201 行。原程序内部 10 次 forward、15195 行和31个512行块来自固定源码及成功控制流推定，未作运行时 hook。二者合计20次API调用、22396行、49个512行块。源码无梯度更新和优化器步骤。作者 driver 报 update_s=22.066909522；worker 结果写入前33.960452262秒；owner终态写入前34.576240493秒、cgroup CPU前缀125.034699秒。它们是不同、重叠的计时区间，不能相加为端到端总成本。外部 exit0 在终态fsync以后观察到，但没有闭合全部下载/研究/准备工作流的计时。

实际 cgroup CPUQuota=4 cores、MemoryMax=2 GiB；程序RLIMIT_AS=8 GiB与物理内存上限是不同限制。Colab/Kaggle常规账户路线的此前失败与此ROG后备运行分别保留。

## 结论范围

这是已发布程序和 checkpoint 的忠实重放，闭合本 session 的参数身份与评测复现。该程序枚举完整20910条语法命令，使用13203条旧命令的无标签输出校准bias，并探测964条jump组合；所以 held_out_inputs_unseen=false。没有读取新任务测试标签来设计本次编辑，但输入空间已由语法暴露。参数仅257个且无梯度更新，不等于没有前向计算或模型输出校准。

这些数字没有证明 HeptaTrader 的NDU收益、重新运行作者LLM搜索、实时回滚或对所有WeightCode任务均有效。后续三组修改的因果消融、与梯度训练的配对比较需要另行冻结实验，不在此单次复现中混入。

完整原件见 execution_once/outputs/RESULT.json、FORWARD_EVENTS.jsonl、WORKER_TERMINAL.json、OWNER_TERMINAL.json 与 EXTERNAL_OBSERVATION.json。二进制子模型和delta保存在原ROG路径，精确文件SHA与大小见ARTIFACT_MANIFEST.json；没有将其误记为本地已下载。

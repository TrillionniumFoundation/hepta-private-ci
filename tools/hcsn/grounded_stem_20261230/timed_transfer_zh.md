# 计时干细胞的两支训练分化

从同一份 [100,824,092 参数计时子代](timed_cell_zh.md)出发。每支只给九段训练计数。复用常量先验 16 对，做逻辑视图时清除旧拟合修正，物理旧表完整保留。只复制 blocks.0.out.weight，沿用已有读出分区和 HIA v9。原参考机之外的硬件请先看[恢复限制](gate_recover_zh.md)。

|输入|训练观察|改动数位总次|完整回滚|最终回退模型摘要前缀|
|---|---:|---:|---:|---|
|[ABCD](abc_transfer.json)|53,272|3,283|17/17|f0ff97a6|
|[CrossWOZ](cross_transfer.json)|42,346|2,311|17/17|f946a181|

每支包括一次初始安装、八次计数改写、七次根据已封统计更新选择偏好、一次强制 fixed8。更新前先为下一块产生候选，再用已完成的下一块对同一组专家计分，决定下一组选择。每次用 24 层实际读回 1,216 个数位，核对 1,041,408 项旧状态同位及 ACT 和计时读出不变，逆序检查完整权重摘要。每支的分桶图 1,104 次返回和 12 次拒绝，策略图 128 次返回。分桶图计数含 16 个成功的内置边界控制。宿主负责汇总计数、计算偏好票和写入具体矩阵。先后用两份公式计算所有专家并比较，现场没有 BP 或 GPU 训练。

独立 Node 进程逐项比对控制序列摘要及五份 Q32 表，每份 64 对预测。两支均重现原先先验、累加、三种固定强度与自编辑组合所定义的五张最终表。英语取已拒方案的回退 U，中文取 fixed8，均复现。新增校正候选在审查时已拒绝，未把该候选写入权重。[英语分卷](abc_results_zh.md)和[中文分卷](cross_score_zh.md)的原始升级判定均保持失败。这是对已冻结研究的物理实现检查，测试集不计为新复验。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
sha256sum --quiet -c timed_transfer.sha256
node -e 'console.log(JSON.stringify(require("./abc_fit.json").train))' | python3 -IB timed_transfer.py "$OUT/replica.bin" | cmp - abc_transfer.json
node -e 'console.log(JSON.stringify(require("./cross_train.json").train))' | python3 -IB timed_transfer.py "$OUT/replica.bin" | cmp - cross_transfer.json
node timed_transfer_check.cjs
node -e 'console.log(require("./timed_transfer_check.cjs").check(require("./cross_transfer.json"),require("./cross_fit.json"),"fixed8"))'
```

上述权重输入为 520ed306，程序先派生 3d27fff5。包含开发信息的 abc_fit.json 由外部进程只抽出 train 列表，运行权重写入的另一台工作站收到的只有该列表。物理执行不需要原始训练会话或验证和测试标签。实跑后只保留过程摘要，原始干细胞不被覆盖。附 [NumPy 1.26.4 跨机复核](gate_physical_126.json)，旧状态和子代之间同样零漂移，跨机原始动作仍未按位匹配。

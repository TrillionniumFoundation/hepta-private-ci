# 公开权重编辑复现

本目录只读取公开的 [Schmeisser 等实验仓库](https://github.com/FabSchmeiss/FromDiagnosisToRepair/tree/76a4b00513e4d1abb55794efd6617ce3dbd22168)、[Takehi 等实验记录](https://github.com/RikiyaT/lm_understand-logs/tree/4d09ba6d6a7e891dd8063974dfe81b3d78e3494f/exp8_math)、[MNIST](https://github.com/sunsided/mnist/tree/a91019adaf3e4b8d595f495cdb314c3c035a4af3) 和 [Fashion-MNIST](https://github.com/zalandoresearch/fashion-mnist/tree/b2617bb6d3ffa2e429640350f613e3291e10b141/data/fashion)。公开样本、权重、第三方代码均留在上游。首次运行需可读取 raw.githubusercontent.com。80 个输入文件的固定提交 URL 与 SHA-256 见 inputs.json。运行环境为 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0、单线程 BLAS。使用常规 Python 模式运行，勿禁用断言。

在本目录下执行下列命令。若已有复现实验数据，可直接从第二行运行。

```sh
python public_inputs.py ../lit_data
python public_repair.py ../lit_data results
python budget_check.py ../lit_data results
python qwen_audit.py ../lit_data results
python -m unittest -v test_public_repair.py
```

1. public_repair.py 用 NumPy 重新实现 2612.14947v1 表 11 的全部数值法。原始 MLP 的四个矩阵或向量从固定 SHA 的 Torch ZIP 读取小端 float32 数据，不反序列化 pickle。使用作者的训练集索引，按原图像值除以 255，冻结隐藏层并缓存激活。按验证集选择后，用官方测试集评估。测量时间只含候选生成、验证和选择，单次运行易受系统负载影响。原始 GPT 结果从作者发布的逐图正确性数组重算。未发起外部模型会话。
2. budget_check.py 是附加的探索性速度实验，每个方法共 9 次验证，含未改模型。Adam 用 1 至 8 轮或 1、2、4、8、16、32、64、128 轮。先预热一次再测五次，每个源模型取中位数，最后汇总九个中位数。时间不含数据解压、特征前向、模型诊断、完整测试及 GPT 成本。
3. qwen_audit.py 读取实际稀疏补丁，并按各题聚合两版本正确性日志。程序检查索引、目标列、一致性和 BF16 有限值。它不加载原始 Qwen 全模型，不生成答案，不推测未发布的原始激活。辅助函数 sparse_update 在已知单位输出方向时实现 p50c 代数更新，单元测试验证投影和掩码。
4. results/by_checkpoint.csv 含逐方法与逐种子的验证和测试结果。choice 为空时原模型保留，测试增益计零。disagree_archive 是逐图“正确或错误”的不一致数量。空值表示没有该项原始参照。results/faults.csv 含 6 个正常模型、6 个偏置故障和 3 个交换故障的候选与保留结果。
5. results/bootstrap.csv 的区间在每个数据集内对各类分别重采样 4,000 次，每个样本在同数据集所有模型和方法中使用相同重数，再将九个源模型等权汇总。区间仅反映固定模型上的有限测试集抽样波动。每次计算按相关样本的联合正确性模式做多项抽样。方法集合不同会导致同一随机种子产生的有限次数区间与原仓库略有差异。results/qwen_audit.json 的区间另用配对题目重采样 10,000 次。
6. results/summary.json 和 results/equal_budget.csv 对应原论文预算及补充预算。主表数值来自首次选定的公开方法。随机方向对照每个模型每类算法重复 30 组，采用独立固定种子。它们用于测量定位及反复选择的影响，不作 270 个独立训练模型的推断。

结果仅涉及公开图像分类器和公开 Qwen 记录。任何交易模型上的推断必须使用其独立封存轨迹验证。

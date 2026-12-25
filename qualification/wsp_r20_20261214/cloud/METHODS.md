# SCAN 复验方法

## 已固定的比较

沿用[初始分片协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d9d1417aa8b410a67bd77ade376669c414f5cc08/qualification/wsp_semantic_20261214/cloud/scan_sharding_protocol.json)与[前五片数据](../../wsp_joint_20261214/cloud/SCAN_EXTENDED.md)。同一公开模型上有两套训练样本、两种参数范围和四个学习率。每条 Adam 轨迹只训练一次，保存 10、30、100、300 步四个检查点。八个分片共 64 个检查点。训练与验证使用的基础参数、输入样本、经验、语法生成及原件验证预测均通过摘要绑定。

| 分片 | 训练数据 | 可训练参数 | 两个学习率 |
|---:|---|---|---|
| 0、1 | 65 条给定经验 | 全网 | 偶数片 0.0001、0.001，奇数片 0.01、0.1 |
| 2、3 | 同上 | 公开程序定位的 257 个数值 | 同上 |
| 4、5 | 经验加 1,024 条语法示例 | 全网 | 同上 |
| 6、7 | 同上 | 公开程序定位的 257 个数值 | 同上 |

[云端检查](inspect_arms.py)读取已存档的旧片和本轮逐片回执。先核对来源、网格、候选及保留模型摘要，再合并片内选择。验证范围只含 2,569 条新命令和 1,000 条旧命令。每组允许保留原模型。旧任务至少正确 992 条，在通过的候选中优先增加新命令正确数，然后按旧命令正确数、较少更新、较低学习率依次选择。另行保留每组 0.001、300 步的固定对照。

```bash
python -B check_controls.py
python -B inspect_arms.py colab_*.json
python -B budget.py colab_*.json
```

只有收齐八片才可追加 `--freeze selection.json`。冻结操作拒绝覆盖已有清单，输出一份按内容计算的 SHA-256。此前测试中，前五片输入无法提前冻结。重复分片、错误参数摘要、错选模型、偷换固定对照、错误分区和基线摘要都被拒绝。

[最终读出](read_final.py)必须同时具备上述冻结清单与核实过的摘要，以及八片实际参数文件。该脚本接收四个参数，依次为冻结清单路径、冻结时独立记录的 SHA-256、包含 downloads 和 runs 的公开模型复现根目录及包含 0.npz 至 7.npz 的目录。它验证全部参数文件及保留模型摘要，对同参数合并后使用公开 NumPy 参考前向，批量为 64。获得脚本或清单本身不能证明已执行最终测试，实际完成需要独立的预测回执。

## 独立 CPU 对照

[CPU 脚本](cpu_shard.py)使用[固定上游源代码](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)。运行目录须独立，每片不可共享输出目录。将 INPUT 设为已有公开缓存根目录，包含 source、hf、scan 和记录固定提交号的 BYTE_RECOVERY_RESULT_V2.json，SRC 设为本目录绝对路径。

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' CUDA_VISIBLE_DEVICES=''
for i in 3 5 6 7
do
  mkdir "cpu-$i" && (
    cd "cpu-$i" || exit 1
    nice -n 15 python -B "$SRC/cpu_shard.py" "$i" "$INPUT"
  )
done
```

使用 CPU 上的 float32 矩阵计算，每片最多两个计算线程。和 GPU 协议一样，微批量 128，按整个训练集有效 token 总数归一，逐步全批更新。公开样本划分的保留命令只用于排除训练重叠，不求最终测试预测。检查序列模型前向误差和梯度累积误差后，按相同步数与学习率取点，记录模型摘要、NumPy 验证摘要和实际变化的数值个数。另行核对参数归档，保留每片主对照和片内优胜者。使用 `python -B cpu_check.py cpu_[0-9].json` 重算 CPU 汇总，按完全相同的候选键对照存在的云端记录。

CPU 另有作业编号、来源和独立输出，无法用于补足官方分片缺口。并行归约、库版本和不同设备的浮点运算顺序都可能改变迭代优化轨迹。因此锚点使用已有 T4 结果的第 3 片，同样计算 8 个检查点，以实测离散命中和预测摘要为准。

## 补充实验

[偏置区间诊断](BIAS.md)将相同的参数位置分别交给整句约束、逐 token 交叉熵和 Adam 处理，验证偏置能否单独修复其余错误。[写入数量分析](BUDGET.md)讨论固定开销或单位写入成本下，哪些已测候选更合适。两项工作都限于验证集，独立于原有的候选选择和最终测试流程。

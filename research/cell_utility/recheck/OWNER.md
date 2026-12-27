# 用原始 TensorCell 重训与解析式重建做同机核对

**两项原有纠错均能用一次线性最小范数拟合完成。** 每个模型只有八条监督，固定特征可区分。相对仓库默认 600 步 Adam，纠错后两项的训练到导出时间中位数分别缩短至约 1/46 和 1/58。速度优势依赖固定步数基线。尚未说明比达到相同命中即停的 Adam 快多少，也不意味着较好泛化。

[事先方案](OWNER_PLAN.md) · [原测试](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3538ca3c7a2e6544c618456e1bb91143a8cc0782/codex-rs/hepta-agentd/src/inventory_cell_learning_tests.rs) · [原始训练入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3538ca3c7a2e6544c618456e1bb91143a8cc0782/qualification/memory-cell-adapters/train_native_inventory.py)

## 具体比较

[锁定原件](owner_data.py)中的 16 个实体或流程绑定，分别训练语义和技能。语义键 0 的三个数从 11、3、14 改成 2、5、9。技能键 0 的指令从 1、2、3、6 改成 4、5、3、6。每项训练七行保持原值。用原始值与修改后各做一份，研究临时来源在两法之间一致，只有被改记录采用新来源。没有取得真实数据库中的 owner cut。没有调用服务写入、更改选择、运行生产安装或验证被忽略的整条 Agentd 测试。

* 对照直接调用未改动的 train_native_inventory.train，照原 TensorCell.fit 同时训练两块残差和读出。检查每次 19,200 条采样呈现、600 步、八项来源全部出现、头梯度非零。使用原始二元和多类交叉熵。
* [直接方法](owner_fit.py)从零拟合，任一语义位或技能段的正类指定为 4，负类为 −4。输入行满秩时按 SVD 求最小范数读出，病态输入拒绝。保持相同序列化形状，A、B 与偏置全置零，故有效残差秩是零。这里未优化交叉熵。二者都用 TensorCell.save 和 export_native.export_checkpoint，并要求全部八个结构正确。没有保留旧训练参数。
* [同机交替](owner_compare.py)在同一个 Python 进程、单线程 CPU 上，Torch 2.9.1+cpu，NumPy 1.26.4。四种情形各跑两法五次，先后次序轮换。计入输入读取、构造、拟合、检查点、原生导出、回读训练集及记录落盘。额外独立核查、导入、远程传输和生产服务不计入。调用方完整墙钟与内部计时分开保留，第四轮内出现的高时长没有删除。

|任务|已改键 0|Adam 中位毫秒|直接法中位毫秒|前者除以后者|导出字节，各自|
|---|---|---:|---:|---:|---:|
|语义|否|274.983|5.818|47.27|62792|
|语义|是|269.386|5.848|46.07|62792|
|技能|否|362.504|6.206|58.42|112069|
|技能|是|364.061|6.223|58.50|112069|

中位数取后四轮。第一轮只有第一个调用享有真正进程内首用条件，最早语义纠错 Adam 6.91 秒，紧随的直接法 9.45 毫秒。首轮同时列出，不能据此放大加速倍数。语义纠错直接法后四轮仍有一次 92.10 毫秒。两法每次八行全对，所有同法重复参数逐位一致。[40 次记录](owner_compare.json)每行依次为任务和纠错位、算法、轮号、完整纳秒、内部拟合纳秒或 SVD 解阶段纳秒、原生字节、训练器自报含导出纳秒。两法的内部拟合时间覆盖范围不同。[摘要程序](owner_summary.py)与[汇总](owner_summary.json)仅以完整时间比较。

## 分离运行后的原生确认

[新一轮重建和 Rust 读取](owner_native.py)用另一份临时目录重新训练与导出八组，要求全部参数等于之前锁定的结果，并核验来源、原件摘要、编码器和全部 64 次结构化预测。最初额外的试运行超过 90 秒，未计入结果。独立构建的[有效记录](owner_native.json)通过全部 64 次，另外 64 次编码器身份不符均拒绝。此处只跑一个研究测试，未执行整个工作区。已验证数字和数据接口。授权、失联后的删除与独立消费不能由这些本地比较证明。

从本目录上一级，先配好原始提交对象、CPU Torch 环境和[离线 Rust 测试环境](RESIDUAL_RUST.md)。OUT 必须是独立的新临时目录，需保留到最后一步。计时和含时间信息的训练历史摘要随机器变化。固定 Torch 版本和设备时核验参数身份。

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=
python -B -m recheck.owner_data "$REPO" "$OUT"
(cd "$OUT" && python -B owner_compare.py 5 > measured.json)
python -B -m recheck.owner_native "$REPO" "$OUT" > native.json
python -B -m recheck.owner_summary | cmp - recheck/owner_summary.json
~~~

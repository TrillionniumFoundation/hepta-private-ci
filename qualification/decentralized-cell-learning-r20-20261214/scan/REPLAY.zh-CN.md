# 本地重算

输入来自 [hepta-private-ci 的冻结实验包](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d6e769e5746ab22ddaa1efdb30e7c8a895bca344/qualification/weightcode-public-reproduction-20261130/EXECUTION.tar.gz)。需要仓库读取权限。执行包 SHA-256 为 d18552fd10126575faff0d91c9272429427a03f26ebc40f5515d7eed2b454c67，Git blob 为 77078e26b97018a556d48f3b5ba17fb20716fd39。包内 ARTIFACTS.json 和本机另给的 wa.json 逐字节相同，SHA-256 为 78b0ae4f91888684cffa73f2d2544678bd02ed59fc8fa7322aae5fbe1e438370。未另行分发完整权重、原始数据集或历史运行器。

archive.py 在内存中检查 122 个普通成员、路径唯一性、153 个逻辑文件到 116 个不同内容对象的映射、每个对象的长度和 SHA-256。运行时只读数据，不执行归档 Python、云启动器或历史实验进程。开发时参考了归档 WeightCode 源码中数据分割与张量约定，并读取原始 NumPy 前向作为规格，自行实现网络。不解包到工作目录，模型与经验文件以 allow_pickle=False 读取。上游 WeightCode 许可见 [R18 归档](../../decentralized-cell-learning-r18-20261214/weightcode/UPSTREAM_LICENSE.txt)。

原始实例路径为 execution/downloads/hf/weights/instances/ncc5c260f/，模型文件的 SHA-256 为 f19aa83484a31a61c13843ef736b9f2451a233e1ee6c53e7c7955d19099b25bf。原作者差量来自 bounded64-v1/execution/replay/run/out/deltas.npz。命令和标签从 execution/downloads/scan 下的三个文本文件读取，以原始顺序公式和 NumPy 随机流 [100,1301] 恢复历史实验划分。核验新旧 V_select 哈希和全部固定样本的规范散列 32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a。父模型和已发布子模型的参数及按样本划分的 59 位置预测全部与 [R13 先前归档](../../decentralized-cell-learning-r13-20261212/scan/audit.json) 中的四个独立常量相同。

## 命令

使用 Linux、Python 3.12.16、NumPy 2.3.5，脚本对常见 BLAS 后端设置单线程，最大批量 16。第一条只需要标准库。第二条在合成边界上验证浮点序号、并列规则、类别不可行性和 256 组区间扫描。其余命令依赖执行包。若另备独立 wa.json，可在每个命令后增加 --index /path/to/wa.json。未单独提供时仍会核验包内清单。--verify 不写回基准数据。

~~~bash
python3 -B check_archive.py
python3 -B test_numeric.py
A=/path/to/EXECUTION.tar.gz
python3 -B scan_model.py --archive "$A" --verify
python3 -B sparse.py --archive "$A" --verify
python3 -B evaluate.py --archive "$A" --verify
python3 -B distributed.py --archive "$A" --verify
python3 -B project.py --archive "$A" --verify
python3 -B recipe.py --archive "$A" --verify
python3 -B finite.py --archive "$A" --verify
python3 -B projected_domain.py --archive "$A" --verify
~~~

重算不可把 Python 断言禁用。参数散列、预测散列、计数和大部分开发浮点记录严格核对。计算库、硬件和 NumPy 版本变化可能令末位浮点数不同，发生时应先定位差异。运行时间字段不作为复算相等条件。要检查随附配方，可在本目录导入 recipe.py 的 unpack 或 decode_omp，将父参数字典和 bytes.fromhex 解析的配方一起传入。前者对应 SC20F32A，后者对应 SC20F32B，两者都要核验父子规范散列。

## 文件与复核强度

| 文件 | 数值出处 |
|---|---|
| reference.json | 独立前向对父、原作者子模型逐位置比对 |
| sparse.json | 两组各 64 个候选、类比行来源、预算档、九次状态与模型摘要 |
| evaluation.json | 37 个命名条件，包含相同模型在多个预算下的重复报告与部分编辑对照 |
| distributed.json | 四个独立工作进程及协调端的修订、实际逐字替换和撤销凭据 |
| projection.json | 两种输出压缩、实际浮点写值、固定新旧和另一分区得分 |
| recipes.json | 小端字节编解码，十六进制显示，显示长度是二进制的两倍 |
| finite.json | 第一组四个结构的全语法结果与精确 float32 偏置上界 |
| projected_domain.json | 后续八种临界位置加权投影在全部命令上的独立前向 |

参考模型在独立前向和比较程序中均与历史签名比对。开发候选选择和完整四进程脚本都执行过额外复算。输出投影在添加旧预测差异诊断后再次重算，先前的候选、权重和两块得分完全一致。全域扫描按一条运行路径逐槽验证阈值与真实读出，未在不同硬件上重复。文档给出可重复的完整重算入口，不能把这些内部对照视为第三方独立审计。

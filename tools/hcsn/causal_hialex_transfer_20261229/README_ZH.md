# 跨仓 HIA 字节迁移结果

**未通过两仓联合确认，严格重复筛查后结论相同。** [冻结协议与代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0b40013a3e150468c3cabaf81902fa4f44657ee7/tools/hcsn/causal_hialex_transfer_20261229) 发布后，才从登记的两个公开提交获取 46 个 Git 对象。共 4,302,365 字节，逐个核对大小和 Git blob 身份。未运行输入程序。候选沿用 [开发版](../causal_hialex_20261229/README_ZH.md) 的全部权重和规则，不在确认组内改参。

## 两个主检验

每文件 16 窗，每窗 64 字节支持和 321 字节共同段。共 736 窗、235,520 个目标，主检验只用第 256 至 319 步，共 47,104 个目标。每窗平均，继而每文件平均，最后文件等权。单位为 nats/byte，越低越好。获益数表示候选损失比对应对照低超过 10⁻¹⁰。

| 仓库 | 候选 | PPM-C | 对 C 获益 | PPM-D | 对 D 获益 | 需要获益数 |
|---|---:|---:|---:|---:|---:|---:|
| HeptaBao | 1.371635 | 1.606861 | 12/14 | 1.628787 | 12/14 | 11 |
| HeptaKernel | 1.506967 | 1.598942 | 17/32 | 1.628554 | 19/32 | 24 |

两仓的两项平均改善均大于 0.001，且去掉任何单文件仍为正。HeptaKernel 两项获益文件数均未达标。相同条件下，固定结构与 PPM 各半的对照分别为 1.153299 和 1.221678，比开发选择的混合更好。这个对照不能事后替换主候选。与同样语法、同样混合、静态头改为直接手写表的差异，两仓均低于 10⁻⁸。主干增益门槛未通过。

| 方法 | HeptaBao 末段 | HeptaKernel 末段 | HeptaBao 全段 | HeptaKernel 全段 |
|---|---:|---:|---:|---:|
| 冻结候选 | 1.371635 | 1.506967 | 1.524494 | 1.613598 |
| 静态 HIA 头 | 3.388930 | 3.575093 | 3.390576 | 3.606893 |
| 加结构和编号 | 3.057550 | 3.390891 | 3.080833 | 3.422538 |
| PPM-C | 1.606861 | 1.598942 | 2.072376 | 1.979141 |
| PPM-D | 1.628787 | 1.628554 | 2.112192 | 2.017667 |
| 结构与 PPM 各半 | 1.153299 | 1.221678 | 1.347776 | 1.368515 |
| 末级转义用结构先验 | 1.539657 | 1.535089 | 1.910088 | 1.824921 |

## 重复与失效条件

按 [预先规定的筛查](PLAN_ZH.md)，HeptaBao 保留 224/224，HeptaKernel 保留 511/512。原字节与数字、空白归一化均命中同一重复窗，单文件至少保留 15 窗。严格组 HeptaKernel 末段候选 1.507403、PPM-C 1.600206、PPM-D 1.629959，两项获益数仍为 17 与 19。

另做两项[事后描述](results/diagnose.json)。第一，对每个入选窗检查其中任意连续 64 字节是否在另一入选窗或开发整窗中完全出现，包括错位重复。完全未命中的窗在两仓分别有 172 和 350 个。只在这部分按窗口等权，候选相对 PPM-C 改善约 0.189688 和 0.017836。重复与较好的预测相伴，尤其 HeptaKernel 的均值优势对分组敏感。这一诊断未按文件等权，不更改主结果。

第二，扫描窗口中可完整匹配的缩进声明和块标题。开发文件中 3,951 个变量声明和 925 个块标题全部采用 v 或 b 加数字。HeptaBao 只占 792/1,159 和 57/192，HeptaKernel 为 1,076/2,774 和 65/412。不同命名分布可能削弱手写编号规则，尚未隔离其因果影响。同组织生成模板、相关文件与固定历史快照也限制外推。

## 复核与使用

[归档](results/report.json) 给出完整分数和逐文件结果。[数组](results/panel.npz) 按 SOURCES 中的仓与文件顺序存放 16 窗、5 个区间和 8 臂的损失以及严格保留掩码。[复核器](audit.py) 单独重算全部 29,440 个均值，核查所有对照判定、去重与联合判据。对各文件第一个窗口，另用独立后缀扫描和标量递归核对 2,392 份 PPM 分布，见 [回执](results/audit.json)。全程保留原始失败结果。

从 [来源表](SOURCES.json) 按指定公开提交和路径获取原始字节，文件名为对象号加 .hepta。DEV 是此前五份开发文件目录。Python 3.12、NumPy 2.3.5 与 SciPy 1.17.0，另需同级开发包和冻结依赖。脚本离线执行，不联网，不写入输入目录。重放目标目录应为尚不存在的新目录。

```sh
sha256sum -c FREEZE.sha256
sha256sum -c RESULTS.sha256
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m unittest -v test_trial
python -B trial.py "$CACHE" "$DEV" replay
python -B audit.py "$CACHE" "$DEV" replay > replay/audit.json
python -B diagnose.py "$CACHE" "$DEV" replay > replay/diagnose.json
cmp replay/report.json results/report.json
cmp replay/audit.json results/audit.json
cmp replay/diagnose.json results/diagnose.json
```

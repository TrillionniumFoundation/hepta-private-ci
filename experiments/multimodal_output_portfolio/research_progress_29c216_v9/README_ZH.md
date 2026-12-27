# Hard-output lower-bound：两臂实际实验的冻结源码

本次提交发布配对实验的 V2 完整源码、原件及独立审阅。它承接提交 `8fb5d8e4c349cd0f40ebbb6f3d88a37a6ce9d537` 中已经实际通过的 hard-terminal lower-bound 资格检查。源码发布时尚无这次配对实验的结果；实际安装、环境、输入、资源、正常进程与完整返回必须另行保留。

## 方法与对照

两臂从同一份原始 58 数组 checkpoint 出发，使用同一两条已曝光 development 行、目标、费用和固定 `1/16` 步长。Joint 更新 11 个参数块，优化递归 NDU 的硬输出质量下界；Direct 独立计算固定四模态 mask15 的梯度，更新 8 个生成参数块，冻结 3 个控制块。Direct 只接收完整验收后的 Joint BEFORE 下界定义，不接收 Joint AFTER 权重或梯度。

两臂分别保存更新前后的真实解码输出、原硬指标及下界。候选下界上升不推出硬质量上升，所有负硬结果也必须保留。本实验不使用 N7 或新的 holdout；原 N7 的同一外部 CE 差值 `Joint − Direct = −0.00744695546218721` 继续有效。局部固定模型实验不能代替全 encoder/decoder 的训练、未见数据泛化或 foundation-model 规模验证。

## 已修复的两处实际源码阻断

- **B01：保全目录项。** 文件同步之后同步父目录，再完整读回和返回成功确认；新目录、CAS、entry、seal、INDEX、NPZ、日志、reader journal 及归档全部覆盖。同步失败向上传播。
- **B02：历史 normal 表示。** 四组 Joint/Direct 原件显式按 tool envelope 读取，pure8 原件按原始 flat JSON 读取，原字及 SHA 不变。

V1 的 HOLD 与独立读取失败保持；V2 独立复核决定为 `ADMIT_SOURCE_DELTA`。模型、数学、目标、费用、步长、调用矩阵和资源上限没有随修复改变。

## 精确来源与执行入口

V2 source manifest：`aed075ee31475f603c4fad3d3669e054fc97183d0a8dca43ef5ba4021ab2dbbe`。完整源码 ZIP：753,936 B，`b5aeaf43530d50b18df00fdbf00ca4d8cd210ee5c7eacb1ce57eef661875c4c4`。共 187 成员，93 个 Python 文件完成 AST/compile-only；187 个原件全部核 CRC、EOF、SHA 及解包前后原字。

`source_v2/source/run_pair.py` 是唯一实际两臂入口；`source_v2/executor/prepare_install.py` 只做 create-only 源码安装、完整读回和 AST。`source_v2/templates` 保留待绑定的正常请求与 root review。实际执行须填写真实发布 commit、source SHA、源安装与环境结果以及 root binding SHA。

`preflight_source_v2` 单独绑定此源码，提供原 ROG 27 个外部文件、原解释器、现场 12 GiB 空闲磁盘和安装库存的只读检查。旧监督导出的哈希读取如实计为 preparation IO。Colab/Kaggle 必须按当前实际发现与已有资源合同使用；本源码没有更改资源权限或云端账户。

成功路径计划为 4,732 个 Recorder 调用、640 个 hard payload、40 个 lower provider/200 个 inner 调用、32 LINEARIZE/8 VJP。计划数须由实际完整返回核实。normal 上限 3,800 秒、1 CPU、3 GiB，包含两个数学子进程和独立读回；它是失败截止上限，不是要求耗满的实验时长。

该提交关闭两处源码阻断，并为后续一次实际实验固定可复现输入。原项目的完整多模态训练、动态状态控制、全量 HIA 组合执行和全模型泛化仍按各自实际证据推进。

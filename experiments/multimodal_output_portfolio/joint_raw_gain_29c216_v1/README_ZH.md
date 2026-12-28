# MM4 Joint Raw-Gain：完整向量原语、VJP 与固定资格源

状态为 **SOURCE_ONLY**。作者没有导入或运行候选，也没有读取新的目标、调用模型、native、H 或执行科学 normal。原 H2、paired、portable 与它们的实际结果保持不变。

本包直接实现四个真实 MM4 candidate 的共同 parent 接线，以及选中 raw 的解析 gain-flow 和完整局部 VJP。physical400 本步恒等 carry；四个 candidate 的生成成本全部实际计入，gain=0 也照算。它不是按比例减少实际计算的 rate 实现，也没有把目标无关 probe 当作 NDU 或硬质量。

## 审阅入口

- `source/gain_primitive.py`：同一 parent 的四 candidate、完整 flow 返回、一次性 VJP 与 successor 接口。
- `source/gain_parent.py`：完整 physical/raw/output/cache 的来源与逐词绑定。
- `source/gain_experiment.py`：固定十案 N2 矩阵；每案完整原返回后再断言。
- `source/gain_retention.py`：完整原 typed graph、固定 stencil 的显式无损引用、durable ACK。
- `source/run_once.py`：原 ROG 准入、单进程、480/60/540 秒绝对 deadline。
- `source/verify_saved.py`：完整 normal、ZIP、CAS、typed/引用与固定矩阵独立读回，不重算候选。
- `executor/prepare_install.py` 与 `executor/preflight.py`：create-only 源安装和原文件只读预飞。

公式与边界见 `THEORY_ZH.md`，实际接口见 `INTERFACE_ZH.md`，固定矩阵见 `PROTOCOL_ZH.md`，资源分析见 `RESOURCE_BOUNDS_ZH.md`。

## 固定规模

原 P18_08、P31_06 两个已暴露 development 输入。原 B2 shared 58-array checkpoint、旧 23 块、kernel、beta 固定；drive 与 critic 三块保持原词。新资格只有八个 generator 块的条件方向，未训练任何块。

十个完整 N2 forward 共 20 row、80 个真实 candidate；warmup 另有 10 个 candidate 与 32 ticks。中心 N2 的完整反向共 8 个 candidate raw pullback 和 2 个 readout pullback。四组固定差分方向是 generator/gain/physical/raw。旧输入/checkpoint/warmup Recorder 共 214 调用，包括 8 次已授权 public decode。无新 encoder、native C0、hard serializer 或 quality score。

资源上限：3 GiB AS；CPU 500/540 秒；数学与耐久 I/O 480 秒、关闭至多 60 秒、绝对总计至多 540 秒；完整原件 256 MiB、完整 ZIP 288 MiB；开始前 1 GiB 空闲。它们是硬拒绝门，不是尚未运行时的完成性承诺。原 exact ROG 环境不能静默迁入云 96 MiB artifact profile。

## root 后续一次执行

先用完整源 ZIP 唯一安装并完整读回，随后对固定 23 个外部文件做当前 host 只读预飞。root 填入真实 publication/root review/preflight 身份后，按 `templates/NORMAL_REQUEST.template.json` 唯一运行。空模板不能准入。全部实际原件到齐后，另按 READBACK 模板执行只读消费者。任何失败保留原 prefix，不自动重试、不修改固定矩阵或预算。

本包没有采用新权重或声称泛化。即使局部资格通过，递归目标/费用接线、真实硬输出候选接受、完整路径反传和 encoder 训练仍须另行落实。

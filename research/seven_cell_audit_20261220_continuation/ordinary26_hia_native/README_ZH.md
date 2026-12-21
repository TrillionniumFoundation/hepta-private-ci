# ordinary26：复用既有 HIA dot 内核的有限数值资格

本切片已完成真实 B3 编译与原生调用。它把冻结的 ordinary26 强基线接入既有
`memory_cell_q12_dot` 数值入口，确认这个简单的时序线性模型无需改写 HIA 内核，
即可在声明的输入范围内保持小误差。它没有新增学习结果或独立 benchmark，也没有
完成 durable candidate owner、采用/回滚或完整 cell 生命周期接线。

## 身份与数据范围

原 kernel 的 9,215 字节完整保留，SHA256 为
`1a23bff0c3f29894794950cae4b3f4bd0257ac400059103c90cd079b9e33430d`，
来源为 product commit `e20ab931d1ebe5c4facf218a1e08df998b90c58c`。
编译器固定 `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`；原生自举 B3 恢复后
大小 679,927 字节、SHA256 `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a`，
与原证据一致。B0 使用宿主 assembler/verifier/backend；B1、B2、B3 为真实后继执行且字节一致。
两次因导出缺少 ABI 文档/pyproject 布局的失败均保留，之后只补固定提交中的原文件。

输入来自明确标注的 regularization-v2 固定协议复现。原执行容器下线，因此这不是原
生成数组的逐字节恢复。完整研究复现与其独立审查见相邻
`learning_regularization_evidence/formal_v2_reproduction/`。本切片重复使用其中冻结的
24 个模型、原 alpha 和 6,144 行确认输入，不重新训练、校准、生成面板或选择参数。
原始源码的 `public_features`、冻结 head/profile loader 和指标计算直接复用。

## 实测结果

| 指标 | 结果 |
|---|---:|
| 原生科学 dot 调用 | 6,144 |
| 单独 ABI 拒绝控制 | 4 |
| 输入域外 HOLD | 0 / 6,144 |
| 原生整数与任意精度整数 oracle | 全部精确一致 |
| 精确 Fraction 量化/反量化/误差比较 | 全部通过 |
| 输入、工作区、周围 guards | 全部保留 |
| raw / calibrated 分类翻转 | 0 |
| 保守误差界无法事先保证符号的行 | raw/cal 各46（实际也没有翻转） |
| 最大实际量化 margin 误差 | 0.003694201360461569 |
| 最大解析 margin 上界 | 0.014894429010517012 |
| 最大输入绝对值 | 11.541622800964287 < R=16 |
| 最大 saved NumPy dot 误差 | 1.4592142805461366e-15 |

| task / profile | saved NLL | native NLL |
|---|---:|---:|
| task 0 / raw | 0.5674909724725262 | 0.5674906672287262 |
| task 0 / calibrated | 0.5708246418196562 | 0.5708268712463801 |
| task 1 / raw | 0.6042748911547723 | 0.6042806069197267 |
| task 1 / calibrated | 0.5995205059508476 | 0.5995255957736864 |

这些微小差异是量化数值差异；没有把向好方向的浮点变化写成学习增益。每行保留
精确有理数误差界，saved 浮点求和误差和标量校准舍入单独核算。全部 96 个面板均
核对 NLL/Brier 的 Lipschitz 界与单列的数值计分舍入余量。

## 资源与执行

原生 kernel build 的墙钟时间为 0.147606175 秒。资格运行墙钟 1.982119698 秒，
进程 CPU 1.847768130 秒；6,148 次调用计时合计 0.012124763 秒，包含 ctypes 边界，
不构成性能基准。进程峰值 RSS 为 51,880 KiB；每次 ABI 的三个 tensor buffer 合计
120 字节，后者不能代替进程或系统内存成本。恢复全研究、编译器自举、kernel build、
数值资格四项成本分别记录。固定协议复现本身没有 HIA native 调用。

`CONTRACT.md` 在资格执行前发布。证据保留全部 native before/after 字节、guards、
每行整数结果与精确有理数检查、模型与缩放、完整输入清单、panel 指标、build 对象、
共享库和编译回执。源码及研究输入前后 hash 不变；旧 VJP 目录没有修改。

运行入口为 `build.py` 和 `verify_native.py`，均使用 `python -B`、新输出目录，
通过参数给出 compiler 根、精确 B3、编译器恢复回执、完整研究根与外部 fit/calibration/result
pins。具体已执行命令保存在 build/phase 回执和封存运行清单中。

## 适用边界与后续接线

R=16 是这次 wrapper 的显式设计范围，不声称选择于任何相关结果揭示前，也没有
因为确认面板恰好入域而假设未来高斯输入有界。域外输入在原生执行前 HOLD，不能 clip
后冒充原模型。W 由冻结 head 的最大绝对值取最小覆盖的 2 次幂；全零 head 固定 W=1。
原有 alpha 和 `margin > 0` 判决不变。宿主保留检查、packing、反量化、校准和计分，
HIA 实际执行整数乘加。

下一步应通过现有 stem/cell contract、encoder/head digest admission 和 durable owner
接入这类简单 temporal linear 候选，再使用新的任务族检验模型选择与学习收益。
本次证明的是已有强基线的可执行表达资格，不是新的细胞分类体系、真正 RSI 或
全框架已经完成 HIA 化。

# 固定 BASE 的真实金融反馈场：首轮全域资格结果

本轮已完成一次真实 Colab CPU 执行，**12/12 项通过**。原理想 HX 函数在整个
`x∈[0,16]` 上的编译场通过统一 `1e-12` 误差门；实际保存的精确有理误差上界约为
`1.9646917928948466e-13`，且有理数直接比较严格小于 `2e-13`。
这推进了 [连续金融反馈场的证明](THEOREM_ZH.md) 的固定参数数值接口，
没有运行 Green 求解、逆 Laplace 或训练。

## 固定身份与真实结果

| 项目 | 值 |
|---|---|
| 唯一执行身份 | `hcsn-ideal-hx-field-20261230-v1` |
| 科学源提交 | `93bbb130433dc0a2579e82bfa99a7682cee342ec` |
| 包装提交 | `7ac9279320974f45fd53759c84beaac4a571890d` |
| payload SHA256 | `18d8c7adee414d18181e5a93dfe0bdd6977f18d045f15fc5a8eb714d8fb9566b` |
| 清单 SHA256 | `8b04bbcf208c2743c8cfbf16c1f2d15ecdeedb9858fb5cf2879ab9dfa5f07858` |
| FIELD / BUILD SHA256 | `46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6` |
| RESULTS SHA256 | `199ede83c488c61c2aa275ccb005c03a8b916ff29471d466008618c93e27a492` |
| 原始 ZIP SHA256 | `6885d5672f34f99cad0fa997674742313ffe9abb7bf6b59670fcd0c2ff556f42` |
| 资格状态 | accepted，12/12 |
| 科学阶段时间 | 37.542591072 秒 |
| 包装内科学阶段及准备时间 | 38.35285804 秒，记录点在最终 ZIP 压缩之前 |
| 环境 | Python 3.13.18，mpmath 1.3.0，Linux x86_64，IEEE binary64 |
| 云端最终状态 | COLLECTED；2026-12-31 10:37:22 UTC 正式 released |
| 提交次数 | runtime、kernel、science submit、release 均为 1 |

[source STATUS](STATUS.json) 保持原“未执行”源码冻结记录，未回写来修改历史。
实际首跑身份与结果以本文件及 [原始 RESULTS](run_v1/science/RESULTS.json) 为准。
`6fb987e…` 的旧表示别名版本仍是禁止执行的历史版本，没有补跑或覆盖它。

## 覆盖范围与误差来源

BASE 按原 Python binary64 数值的精确有理数解释：
`(.08,.02,.23,.6,.27,.01,1.,6.39,61.68)`。
目标是理想原始 HX 的
`g(x)=E(x)/(E(x)+b)-G(x)`，金融资产轴对应 `V=b exp(x)`。
完整参数、有理身份及源摘要保存在 RESULTS；这不是 R11 近边界 Taylor 混合函数的替代测量。

构建得到 **157 个完整连续分片**、20 阶多项式，总共 **313 次 cell 尝试**。
其中 **156 次较粗尝试未通过**，随后按冻结协议细分；这些失败与各自余项都保存，
没有删除较粗失败，也没有把逐点最大误差冒充全域上界。
通过门来自完整 cell 的区间 21 阶余项、节点误差、存储系数误差和规定 binary64
求值舍入项的有理数合计。原始精确最大 Fraction 位于 FIELD 和 RESULTS。

13 个理想 HX 点与 11 个 Gaussian 点的 140 位参考只提供独立点诊断。
全域结论仍依赖区间外向包含语义、各 cell 的余项证明以及固定的 IEEE 环境，
不宣称已经机械化证明了 mpmath 实现本身。
Gaussian 计算使用独立中心式与 Mills 包含，不继承 HIA 的旧 [-8,8] 域。

数学对象在 x=16 后固定为常值延拓。API 默认拒绝 x>16；
调用者必须明确 `saturated=True` 才启用已声明延拓。
常值延拓及实际保存后的回放均通过。其它 Real 输入先转换成 binary64，
不将任意高精度输入当作保持原精度的接口。

## 表示隔离与失败控制

源码修复后的实际运行只读取自有 native float / tuple 表示。
资格依次修改调用方 q 系数、节点值、清空调用方 patches，结果和绑定误差都保持不变；
把数值替换为算术会抛异常的 float 子类也不会将该对象保留进运行表示。
直接重赋运行 tuple 被拒绝。5 次纯 binary64 表示查询没有新增金融或区间调用。

未通过状态、缺失覆盖、改变已保存 q 系数均被拒绝。
bool、复数（含零虚部）、NaN、Inf、负状态、不显式启用延拓的 x=17、非标量输入均被拒绝。
深度不足的 Mills 包含保持可见且未被接受为目标精度。
这些是本次冻结资格的实际结果，不是后补的测试运行。

## 完整科学调用与资源

| 计数 | 实际 | 冻结上限 |
|---|---:|---:|
| boundary_calls | 1 | 1 |
| field_jets | 474 | 2048 |
| cell_attempts | 313 | 511 |
| cdf_endpoints | 1720 | 100000 |
| joint_calls | 2840 | 40000 |
| phi_calls | 2840 | 40000 |
| taylor_terms | 264000 | 16000000 |
| cf_levels | 394226 | 20000000 |
| reference_initializations | 1 | 1 |
| reference_calls | 24 | 32 |
| float_evaluations | 34 | 256 |

计数口径是准入/尝试调用；原语内部循环工作在运行前计入预算。
参考、负对照、保存后回放均在同一次资格中，没有另开科学执行。

本次 [真实资源握手](run_v1/RESOURCE_HANDSHAKE.json) 显示 parent 和 worker
全部线程都固定在 **逻辑 CPU 0**，parent 的硬软 RLIMIT_AS 都是 256 MiB，
worker 都是 768 MiB，因此这一次的两进程实际地址空间上限合计为 **1 GiB**。
worker 终态仍保持同样限制与 affinity；保存的峰值 RSS 为 70,930,432 bytes，
VmPeak 为 80,900,096 bytes。限额是地址空间上限，不是宣称实际占用 1 GiB。

科学内限 300 秒、外层 worker 限 360 秒均未触发；worker 正常回收，无 timeout 清理信号。
动态资源合同对其它运行仍是 B+768 MiB，不因为本次恰好 B=256 MiB 就把合同改成固定 1 GiB。
ROG 仅用于控制平面、源码传输和归档检查；这些进程的请求限额另列于
[公开执行回执](run_v1/PUBLIC_RECEIPT.json)。没有测量其总 CPU 消耗，也不把科学
37.54 秒声称为整个云端分配、收集与归档的耗时。

## 原始归档与无需科学重跑的检查

[IDEAL_HX_FIELD_R4_V1.zip](run_v1/IDEAL_HX_FIELD_R4_V1.zip) 为平台收集的原始 ZIP，
**3,400,510 bytes**，未重新压缩。里面完整保存：

- FIELD.json 和 BUILD.json（各 6,858,811 bytes，逐字节相同）。
- 全部 ATTEMPTS.ndjson（4,314,621 bytes），包含未通过的较粗分片。
- RESULTS、LAST_JET、RUN_METADATA。
- 原科学 stdout/stderr、资源握手、启动/终态、清单和原始文件摘要。

为便于直接审阅，小型原件及 RESULTS 也按原字节放在 run_v1。
大的 FIELD / BUILD / ATTEMPTS 保存在 ZIP 内，未改写、删减或重算。
平台外层 stdout/stderr 单独保存为 TRANSPORT_STDOUT / TRANSPORT_STDERR。

`inspect_archive.py` 已真实执行一次，只使用标准库核对 ZIP 身份、全部原始文件摘要并解包，
不导入任何金融模块；结果为 [ARCHIVE_INSPECTION.json](run_v1/ARCHIVE_INSPECTION.json)。
复现该归档核对可运行：

```bash
python tools/hcsn/financial_feedback_field_20261230_r4/inspect_archive.py \
  --archive tools/hcsn/financial_feedback_field_20261230_r4/run_v1/IDEAL_HX_FIELD_R4_V1.zip \
  --destination /tmp/hcsn-field-archive-review-new
```

目的目录必须不存在；脚本不会覆盖已有归档。
原科学 stdout/stderr 和平台 stdout/stderr 都保持完整，两个 stderr 均为空。

本轮没有给金融参数导数统一误差界，没有实现未知时变耦合的首达 CDF/current，
没有运行 Green 积分或 shooting 求解器，也没有建立多模态学习优势。
可供下一步使用的是这个**固定 BASE、完整空间窗口、误差有显式界的真实金融反馈场**。

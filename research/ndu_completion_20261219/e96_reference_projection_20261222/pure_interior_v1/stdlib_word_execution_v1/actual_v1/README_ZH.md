# 纯内点 alpha=0：stdlib 实际字值计算与完整原件

本次固定三 seed × 八个步长的字值阶段实际通过。H `1a2a9ce605a-d253-20178` exit 0，完整持久终态、双 EOF；stdout 前约 79.377 秒。原缺失 venv 导致的 H127 和原请求独立保留，本次使用明确的新 stdlib 入口。

## 实际结果

三个原始内点方向分别经过原 2,048 行独立扫描；24 个实际 binary64 槽全部形成并独立核验。全部 57 个 API 的 started/returned/saved、输出 pin、完整 observation 及 compact observation 均与保存原文相接。

| seed | quality 最小参考裕量 | pixel 最小参考裕量 | MAC 最小参考裕量 | root 最小参考下界 |
|---:|---:|---:|---:|---:|
| 7103 | 1.0068104004e-6 | 4.3283927820e-7 | 1.1080685522e-4 | 5.4104909774e-8 |
| 8207 | 7.1933854535e-7 | 1.0366548560e-7 | 5.1333884185e-5 | 2.5065373137e-8 |
| 9301 | 1.0704730663e-6 | 4.1969819108e-7 | 1.0744273692e-4 | 5.2462273886e-8 |

表为单位盒方向的保存参考量，三类 hard 单位不同。精确有理数和达到最小值的原索引在独审 READ_IDENTITIES 中；十进制只用于展示。严格性针对 hard/root 不等式，不表示方向处于盒约束的几何内部。

Root 完整读取全部 66 件原始输出、15,976,958 B，核每件字节数、SHA256 和清单。对全部 24 个完整 form，另以精确有理数核对 49,152 组区间的顺序与严格符号、96 维实际保存步长的无穷范数、实际预测 p 与 p/4 的等式，以及 producer/checker 的实际候选字值一致。24 槽的实际范数恰为 2^(-4-k)，k=0…7。这些是保存值核验，没有重做点积、形成新候选或运行模型。

独审另完整读取 40 件结果及四件固定来源，共 44 件、2,861,537 B；其精确身份与 Root 原文相接。独审没有重复读 24 大 form 或两个 gzip，Root 的额外范围单独标明。

## 来源与费用

143 个业务文件、158 个 stdlib runtime 文件和实际加载模块首末保持。三个 seed、同 512 行、96 字映射、radius=1/16、eta=5、epsilon=1/512、八个预定 k 均保持。gzip 原始字节完整归档，本次 Root 未另行解压两个流。

57 API 的 registered scalar attempted/returned 各 50,188,083；另旧来源 join 各 579，合计 50,188,662。checked_values 72,048,867，parsed_records 1,774,944；directed products/shifts/floor divisions 各 10,027,584。round/nearest 各 2,304，inward 140 包括 producer 与 checker 的分别工作。这些登记计数不是全部 Python、GCD、压缩或操作系统成本。

新模型、AD、LP、pivot 均为零。原 H900/work840/final880 秒、4 GiB、CPU100、192 MiB/68 件输出上限保持；实际输出为 66 件。

## 原件使用

七个 ZIP 的成员不重叠。将全部 ZIP 解压到同一个空目录即可还原精确 66 件输出；其中共同档案包含原 MANIFEST。索引记录每个成员所属档案、原摘要与字节数。档案使用 stored 模式，原 JSON/gzip 字节未重写；Root 核对每个 payload 切片，没有另跑 ZIP 解析器。

## 后续真实端点

本结果提供参考字值资格。实际 q+、非线性余项、像素误差、MAC 和全局 NDU 改善仍须新的真实模型试验。后继须绑定本次完整 witness/form/check、原 checkpoint 和真实 p/4，并保留原 root CE、quality、pixel、quarter Armijo、expected path MAC 五门及固定首过规则。stdlib 运行成功不表示 Torch 环境已恢复，也不替代 epsilon=1/512 的实际鲁棒端点检查。

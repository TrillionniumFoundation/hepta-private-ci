# 固定零模型 protocol 资格（未执行）

入口 `controls/qualify_release.py --output <new absolute directory>`，30 s work＋10 s close、40 s absolute hard exit；CPU20/25 s、AS512 MiB、1 CPU、8 MiB完整 artifact，无重试。

固定 14 组：五旧 profile 不变、新 profile exact contract、F exact inputs、R exact inputs、旧 profile/new private 拒绝、new profile/旧 private 拒绝、bool bytes 拒绝、observed 超界拒绝、wrong fixed code 拒绝、changed process resources 拒绝、missing artifact 拒绝、extra executable-looking input 拒绝、新/旧 phase 日志限额、旧 protocol 原字与旧 owned-main AST 相同。8 组为预期拒绝。

每组 request 和完整 return/exception 在断言前 fsync+完整回读。14 是 fixture-group 边界计数，不是 14 次科学调用；组内声明/资源比较为纯控制函数工作，合成的 96 MiB file 字段不创建或读取 96 MiB 假文件。三个实际导入模块仅为 resource、private protocol、phase journal 定义；不导入科学入口、preparer、SDK、Torch、模型、codec 或 NDU。

成功必须 normal exit0、完整两流、最终 receipt passed、完整 ZIP SHA/CRC/EOF、14 原组返回、源前后相同全部成立。提前 `RESULT.passed=true` 不替代成功封存；关闭期硬截止若来不及 receipt，保留 prefix 和非零终态。作者只 AST/compile，没有执行这些组。

正式环境/模型资格是另一项根启动：新 profile 注册后，一次实际 F；F 完整保全且 NDU 有真实同点 cotangent 后，才可计划一次明确 R。不得通过 synthetic protocol 成功宣称 Colab 环境或自然质量已通过，也不得把 separate R 计成 F 内未执行的反向。

上述 14 组保持 V1 固定矩阵，未覆盖实际 R 的 list/tuple 来源链或 provider 父耗时终态。V2 三项修复只有源码/原字/AST 证明，不能由未来纯 protocol 成功代替真实 F/R 与实际耗时准入。

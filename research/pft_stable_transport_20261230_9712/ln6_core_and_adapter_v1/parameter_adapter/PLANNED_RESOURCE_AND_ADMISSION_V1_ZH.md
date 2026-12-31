# 参数取得的待准入边界

## 当前禁止执行状态

当前交付是 source-only。没有执行入口/远端 request/新幂等 key，没有下载、参数字节读取、资格或数学核执行。后续实际计划必须由 root 根据真实 sealed 新 KL 结果与已有 checkpoint 路径另行冻结；缺任何 pin/来源即停，不借 V3、不扩大读取范围、不修改原科学结果。

## 来源取得顺序

1. 从已封存的新 KL 原结果及其独立 audit 取得 manifest/patch/candidate rows 三个 bytes/SHA pin。记录 archive 原身份及其 member 映射；当前三个 pin 为 pending。
2. 取得一个已存在、授权可读、原 SHA 的 checkpoint 精确路径。原 outer 的 cache 路径仅是源码事实；尚无释放后文件仍在的观察。若没有现存副本，应明确报告来源不可用，不能在此接口隐藏 fetch。
3. 冻结这三个模块、核心版本、metadata evidence、实际 request、单次输出目录及 operator，先做有限合成资格并保存真实失败记录。不能把当前 AST 解析当作资格。
4. 实际只读调用一次取得四 buffer；逐项 pin 满足后再按另行准入的 core 协议消费。实际父/候选来源与全模型不变条件需要独立证据检查。

## 拟议资源与文件边界

只使用 stdlib、1 CPU、256 MiB 地址空间、30 秒 child wall；未来 operator 需单 affinity、CPU 硬门、输出/进程数门与最多 5 秒有界 kill/reap。此处未实施 operator，数值不是已测资源。不得自动扩大预算或重试未知执行。

| 项目 | 正常上界或严格数量 |
|---|---:|
| 原 checkpoint 文件读取并 hash | 28143920 B，恰好一次完整流 |
| 新 KL manifest | ≤16384 B，完整读取与 hash 一次 |
| 新 KL patch | ≤3802 B，完整读取与 hash 一次 |
| 三输入文件的返回字节合计 | ≤28164106 B |
| EOF 探测 | 各一次最多请求 1 B；成功必须均返回 0 B |
| 单次 read 请求 | ≤65536 B |
| checkpoint header | ≤65536 B，已包含在完整读取字节中 |
| checkpoint 元数据 | 76 tensor；只解码其中 gamma/beta 的 256 个值 |
| checkpoint 所选原始数值缓存 | 512–1024 B，依两项 F16/F32 dtype |
| 新 patch raw payload | 3096 B，含 24 B row IDs |
| head finite 位值检查 | 768 个 F32 word |
| 返回数学核参数 | 4096 B、1024 个 F32 word |
| model/forward/solver/新候选 | 全部 0 |
| 旧 NPZ / stage NPZ / capsule binary 解码 | 全部 0 |

这些是逻辑文件返回/hash 字节，不是物理块设备 I/O、网络开销或全部进程成本。小文件 JSON/parser 及 source 自身读取、operator 日志/回执写入、核心读取和数学运算应在后续完整 operator 单列。当前三个函数不写文件、不测 wall/CPU，也不把登记动作数当作总指令数。

caller-owned trace 只接受 None 或空 exact dict。所有进入主体后的普通 Python 异常、格式错误和 OSError 保留已取得的子 trace、attempted/returned/validated 计数及受限错误代码。原始路径/命令/异常正文不自动进入公共报告。close 的 OSError 不覆盖更早的主异常；成功路径 close 失败会作为失败。无成功 aggregate 时仍可逐子 trace 统计部分实际 I/O。进程被强杀、解释器退出或进程级内存故障需要 operator 的独立失败回执，不能由这些函数保证完整 Python finally。

## 只需新增的有限资格设计，尚未编写或执行

资格只覆盖这次新增边界，不重跑原科学或旧数组 suite：

- F16 normal/subnormal/正负零/最小与最大 finite 的独立已知 bit oracle；F16/F32 非有限拒绝。包含人工计算例子 `0x0001 → 0x33800000`、`0x03ff → 0x387fc000`、`0x0400 → 0x38800000`、`0x7bff → 0x477fe000` 与符号位。
- 小型合成 header 对重复 key、dtype、rank/维数、overlap/hole、越界、两个 target shape、完整 roster 的拒绝。仅直接调用格式函数；不得为让 synthetic 文件通过而替换真实 checkpoint SHA。
- stdlib 构造的三成员小 patch 与独立 NPY 预期，核 canonical writer 接口；每个字段/大小/偏移/CRC/EOF/非有限/signed-zero 的最小负控制进入实际解析分支。完整既定 parent SHA 不可改成 synthetic 值后冒称真实接受。
- 参数 pin/新旧候选 lineage 的入口拒绝、short read/普通异常/close 错误的部分 trace。若为故障注入使用 mock，结果须明确为故障注入，不称实际全文件读取成功。

全部资格仍待源码与协议审阅、独立授权；本包没有测试通过数，也没有测得执行成本。

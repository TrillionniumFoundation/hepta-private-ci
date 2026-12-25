# Exact-latent SOCP V1：依赖前置失败记录

本次唯一正式运行没有进入任何数学案例。冻结 source commit 为 `032e6bc920dbe1d3811bfc7d98e325ec35ebd568`，manifest SHA256 为 `28ec32abb6560d8e91133923488c0adffab8c3ea6570331b9c0ae3e8dd438c5c`。

## 真实结果

- 状态：`preflight_failed`；异常：`ModuleNotFoundError: No module named 'cffi'`；进程 exit 2。
- Solver 调用 0，已执行案例 0，未执行案例 12。案例层面是 0 通过 / 0 数值失败 / 12 未执行；整体资格没有通过。
- 未修改数学源码、冻结协议或验收阈值，未更换 solver，未补装系统依赖，未执行模型训练或旧 V3。
- 官方 Clarabel 0.11.1 wheel 已下载并核对 SHA256，按原 runner 解包到新 output/vendor。执行在导入 cffi 时停止，尚未导入 Clarabel 或开始 case 循环。
- 没有 NPZ 数值分片。因此不能将后续文件完整性审查称为已完成 SOCP 数值资格或保存数组数值复算。

## 独立只读审查

独立标准库审查工具不导入本包、NumPy、SciPy 或 Clarabel，不求解优化问题。47 项检查全部通过，31 个读取文件前后 SHA256 均相同。检查包括：原始 stdout 与 summary 一致、12 个 case 目录及全部 NPZ 均不存在、全部冻结源身份、wheel 与每个 vendor 解包文件逐字节一致、METADATA 确认 cffi 是真实依赖、完整持久化输出及成本字段。

该结果证明失败记录和文件身份一致，不能代替尚未执行的 12 例数学资格。

## 费用与执行身份

| 项目 | 结果 |
|---|---|
| 源准备 / 下载 job | `1a28cf83c6a-774e-7902` |
| 唯一正式 runner job | `1a28cf98e3c-774e-790d` |
| 只读审查 job | `1a28cfbee1d-774e-791f` |
| 源提取、AST、wheel 下载及准备回执 wall | 67.241955428 s |
| 其中 wheel 下载 | 3.873404439 s |
| runner main 内部 wall，含失败 summary 落盘 | 0.015051792 s |
| 提交至远端终态时间窗口 | 4.404 s |
| 只读审查及完整压缩归档 wall | 0.284294586 s |
| 资源限制 | 每进程 1 CPU、1 GiB、600 s |
| 所有检查前后的冻结源 / 协议 | 未变 |

runner 内部 wall 不包含解释器启动、模块初始导入、工具网络传输或此前源准备。远端提交至终态窗口也不是纯计算时间。以上均不可用来宣称训练速度优势。

## 完整原件归档

ROG 原始根目录：

`/tmp/hepta-exact-latent-socp-20261219-b963-032e6bc9`

归档 `exact_latent_socp_v1_failure.tar.gz`：2,353,913 bytes，34 个成员，SHA256：

`2f8e0f2daf9dde3d88a48bd84171d7bd8a7ad3810ecab3a2e8027a10ca0523a1`

包含官方原 wheel、全部解包 vendor 文件、冻结源、准备和运行回执、原始 stdout/stderr、只读审查工具与报告。归档没有修改原件字节；tar header 的时间和权限为归档可重复性而规范化。原件和失败 output 继续保留在独立 ROG 目录。

## 后续边界

后续仅准备独立 ENVIRONMENT_V2，固定官方 cffi 2.0.0 的 CPython 3.14 Linux x86_64 wheel 和 pycparser 2.23 wheel，补齐明确声明的依赖。数学 14 文件、原 manifest、12 个案例及阈值继续原样保留。新 vendor 和新 qualification_v2 目录要有单独冻结发布及执行记录。由于本次没有任何 case 执行，补齐依赖不会利用数学案例结果选参数。

# 六对整数界限、参数接口和 Colab 导入诊断

## 本轮已完成

六对整数 LayerNorm 核已完成首次有界合成资格，原输出保留在 `core/actual_v1/`。10 组控制、31 次 API 入口中，7 次返回及 24 次预期拒绝全部符合冻结协议。单个 owned child 正常 exit 0，完整 wait4 CPU 为 0.16993599999999998 s，wall 为 0.19005173900222871 s，峰值 RSS 为 13056 KiB；无 kill、超时、日志超限或累计错误。测试内部的 self CPU 是这一子进程成本的子范围，不能再次相加。

资格使用 source freeze `4642ac43cf1129d2abceabee245736791cd72d60e6b70f788372a33a1503643c`。核心、测试、cleanup 与原 V1 相同；operator 的唯一源码修订把已返回字节的记账移至 read 返回后，以保留后续 close 失败前的实际工作。原 V1 未执行并保留，修订差分附在本包。父进程 CPU 0.012531960999999994 s、wall 0.19767193600273458 s 截止于最终 receipt 序列化之前；不能当作整个 operator 退出后的完整成本。Reader 明确读取 176870 B，14 次读取均完成；该数不含解释器隐式读取、输出写入或物理块设备 I/O。

## 数学接口与范围

输入为四份有限、little-endian F32 字节：三行父权重、三行候选权重、gamma、beta，总 4096 B。源码先精确按位转为整数，再形成权重差；按固定六对计算 A、C 和整数平方根。输出 M 的区间为 [L,U]/2^298，区间宽度最多 2^-298，理想 softmax 的双向条件 KL 均受 U²/2^599 控制。七个成功 fixture 包括非零 beta、均值投影、平方与非平方根、signed zero，以及触及 1128 位平方上界的最大有限 F32 情况。

该资格验证有限合成用例和实现边界。实际 checkpoint 身份、body、全部 50301 条 outside rows、head bias 不变性仍需外部核验；`scope_evidence_verified_by_core=false` 和 `native_population_KL_guarantee=false` 保持原值。全前缀 native 舍入误差 eta 尚未闭合，不能由上述合成结果补出。

此前提交的 sharp KL 函数 Phi 及安全逆阈值仍可与此整数 M 上界组合。当前包没有执行 Phi、逆函数或真实参数界，不重复其资格。有限二次界是本核直接返回的结论。

## 新 KL 参数取得接口

`parameter_adapter/` 包含三个经根节点全文读取、独立 peer 复核的 stdlib 模块。它们计划以同一 fd 流完整核验固定 28143920 B checkpoint 的 SHA，仅捕获两个 LayerNorm tensor，精确提升 F16 或保留 F32；再从新 KL 的三成员补丁取得父行与候选行。4096 B 是返回参数缓冲区，三输入文件总返回/hash 字节上界为 28164106 B。

这些模块尚未执行资格或 actual。新的合成资格正在独立准备。实际取得还需要：已存在且可读取的原 SHA checkpoint 路径，新 KL manifest/patch/candidate rows 三个已封存外部 pin，以及完整不变性证据。原科学源的 cache 路径和结果中的哈希记录不能证明参数副本在云释放后仍可取得。本接口没有隐藏下载或旧候选回退。

## Colab 正常启动条件诊断

`colab_import_v2r1/` 保存本次唯一 import-only 诊断源码、修订和公共终态。job `1a2cd0e604c-13a23-51d1` 正常 exit 0，stdout 520 B、stderr 0，完整、持久且已确认发布。两项目标 `colab_cli.client` 和 `google.auth.transport.requests` 均成功导入；normal flags、环境清理、release 路径插入及五个源码 pin 前后检查全部通过。

此诊断只修正了 V1 与正常启动条件之间的已知差异，保持 V1 广泛的凭据目录禁止读取范围。没有认证、provider 或模型调用。进程自测 CPU 1.080678 s user + 0.085521 s system、峰值 RSS 63468 KiB，均为最后序列化前快照；sanitizer body 到最后快照为 2.373950957 s。单独完整外层进程 CPU/wall 尚无测量，公共结果中保留 null。

前两次正常 plan 的 `dependency_missing / backend_construction` 原失败保持不变。关键直接导入通过，将后续排查指向 Backend 构造链中的晚调用；不能据此宣称账户认证或 Colab 计算已恢复。

## 持续中的依赖

新 KL 科学请求仍未 execute，新的真实数组独立 audit 也未执行。PR 766 的 native 原路径已新观察为 success，原 Worker formal gate 的失败仍保留，Rust 检查仍进行中；没有据此合并或部署。原 HIA source job 的未知状态也保持未知，没有重复运行。

本包作为新目录追加，保留并发提交 `a37ba1f7efaf38a2def20e82a9307803f1d27209`。该提交的物理 ridge 对偶界正在独立源码审阅中，本包不把它计作本轮原创执行。

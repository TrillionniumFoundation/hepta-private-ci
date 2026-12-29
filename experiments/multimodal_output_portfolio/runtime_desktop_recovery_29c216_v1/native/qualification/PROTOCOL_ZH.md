# 新构建数值 worker：固定六命令资格

本包只准备源码。作者未导入候选、未调用数值 worker、未运行有理对照；首次实际由 root 独占。它与新 F → NDU → R 的实际 N2 运行分开，不重复旧大型模型资格。

## 固定定义与对照

`qualify_worker.py` 在 V1R2 独立修订 Row B 与调用前 wire-domain 门；旧资格完整原件保留；`native_c0_client.py` 逐字继承实际旧 GC 依赖，保留原线协议、真实 handle、全部请求/返回及 DENY_ALL 作用域。候选二进制必须是输入绑定指定的真实文件。新 build 不冒称旧 `45713b4f…` 文件，也不据两例声称一般 IEEE 等价。

固定两行 `(w−, w+, x−, x+, u−, u+)`：

| 行 | 输入 | `(mean_x, mean_u, C, cross, z)` |
|---|---|---|
| A | `(1/2,1/2,−1,1,1/4,3/4)` | `(0,1/2,1,1/4,1/4)` |
| B | `(3/4,1/4,−1,3,1/4,3/4)` | `(0,3/8,3,3/8,1/8)` |

原正权精确归一后，`z=(u+−u−)/(x+−x−)`；这两行 `mean_x=0`。同一个真实 LINEARIZE 返回送给一次 VJP，种子固定 `(mean_bar,z_bar)=(1,1)`。

| 行 | `(bar_w−,bar_w+,bar_x−,bar_x+,bar_u−,bar_u+,bar_duration)` |
|---|---|
| A | `(−1/4,1/4,1/8,−1/8,0,1,0)` |
| B | `(−1/8,3/8,1/32,−1/32,1/2,1/2,0)` |

依据是 `∂mean_u/∂w_i=(u_i−mean_u)/(w−+w+)`、`∂z/∂x−=Δu/d²`、`∂z/∂x+=−Δu/d²`、`∂z/∂u−=−1/d`、`∂z/∂u+=1/d`。duration 按原 Increment convention 为 0。每行五个 primal 字段和七个 VJP 字段，共 24 个固定字段。对有限 F64 返回用 `Fraction.from_float` 精确解释后检查绝对误差不超过 `2^-40`。这是预声明经验兼容门，不是非零 tanh、三次逆或统一误差资格。

## 唯一调用矩阵与保全

仅 `HELLO + 2 LINEARIZE + 2 VJP + QUIT = 6` 个真实命令，两个真实上下文。15 个原 native callback（12 个 wire 请求/返回、2 个启动、1 个终结）均先完整保全。资格自身另保存协议、四对函数请求/返回、24 个检查、完整结论；成功路径恰好 49 个有序记录。所有数值返回在检查前保存；失败保留已完成前缀，禁止自动改输入、换容差或重跑。

JSON 明确区分原 tuple/list。所有普通 float 都按完整大端 binary64 字保存，包含计时；Fraction 保存完整十进制分子/分母。捕获层不把 float 当成严格有理计算输入，也不丢弃原非有限字；原 client 在语义层拒绝非有限 native 数值，wire 原文仍在。

每个记录 create-only，文件 fsync、父目录 fsync、全字读回成功后才发 durable ACK。记录最多 64 件、各 64 KiB；全部文件最多 256 件、各 1 MiB、未压缩总量 8 MiB。ZIP 使用 STORED，不借压缩率：256 个单层/两层受控短文件名，局部与中央头开销小于 1 MiB，完整 ZIP 上限 9 MiB。归档逐成员 SHA/CRC/EOF 读回；ARCHIVE_REPORT 与 RECEIPT 是归档外控制原件。

## 资源与绝对截止

单父进程一个允许 CPU，AS 512 MiB，CPU soft/hard 30/35 秒；原数值子进程继续 20/25 秒 CPU、128 MiB AS、每命令 5 秒/累积 I/O 60 秒原限制。父工作最多 40 秒，关闭最多 20 秒；唯一关闭截止为 `min(entry+60, math_end_or_timeout+20)`。工作 handler 先武装不可捕获 `_exit(124)`，再抛超时；截止保持至最后 stdout flush/`os._exit`，不经正常解释器析构。root normal 上限 90 秒，前置可用磁盘至少 64 MiB。

这些是硬门，不是耗时预测。硬 CPU、绝对截止、OOM、存储失败时仅保证此前 ACK 的 durable 前缀，不能保证完整 ZIP/receipt。已有失败不得删除或改成成功。此源不证明全局历史首跑，也不要求伪造不存在断言。

## 运行方式与后续准入

root 先将完整源码原字装入独立物理目录，填实际绑定（模板默认未授权），核完整 source SHA。入口为：

```text
<actual-python> source/run_once.py --root <physical-source-root> --source-sha <whole-MF-SHA> --binding <actual-absolute-binding.json> --binding-sha <whole-binding-SHA> --output <new-absolute-output>
```

`-I` 可用：入口显式加入自己的 source 目录。工作 key 固定 `ndu-encoder-gc-worker-six-29c21622-v1r2`，不可复用已启动目录。正常成功只表示上述有限功能矩阵完成；新的 native admission 仍由 root 根据真实 normal、完整源码/build、binary 和原件读回另写。它不自动授权 NDU、模型、目标或 R 执行。

## 历史 V1R1 部署修订与已发生失败（历史陈述）

V1 job `1a2bc53489a-49c7-75c3` 的首次实际 exit1，完整 stdout80/stderr0；在读候选 binary 的单链接门处拒绝，0 records、0 native calls。此为 root 已报告的实际部署失败，不能称数值资格失败或通过。V1 源码/归档保持原字。

本修订不放宽 `st_nlink==1`，不改两行、24字段、2^-40、49记录、CPU/AS/wall 或原 client。root 将 Cargo 成品原字复制到独立 `runtime_binary/ndu-finite-law-numeric` 后另验单链接，SHA仍 `9f2eaa5454f73f8e833703f341d7b01151bfbf0e801f8f9594c3562e76e9b291`、590392 B。唯一运行 key/namespace 改为 `ndu-encoder-gc-worker-six-29c21622-v1r1`，不复用失败 V1 目录。实际复制/新 normal/结果仍由 root 取得；本修订作者0候选执行。

## V1R2：合法 wire 输入与完整数学边界

V1R1 唯一实际 job `1a2bc58df7e-49c7-76a6` 已 exit1、保留31条记录：命令4 Row B 被真实 Rust `FixedInteriorLaw` 拒绝。旧 `(2,1,−1,2,1/4,3/4)` 的一般正权归一数学并未满足这个固定 worker 的输入域。本版保留旧源/完整源码归档/原审阅及失败事实，不把旧资格重标成功，不修改 worker。

实际 Rust 源完整保留于 `provenance/ndu-finite-law-numeric.original.rs`。它逐字要求有限 F64、`p∈[1/16,15/16]`、`bits(q)=bits(1.0-p)`、`xm<0<xp`、两 child 在原 F64 `[-.35,1]` 内。新 `_wire_domain` 在每行 LINEARIZE 之前保存完整输入词、预期补权词、全部门判断到原 request 记录，再拒绝不合法输入；这两项准入不增加 wire 或记录数量。native 自己的协方差/样本/残差门仍权威，未被绕过。

新的 dyadic Row B 满足上述域。手推：`mean_x=−3/4+3/4=0`，`mean_u=3/16+3/16=3/8`，`C=3/4+9/4=3`，`cross=−3/16+9/16=3/8`，`d=4`，`z=(1/2)/4=1/8`。raw-weight VJP 对应底层归一映射在正权开放域的偏导；wire 仅在归一子域接受 primal，不等于允许分别改变 q、p 再发送不归一 LINEARIZE。若 p 是模型参数，规范路径 `q=1-p` 的两条权重链合为 `bar_p−bar_q`；原标准化 increment 依赖 p 的链还必须相加。独立 q/p partial 的返回语义与受限 wire 输入域因此不矛盾。

24个数学字段、`2^-40`、六命令、两个真实 context、49完整记录、所有资源/单链接门均保持。client 逐字原版；runner 仅 KEY 变为 `ndu-encoder-gc-worker-six-29c21622-v1r2`。本次无候选调用；实际结果由 root 取得，不预报通过。

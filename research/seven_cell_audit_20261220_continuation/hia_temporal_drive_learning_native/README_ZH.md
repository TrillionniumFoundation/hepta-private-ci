# 原生共享 drive 学习闭环：固定 32 轮资格切片

## 已完成的能力和范围

本切片在真实 B3 编译产物上闭合：
**前向状态 → 终端平方损失及伴随 → 时间反向 VJP → 共享 drive 梯度累加及更新 → 下一轮前向**。

λ=1、ω=1/2、时间 ticks=[64,128,64,256]、目标 (1/8,-1/16)、学习率 1/2、零初态、零初始 drive 和 32 轮均在执行前固定。
合同于 Git 提交 `94af7e86b3cd86ae6a217aca19eb4645d5b4a128` 发布。
仅学习两个 Q12 drive 坐标；固定阻尼、旋转参数和时序。每轮从零状态运行四步。

这是一个有界线性组件的学习 fixture。它证明上述数值链确实可在 HIA 原生产物之间运行，
不证明泛化、七类细胞协作、现实预测收益或 RSI，也没有接入 durable adoption 或更改运行服务。

## 编译和运行结果

| 项目 | 已保存结果 |
|---|---:|
| 更新轮数 | 32 |
| 科学原生调用 | 325 |
| 控制原生调用 | 34 |
| 科学前向 / 损失伴随 / VJP / 更新 | 132 / 33 / 128 / 32 |
| 初始实际损失 | 5/512 = 0.009765625 |
| 最终实际损失 | 2069729/35184372088832 ≈ 5.882523624×10⁻⁸ |
| 最终 Q12 drive 整数 | [534, -538] |
| 参数发生变化 / 实际严格下降 | 18 / 18 |
| 实际损失不增的更新 | 32 |
| 保守误差界预先保证实际严格下降的更新 | 15 |
| 编译四模块墙钟时间 | 243,667,956 ns |
| 验证进程墙钟 / CPU 时间 | 28,486,367 / 28,487,331 ns |
| 359 次原生入口累计计时，含 ctypes | 395,490 ns |
| 验证进程峰值 RSS | 23,124 KiB |

第 18 次更新后落在当前 Q12 更新的量化平台，其余 14 轮参数不变。
没有因平台期调整步长、目标、初值或轮数。上述计时是本次调用成本收据，不是与其他执行方式的速度比较。

## 实际数据流与 ABI

旧 `temporal_be_q24.hepta` 和 `temporal_be_vjp_q16.hepta` 按已验收源码逐字节复制。
新增 `terminal_loss_adjoint_q16` 从终端 Q24 状态生成 Q16 伴随和精确整数平方距离；
新增 `shared_drive_update_q12` 累加最多 16 个旧 VJP 输出帧中的两个 drive 梯度，
使用有界 i64 累加和既有最近舍入，再产出下一组 Q12 drive。

四个入口均为 `f0(readbuf, mutbuf, mutbuf) -> u32`；
ctypes 声明严格使用 `c_uint32`。成功状态为实际输出字节数。
非法输入返回 0xffffffff；候选更新越过 drive 半径 1/4 返回 0xfffffffe（HOLD）。
拒绝路径保持所有缓冲及前后 guards 不变，不做静默 clip。

宿主按字节传递 loss 的伴随、VJP 的前一时刻伴随、完整 VJP 帧和更新后的 drive。
Python 的独立整数 / Fraction 解仅用来核对，不回填或替换这些原生数值输出。

控制中 15 个非法输入和 2 个域外候选均无写拒绝。
正负舍入中点、精确抵消、M=16、损失域边界，以及 δ=0 的完整前向—反向—更新链均有独立保存的记录。
有限控制集不等于整个输入空间的穷举证明；整数溢出闭包和数值误差由合同中的解析范围另外约束。

## 误差和下降的判据

旧 VJP 先舍入 Q16 β，再舍入 Q16 δβ；本切片按这两次舍入建立界。
最终前向状态误差上界为 13/(6·2²⁴)；
全时序共享梯度误差上界为 925439/7549747200；
包括 Q12 参数更新舍入的有效梯度误差上界为 4611839/7549747200。

解析平滑损失与实际量化前向损失分别计算。
两者的统一差距上界为 1022361769/20266198323167232。
只有解析下降下界超过该差距的两倍时，才把该轮记为“界保证实际下降”。
每轮保留 exact Fraction 比较；十进制浮点上界向上舍入，只作显示。

执行前发现旧设计 JSON 经 JavaScript Number 往返导致大整数分母和部分界显示失真，
已在运行任何新核之前修复为十进制字符串和向上舍入显示。
`preflight_rejected/` 与 `PREFLIGHT_CORRECTION.json` 保留该前缀；数学协议、32 轮和目标未改变。
本次原生构建及闭环执行各一次成功，没有隐藏失败重跑。

## 复现与文件

`evidence_v1/shared_drive_native_complete.zip` 包含源快照、四个 HIA 模块、
真实编译收据与 .o/.so、所有 before/after 缓冲 trace、32 轮有理检查、
固定 compiler 的 254 文件导出及成功 B3 自举目录。ZIP 中的 manifest 校验全部 payload。

在 Linux x86_64 解压后，选择两个尚不存在的输出目录：
```bash
python3 -B source/build.py --compiler-root compiler_source \
  --bootstrap compiler_bootstrap_round3/B3.image.bin \
  --recovery-receipt compiler_bootstrap_round3/RECOVERY_BUILD_RESULT.json \
  --output fresh-build
python3 -B source/verify_loop.py --build fresh-build --output fresh-evidence
```

复现会新增调用和成本；已保存原结果不应被覆盖。
仅审计现有证据时读取 `NATIVE_TRACE.jsonl`、`LEARNING_TRACE.jsonl` 和哈希即可，
不必重新执行原生库。运行路径中的 ROG 绝对目录是原执行收据，命令行支持新的绝对或相对目录。

关键 SHA256：

- RESULT：e723bc2ef9c7b434cc1a37fdb396d910fd4b50e2e32777920a91da87ee061cb1
- SOURCE_MANIFEST：c3dcc059c3cc61a603a388aef387addf2590e3112e1467d94e602857232e4521
- BUILD_RESULT：6f4ab976983727604dfc35cbd0488075e803099e8ca67f2cd3b35b117a296da8
- B3：8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a

固定编译器仓库为 TrillionniumFoundation/Hepta，提交 ef784f65c50bcc3c72ffffbb715caadcf0f96b44。
构建前后核对全部编译器文件、B3、学习源和四个库的字节身份。
RUN_MANIFEST.json 记录本次任务与文件清单；完整数据从 ROG 持久目录按原字节导出。

# HIA MM 原生严格接受核：LT 实际结果与范围

本次原始 GitHub Actions run 53254162237，attempt 1，job 164918063753，在源提交 758d9dbe16df7f6c0e2bb0d8fd2d119a340f0379 上完成，原验证步骤和 artifact 留存均成功。
相对原 run 53252498090，算法改动仅为最后一项无符号比较 A>B 写成 B<A；17 项 checked addition、5 个 u64 参数、严格 bool 接受和溢出 trap 行为相同。owner 只更新 Core 字节散列。
原失败实际和其第五义务 timeout 已完整保留；本结果对应新 Core、新 object 和新 ELF，不回写旧 ELF 的证明状态。

## 实际观察

原 45 秒总 solver 预算未变；五个证明义务返回 sat、unsat、unsat、unsat、unsat，分别对应非空调用前提、机器内存界、SysV 栈/保存约束、终态覆盖、最终镜像与 Core 返回/终止及调用者字节一致性。
证明总耗时 0.087416572 秒，第五义务 0.015216717 秒；owner 总耗时 2.860830099 秒。这是本次资格实际，不构成跨机器性能基准。
12 次原生 runner 进入均有确认子进程和终态：8 次正常返回 bool，4 次算术溢出由 SIGABRT 终止。
正常 bool 依次为 true、false、false、true、false、true、false、false，涵盖真实保存案例、严格等号和正负一整数余量。
完整证据含 51 件原始 artifact，展开 281528 B；ZIP 为 74398 B，SHA256 55f7a58f356b1dbf1c413f8f42f6be3e053928ccc62399fe73de6a9f7ac03508。
逐件 packet 为 315128 B，SHA256 7ae468d8ad8f05fb5dab9530bc67a336cb5d53215ff97cd07051377636476c3b；原 Git blob c8d8d3563397c94f3aeb28c03d031f3eaf62ce45。
40002 字符的原始 job log 同时保存；CI 原生 API 仅返回流散列和结构化报告，没有逐子进程原始 stdout/stderr 字节，不能声称该未返回内容已留存。

## 独立保存数据接合

根节点在原 51 件数据上执行一次独立 reader，actual 1752dc exit 0。它没有导入 HIA，也没有重新调用 solver、native 或模型。
逐件字节/散列、367 件 compiler/verifier 源前后、proof 的五份 SMT 和结果、object/ELF/Core 绑定、12 个原始 intent 和结果均接合。
整数 oracle 对每个输入独立重建 15M+2Q 两侧以及 deduction，检查 8 个 bool 和 4 个真实溢出；全程使用 Python 整数，未将 u64 经 JavaScript 浮点舍入。
同原失败比较，compiler、checker、Z3 binding/library、资源限制及 367 件源完全相同；前四查询散列相同，第五查询由等价末比较表示改变。
独立结果 1625 B，SHA256 5c22a3659b1f6a8a3dd83004b0a487e0b419b1a518a0bd2fa6625bcd762e3f70。完整 reader、结果和原调用记录作为同一交付的下一审阅单元发布。

## 仍须明确的接合边界

本次证明针对固定 Python 模型、受支持的 x86-64/SysV ABI 和真实生成镜像；不是全硬件、全 HIA 后端或完整自举系统证明。
本次没有模型训练、反向传播、参数更新或 policy activation；它实现的是上游保守 NDU 比较已经绑定后的原生严格整数接受核。
原 x230 四个 UNKNOWN 操作仍保持原状态；新的 CI 不能恢复它们。
自适应 η/λ 的同核绑定、有限坐标无 BP 控制器的实际资格和真实 owner/费用 producer 接线，继续单独推进。

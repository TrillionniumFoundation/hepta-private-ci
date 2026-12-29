# 451：真实 Runtime 接口通过，fresh hard-NDU/FD 源码进入执行

## 已完成的 Runtime 接入

有界数值 worker V4 的完整源归档为 745,924 字节、226 成员。root 逐字核对了 57 个真实 main 类型文件、136 个原科学源文件（含 manifest）与两个此前已编译的 Rust 合同。主审发现的强制 Emit 日志概率 `−∞` 问题已修正：普通数组仍要求 finite，只有 `log_policy` 可以按同索引 `policy==0` 的精确掩码保留 `−∞`，并保存原始字节与配对数组身份。

实际进程 `1a2b5a3cfe9-d253-39489` 成功退出 0，日志完整持久化为 256/0 字节。真实 Rust 编译与 17 项 artifact/process/类型接口测试全部通过；Cargo 阶段耗时 13.440279513131827 秒。测试包括真实 CAS 解析、实际 child 与回执、失败/超时/不完整输出、重复 key，以及 7 个日志概率域案例。root 已直接核对完整 Cargo stdout/stderr 和 RESULT。这些测试没有执行新的 NDU 科学后端，不代表完整 main CI 或 HIA 浮点后端完成。完整接口归档的最终交付另行核验。

## 将执行的 hard-NDU 链

独立 profile 固定为 88 个科学源文件、6 个执行器文件，packet 为 942,478 字节。root 读完新数学/伴随/保全/监督入口，核对原 72 份文件与 manifest，并对 70 个 Python 文件进行仅 AST 检查，没有提前导入候选或运行实验。

首轮固定重新计算 5 个递归 NDU primal，只在基点执行一次 72 参数 actor reverse，其余四个 primal 构成两个预定中心差分方向。共 100 个 fresh native LINEARIZE、20 个 VJP、零参数更新、零重新生成、零新目标读取。步长 `2^-12`，绝对/相对容限 `2^-24`/`2^-16`，最小解析信号 `2^-24` 均在运行前固定。每个实际请求/返回必须保存并完整读回。

它要闭合真实硬收益进入递归 NDU 的伴随接口。固定输出上的无收益结论已有独立证明；FD 通过不等于模型能力提高。首轮科学执行在本提交之后，结果随后另行保全。

## 新推导：继续生成的可检验条件

新增文档区分随机抽取动作与同时配置四种资源。对于当前隐式 C0，令 Emit 值为 `E`、继续费为 `h`，且 `F(v)=(1+rho)v+kappa*v³=m−A*tanh²(z)`。在非负 `rho,kappa` 下，继续动作严格优于 Emit，当且仅当 `m>F(E+h)+A*tanh²(z)`。文档进一步推导固定探索概率的收益阈值，以及把 unit-clock C0 解释为连续 NDU 所需的步长、driver 与 Brownian 增量缩放。这是直接数学条件，没有新增经验收益宣称。

共享文本头的真实训练另行推进。其首轮要求同一输入在全部路径实现相同改进文本，因此仍有同 owner 静态支配；实验将验证硬质量与静态基线能否提高。有用 continuation 需要路径特有生成改进、真实模态操作或测得的费用改善。

## 证据位置与边界

- `runtime_hia_main_integration_20261226/bounded_numeric_worker_v4/`：完整 source、源归档、直接 normal/Cargo 原件和 root 主审。
- `hard_output_recursive_ndu_20261227/executable_profile_v1/`：固定 hard-NDU/FD 全部 source、执行器与 root 主审。
- `research_formulation_20261227/continuation_criterion_v1/`：继续条件、floor 与时间单位推导。

原始 G 失败状态保留。hard-NDU 实际结果、数值 worker 实际调度、硬头训练、四模态资源控制和未见输入收益分别验收，当前不声明全部 blocker 闭合。

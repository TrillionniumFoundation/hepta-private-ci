# Smooth moving-boundary / release-time FIFO proof candidate

本目录是待主审的纯数学与代码语义交付，尚无新可执行程序、资格或结果。当前连续 profile 仅为建议身份：
hepta.hcsn.smooth-moving-frame.fifo.release-time.v1。

## 已推导的具体结论

1. 平移 y=x−b 将漂移变为 μ−b'；固定 L 意味着左右两端一起移动。
2. active / refractory / permanent escape 的通量账本给出总质量守恒。
3. 固定物理 tau 的 age 方程与 method of steps；正 tau 排除有限时无限 reset。
4. 一般移动路径使用两时刻 killed kernel / Volterra，不使用冻结 Laplace 商。
5. 参数切向有 gamma delta−I z_theta delta'；固定参考区间端点条件为零，实验室 shape derivative 端点条件不同。
6. 移动 reset 的 tangent 一般跳跃：[v]=I z_theta/D，不能假设全局 H1。
7. 原代码实际使用 release 时刻的新边界 frame；可变物理 reset 尚未进入旧 API。
8. 原 boundary sigmoid/relaxation 结构对已存在的连续闭环给出边界区间不变量，但不自行证明闭环适定性。

THEORY_ZH.md 是完整证明及条件。SOURCE_SEMANTICS_ZH.md 逐项对照真实 Rust/full400 时钟、owner、读出与费用边界。QUALIFICATION_DESIGN_ZH.md 仅给下一项独立参考资格设计，执行代码、误差阈值、资源合同须另行冻结。

## 实际阅读和独审范围

SOURCE_BINDINGS.json 绑定固定 bd714104 commit 的 10 件完整原文，包含 bf8a50aa 原 law_step 与独立 frozen reference。全部真实读取，未 import/运行。

同伴只手推了单源界面/弱空间的窄式，未阅读本目录全文；未把该反馈标成整稿独审通过。其明确条件是 D 固定、空间连续漂移、reset 内部、jump 为右迹减左迹。主审和后续独立验收仍待进行。

## 操作范围与旧原件

新科学、ROG 连接、本地进程、原生 build/test、HIA、云请求、Git ref 更新：均 0。
只允许正常 Git 读取、文稿元数据 SHA/UTF-8 核验和创建不可变未挂分支 blob。没有重跑旧 FIFO / Rust / HIA 资格，也没有改写旧源码或失败记录。

本稿不声称 full400、moving-boundary nonlinear feedback、训练收敛、纯 HIA F64 或硬件收益已闭合。项目源/证明按 Git 项目归档例外交接；尚未声称保存新 Library 文件或本机文件。


## v2 证明修订

v1 六文件原文完整保留在 history/v1/。当前 THEORY 明确要求初态参数 C1、共同内部紧支撑及独立端点 kernel/差商的统一 L1 时间支配；演化空间改为 (H²∩H0¹)'，使用 Dirichlet Laplacian graph norm 及其 Hilbert 对偶强连续性。光滑 gauge / 线性势乘子的保域性另有证明。还补明 z_t−nu=r_t−mu。

这两处是正式 peer 初审指出的严格性修复；不是把 v1 的符号窄审升级为原全文已通过。逐点 jump/flux 仍限定固定分段、正则且兼容的时刻。当前 SOURCE_SEMANTICS、QUALIFICATION_DESIGN、SOURCE_BINDINGS 与 v1 逐字相同。没有新增数值资格、门槛或可执行源。

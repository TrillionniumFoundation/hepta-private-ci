# 实际联合 NDU / proper-risk 门的独立神经资格

本入口用于执行原 gate 尚缺的真实 3-mask 路径对照和一次完整 8-root / full-QQ
callback 资格。资格固定使用原 FIT fallback `cv_fixed_risk-seed202612091801`，
不根据后续确认或本次资格数值重新选择模型。它没有运行主统计门，没有 alpha
reservation，没有 capital 更新，也没有参数更新。

这是封存前的执行计划；封存时尚未运行本次神经资格，实际执行状态以独立
HeptaRuntime 原回执、完整结果与下载后读回为准。

## 已修复的两个执行阻断

第一，原 `gate_admission.admit` 用只支持 `files: {name: sha}` 的 verifier 读取
a733 数学包的 `files: [{path, bytes, sha256}]`，会抛出 `TypeError: unhashable
type: 'dict'`。新的 `manifest_validation.py` 要求调用者显式选两种 schema，
分别核完整成员集合、无别名/额外文件、每个 SHA，以及 list 格式中的 byte 数；
不改写原 manifest。11 个纯组件回归已执行，原 a733 的全部 11 个成员也按原
manifest 实际读回通过。这些检查没有调用神经模型。

第二，原 `gate_readback.native_root` 的内嵌 `visit` 在 gzip 语句将 `stream`
变成局部变量，遮蔽外层 issued-root 参数，第一条非根 core 检查会引用未赋值
局部变量。`native_readback_fork.py` 只将该 gzip 变量及紧接的 `json.load` 参数
改名为 `kernel_stream`。原文件保留在 `frozen_gate`，原/fork SHA 与精确两行
diff 分别见 `NATIVE_READBACK_FORK.json`、`.diff`。Python 闭包/局部名回归已执行；
实际媒体和 native interval 重算仍必须由本次正式神经资格验证。

所有原神经接线 16 文件、原数学 12 文件保留原字节，身份列在
`ORIGINAL_DEPENDENCIES.json`。新入口不调用旧 `gate_runner.main`，不 monkeypatch
任何原函数，也不切换到共同前向新 owner；本任务必须保持实际训练研究原先
已经固定的 **gradient-enabled numerical-v5** 数值生成 law。

## 一次性执行顺序

1. 精确验证新包、所有原数学/神经源、已完成 101-job / 960-update 原研究、
   固定 FIT selection、实际原同后端资格与资源。
2. 排他、fsync 创建 `ONE_SHOT_CLAIM.json`，先于任何新模型调用和 OS 资格 issue。
   该 claim 只属于工程/神经资格，完全没有占用统计 alpha family。相同路径不能
   再运行；失败后不换目录、不重抽、不修 source 后原地重放。
3. 使用原 `restore_pair` 恢复 incumbent 和固定 candidate，以及原 Adam/dual、
   完整 120-step 前缀；不做新 optimizer step。
4. 用原 `gate_parity.verify` 在 `[1,8,15]` 三个 mask 比较原树和显式 seed-map fork。
   该 mask 集合来自前序 RR 资格；本次对照 namespace 在新 protocol 中固定。
   完整 state/core/decoder/emission packet 和全部真实媒体必须相同。总计 6 次
   encoder、36 次 shared、12 次真实交付，均不进入统计资本。
5. 先写 `QUALIFICATION_FREEZE.json`，再只调用一次原 `issue_case` 的默认 OS 源。
   四棵完整 capped RR shape 及每条边/terminal 的 63-bit seeds 都先落盘；old/new
   使用相应共同随机输入，一个模型内四个 root 相互独立。合法 seed 相等不重抽。
6. 原 `NativeCallback` 完成两个模型的 8 个实际 root，之后才读取完整 Q。每棵
   树固定三次 shared 和 STOP；risk 使用四个独立 root 的固定 `(0,0,0)` 输出。
   没有用训练 RB score 替代真实 sampled-text/native-media risk。
7. 原 `evaluate_block` 计算完整 RR 区间及 PP/PQ/QQ；不创建或推进 Capital。
   用全部原文件和原 native 算术独立重算每个 terminal 的全部 Q pair、每个
   RR 节点、四个 designated 输出和 full QQ，并检查实际 operations 顺序。
8. 对实际 issue/block/日志的副本执行预先声明的来源、shape、seed coverage、
   target 时序负控。原件不被改写，不因此重跑 NN 或抽新 case。
9. 再核模型、Adam、`.grad`、全局 RNG、所有源和 claim 未变，保存全部原始文件
   inventory 后退出。

每个 callback 的完整人口由这**唯一**预抽 shape 决定：8–1000 次交付、24–1240
次 shared，encoder 恰 2 次；不会只保留完成的 root 子集。QQ 明确保留实际有限
Q 的全部 `|Q|²` 项，报告本次真实 atom 数。若这次 Q 恰只有一个 atom，本次
资格也只声称这一个实际支持集，不冒充全支持集的数值穷举。

## 固定候选与依赖

固定 candidate model SHA256 为
`c4b12b98227a5d59804e392fec378bfef3102b794a189bf4b099b24855b56e32`，
原 `FINAL.pt` SHA256 为
`d32f3e0b325222770d96528685ec67d237d40e46005b900539b154bf7d0dfef1`。
incumbent 为
`c6bdc0649541a2062f41470b7dc2501015db09d9390ebd3faf223fd96fd88966`。
完整 study、选择及分析 hash 保存在 `PROTOCOL.json`；原 FIT eligible 集合为空，
这里只保留其预先定义的 fallback proposal，不能称已经满足 risk cap。

模型/数据仍留在原 AI395。原准入要求 Python 3.14.4、Torch 2.13.0+rocm10.0.0、
NumPy 2.5.2、Pillow 12.3.0、CPU float64、线程 1、grad enabled。当前新 owner 的
Kaggle 资格属于另一个 source/environment/profile，不能替代这项同 law 准入。
`BACKEND_INPUTS.json` 给出完整已有依赖路径/身份，相邻
`observable-control-f5db/joint-gate-qualification-design/EXECUTION_COMMAND.json` 给出
正式 runner 的结构化 argv；启动前还需要 root 复核封存入口、资源与 claim。

资源门预留至少 8 GiB 可用内存、32 GiB 空闲磁盘、100,000 个空闲 inode；
callback 开始时至少还需 8 GiB 磁盘。平台包装限单进程、CPU quota 200%、内存
12 GiB、1800 秒 child timeout。它们是明确的运行上限/准入储备，不是科学证明
所有有限数值输入都能在此资源内完成。任何超时或失败都保留 issued case 和
全部实际前缀并停止，不替换种子。

## 后续主门必须重新冻结

`admit_qualification.admit_completed_qualification` 是只读前置函数：检查已固定
的成功结果 SHA、另行固定的原始 inventory SHA 及全部成员、源/model/backend 绑定、3-mask/8-root
人口、目标顺序及 full-QQ 读回。它自己没有运行主门或预留 alpha。

后续独立 primary runner 必须先调用该前置函数，再检查持久 alpha family，
形成包含资格 hash 的新 proposer history、新 FREEZE，之后产生全新 primary
issues。它复用本次已明确固定的 generation binding；更换数值 law、源、模型、
环境或 input law 需要新的资格，不能只修改 expected hashes 通过检查。

本次资格分数无论好坏都不能改变候选、tau=0、rho=13/20、L=4、原 2048-block
主门计划或其他参数。正式主门还没有执行，family alpha=1/20、候选支出
alpha/[j(j+1)] 的统计含义也没有被这一次有限神经资格证明或消费。

数值程序 totality、OS 创新独立性、原 target guard 对极少数合法等 seed 的
拒绝、固定三步到随机 STOP 的扩展以及自然语义泛化，均仍保持各自的已知边界。

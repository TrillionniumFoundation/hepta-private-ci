# Phase II 执行合同

当前状态：PREPARED_NOT_EXECUTED，等待 ROOT 实际 Torch 结果和全文审阅。输入模板不能执行；PROCESS.template 没有可直接派发请求。ROOT 是唯一 launcher 与 Git ref writer。

## 源码和复用范围

新源 optimize_two_stage_ndu.py 为 670 行 / 35,910 B，SHA256 4351c7679d29ad24cb0dee2fba729d13a5384792c2eedd0d2073e17f0da0f64d。首 8,999 B 与原 recursive_ndu_adjoint.py 完全相同。后续 driver 为新写文本，作者没有调用 AST、compile、import 或科学执行。

依赖原 index3 Torch caller（48,773 B，SHA1654ff…）作为只读保存目录解析器，仅调用 unpack_bundle、admit_catalog、masses。这些函数核完整原ZIP/成员、原32 κ、73叶物理quality、原public分组和baseline law。模块的 main、model.policy、Torch import 和所有生成器函数均不调用；原模块的合作预算不改。数据读取器的内部解析检查计数另列，不能混为新模型执行。

最终 exact 比较加载原 recursive_event_ndu.py（15,300 B，SHAf87083…），使用原 aggregate / inverse_interval / hvalue 与 BITS=80；不改变原100秒工作守卫。R.START 只设置一次，值为本 driver 的 START，使其覆盖之前的准备、梯度和优化阶段。driver START 在stdlib imports之后，报告不把该wall视为解释器出生总时长。

## 固定菜单

原 index3 唯一初值，两个profile各一次SLSQP，maxiter80、ftol1e−12。mean为同预算对照，implicit_cubic_q8over9为主目标。递归mean−variance仅作第三评估；三profile不相加或平均。

两阶段各4个相对第5动作的logit，共8自由度。softmax保证暂时的不可行优化提案仍是合法正law。数值P15约束后，返回点再作有理归一与必要的uniform射线修复。每个返回点仅预声明13个λ=1,…,1/4096。对每条0到λ的完整路径，所有32原质量二次式和24追加实施缓冲式均检查端点及区间内凸二次顶点。路径多项式ABC每profile只保存一次，各λ保存全部精确最小值和实际检查的顶点索引，避免重复大整数膨胀；独立读者可以完整重建每项判定。

γ固定为原τ/16，δ为原binary64 1e−10的精确值。γ是追加搜索/实施缓冲，原κ及费用没有调整。本轮不能宣称原全策略类最优。

每个profile从固定初值和合格射线菜单中按该profile的binary64值选择一次候选，再作精确NDU包围。不根据精确区间差异重新选择其它候选。其比较对象为：

- 原 index3 精确实数law；
- 原 Hamilton16 incumbent；
- 真实 Torch incumbent 的连续law；
- 真实 Torch index3 的连续law。

两候选加四参考共6个policy；每个独立报告原三个profile，总18个精确cohort、144个root、1152次原R.aggregate。mean/MV为精确有理递归，implicit为原80位包围。候选区间下端超过参考上端才报告严格改进。新F32实现、fine64执行、随机源成本与部署接受均为后继步骤。

## 实际 Torch 前门

ROOT 收到本次实际 Torch 的完整正常终态后，补齐 INPUT.json 的三个针：

- torch_result：真实 RESULT.json；
- torch_assessment：真实 QUALITY_AND_NDU.json；
- torch_normal：ROOT 对同一原作业终态及完整原件接收的记录。

ROOT 同时填写 root_normal_attestation，包含 original_operation_id、normal_terminal_observed=true、exit_code=0，以及上述三件完整SHA。此字段是ROOT对已观察工具结果的绑定，不是科学程序自行验证任意 H wire 的替代品；normal原文仍作为完整输入保存。

程序会核 RESULT 的正常完成、baseline_exact、固定460 B候选身份，以及continuous/fine64原32质量门；会核保存assessment公开filtration和原Q32净终值语义，再精确读取两份actual continuous完整leaf law。Hamilton16的实际成败原样保留，不重新定义旧动作分配。任何actual缺失或gate失败保持未绑定，不从PREPARED预填success。

## 工作界限和输出

Linux CPython3.12.16，-I -B -u，NumPy2.3.5 / SciPy1.17.0。与此前两阶段Phase I相同：工作CPU25 s / wall40 s，出版CPU28 s / wall43 s，RLIMIT_CPU30/31 s，AS512 MiB、FSIZE1 MiB、NOFILE64、CORE0，单核affinity、nice≥15、六线程环境为1、alarm45 s。无cgroup和独立外层watchdog。本次不是新增长时训练。

固定已知输入加自源1,029,915 B；尚有3件实际Torch原件待绑定。单输入≤2MiB、联合≤6MiB、stdin≤32KiB。八输出单件≤1MiB、联合≤4MiB，exclusive写、fsync、全字读回，manifest不含自身。只有正常exit0且八件完整、namespace和输入postimage都通过才是完整菜单结果。

失败会保存已经产生的prefix、原primary状态、计数和可写的结果；不得换初值、删除负结果、自动增加预算或以早期RESULT冒充正常终态。信号或原生写失败可能没有可封口的末件，必须以实际工具终态判别。检查计数不代表独立样本量。

作者本次只做源码与既有保存数据的读取、元数据身份核对、文本写入和不可变Git原字发布。新科学数值、SLSQP调用、模型调用均为零。

# 原始 log 词的严格质量界与当前 C0 不变区间检查

本次把动态 paid-NDU 递推所需的一项解析前提落实到了原始保存词：完整 action law 的 raw CE 质量偏移有严格上界。两个原始五项 action 行与一个两项 context 行全部通过；两套独立有理级数共作 24 个指数包围。当前八个 C0 行的系数、事件跨度、费用和单调区间条件也全部通过，180 个已保存终端收益标量属于 [0,1]。

## 实际结果

| 完整保存行 | raw zero-return 绝对值的严格有理上界，表中为近似显示 |
| --- | ---: |
| action 0 | 3.3364747182628806e-17 |
| action 1 | 4.745370815904722e-18 |
| context | 5.797617034615749e-18 |

完整有理数及每个词的两套包围见 `actual_v1/RESULT.json`。三行均严格小于所需阈值 1/250。质量区间显示成 binary64 时可能两端都显示为 1；保存的有理端点保留真实宽度，结果没有断言质量恰好等于 1。

主程序实际 exit 0，进程 CPU 0.118688251 秒、程序墙钟 0.13903009700152325 秒；输入与来源五件在运行前后逐字核对。正式请求、执行返回分别保存在 `NORMAL.json`、`EXECUTION.original.json`。八行前提及 180 个收益的重算也实际 exit 0，见 `COMMON_BOX_CHECK_EXECUTION.original.json`。这两次检查新增的是有限有理运算与保存数据校验，没有调用模型、codec、native 求解器或新的 J 端点。

## 为什么这项质量界是必要的

对原 raw CE，R(ell,v) = -log(sum_i exp(ell_i-eta*v_i))/eta。即使 log 词来自先归一再取 log 的 softmax，把保存的 binary64 词解释成精确实数后，M=sum_i exp(ell_i) 仍可能不等于 1。原目标满足 R(ell,v)=CE(exp(ell)/M,v)-log(M)/eta；不能忽略最后一项，也不能为了方便重新归一并改变原 J。

`source/log_mass.py` 给每个完整词的 exp 包围，经求和得到 M∈[L,H]。取 epsilon=max(|L-1|,|H-1|)，epsilon<1 时由积分界得到 |log M|≤epsilon/(1-epsilon)。所有门比较都使用精确 Fraction；过程不调用 exp/log，也不假定 libm 正确舍入。`THEOREM_ZH.md` 给出交错级数、外向平方及独立正项级数尾界的证明。

## 接入原 paid 递推的不变区间

固定父状态的两原子 C0 定义为

    a*y + kappa*y^3
      = w_minus*v_minus + w_plus*v_plus
        - A*tanh((v_plus-v_minus)/d)^2,

其中 a=1+rho，w 是原正权重归一后的值，d 是原保存增量跨度。在输入区间 [-7/20,1] 上，严格充分条件为

    min(w_minus,w_plus)*d^2 - 2*A*(27/20) > 0.

八个当前行逐项满足该条件，最小余量约 1.4987925189522437。`check_current_box_saved.py` 从原 binary64 字节重新生成精确分数，核对 a≥21/20、kappa≥1/50、A≥0、critic/flow P=1/2000、emit E∈[1/250,1/200]、refine R≤19/2000，以及 terminal fee=E+P。系数采用原 BEFORE 声明的 exact_one_plus_rho 语义。

若未来有限历史图的每个实际父状态也满足这些条件，且各 hard U∈[0,1]，则已支付 entry 的非根续值保持在 [-3/10,1]。归纳步骤如下：child V 减 flow P 后属于 [-601/2000,1999/2000]。C0 坐标单调性把最小值约束到相等的下角，此时 tanh 项为零。令 y0=-143/500，精确式

    (21/20)*y0 + (1/50)*y0^3 < -601/2000

保证实际逆根不小于 y0。再扣 refine、critic 和质量项最坏负偏移，得到

    y0 - 19/2000 - 1/2000 - 1/250 = -3/10.

上角 C0≤1999/2100；Stop 值≤1-E≤249/250。原 raw action CE 不超过候选最大值加 1/250，扣 critic 后至多 1999/2000<1。终端 U-E 自身也在该区间，故对任意有限深度归纳闭合。根的 common G 和第一次 entry 仍在原来的位置记账，不重复塞进后继状态。

此证明给出可用于逐父状态检查的条件；本次已执行实例只有原始两个观察的八行。它尚未生成或准入新的 H2 状态，也没有证明 IEEE 机器备份在全区间单调，更没有把单个共享参数网络扩大为可在各历史独立选控制的策略类。

## 文件与复核范围

`SOURCE_MANIFEST.json` 是首次实际执行前冻结的五件来源清单，SHA256 为 d6063d4bceea1337796cb5278eccebff06d264b0d23e824438c5c6b67ae32c70。该清单中的 new_actual:null 是冻结时状态，保持原字。后加的八行检查器、检查结果和本文由本目录发布清单另行覆盖。

原 BEFORE 为 22,143 字节 / 2f71388b73f5705b2bd9c851a42c01499158b78288323803bcdb7940290c5ede。实际质量界结果为 95,249 字节 / 9788affae2095d7a2255ad98ccee7374b0cfd0d117508e6bf771a4ed0dd30beb。另附原 `gc_objective` 全字以绑定 eta=4；资格程序不导入或运行该项目模块。

复核保存的八行可运行 `python -I -B check_current_box_saved.py`。首次质量资格程序使用一次性 create-only 输出目录；原 actual_v1 已存在时不会覆盖。重做资格须在明确的新运行目录保留新的来源和结果，不能覆盖此次实际记录。

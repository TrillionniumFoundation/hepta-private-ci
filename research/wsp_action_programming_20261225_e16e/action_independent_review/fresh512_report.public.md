# Fresh512 独立证据复核：完成

日期：2026-12-25。所有复核通过。本文仅描述已冻结的 15 个标签及全部结果，不选择候选、不改参数族。没有重新生成世界、抽样、拟合、执行 Actor 或 residual forward。

## 关键结果

- IID256、OOD256 和等权 pooled512 各保留 15 标签 × 2 laws，共 **90 个分布**。质量全部精确为 1；**540/540 个原始指标有理数身份哈希一致**。
- 原 pooled512 两种 law × 两个父基线的 **240/240 个预算布尔值一致**。额外计算 IID/OOD 的 **480 个精确预算判断**；原 statistics 只直接报告 pooled budgets，domain budgets 是本复核新增的描述性派生量。
- 12 个保存的 F64 参数向量全部逐字节匹配已冻结 development endpoint／maximum_NDU ray 数组，并通过精确半径检查。
- 512 个 PMF 文件均通过其成员 pin；共 15,360 个标签/law/世界记录，原记录的 13,966 次去重 policy-PMF 调用计数与保存动作身份一致。
- 原运行的 227,656 个物理状态、238,473 个 fee-augmented 状态、3,100,149 次单态 residual forward 计数与保存证据相符。原 fresh Actor 调用数与物理状态数相符；本复核 Actor 调用为 0。
- 本次复核 CPU **10.659357 秒**，峰值 RSS **51488 KiB**，硬限额 25 CPU 秒。此前 verifier 源码和 plan 已固定，第一次运行即通过。

## 冻结标签的结果，不进行选择

| Cohort | 两种 law、两个基线下均通过四预算的标签 |
|---|---|
| pooled512 | `teacher_support_adam__endpoint`；`teacher_support_adam__ray` |
| iid | `exact_fixed_eta_teacher`；`teacher_support_adam__ray`；`teacher_support_no_extra_features_adam__ray`；`teacher_support_no_extra_features_direct__ray` |
| ood | 无 |

其中 `exact_fixed_eta_teacher` 是参考控制，不是拟合/安装候选。**合并512通过不意味着 IID 与 OOD 各自通过。** OOD256 中没有任何冻结编辑标签同时通过两种 law 下相对 E6 与 zero159 的四项预算。

两个 direct teacher-support ray 在开发评估中的正结果没有完整延续到 fresh512：在 pooled512 下，`teacher_support_direct__ray` 与 `teacher_support_no_extra_features_direct__ray` 均通过 E6 比较，但不通过相对 zero159 的 CVaR 预算。原始 endpoint 的负结果与开发期结果均保留，未以本次结果重选或替换参数。

## 数学方法与精确一致性

独立方法先合并相同 loss 原子，用完整 CDF 选择满足 `F(t-) < 19/20 <= F(t)` 的左分位点，再计算 `CVaR95 = t + 20 sum p max(loss-t,0)`；同时检查原子并列的次梯度条件。没有调用原 evaluator 的风险实现，也没有采用原来的排序截取最差 5% 质量算法。

每个 cohort 内等权混合世界 PMF：IID 与 OOD 各除以 256；pooled512 除以 512，等价于两个 domain 混合各占一半。**pooled CVaR 不是两个 domain CVaR 的平均**。mean、calls、CVaR95、J、F_eta、eta_gap 均以精确 Fraction/公分母整数计算，比较原标量编码的 SHA-256，同时检查显示值与包围区间。

表中 P/F 顺序为 **mean 不降、CVaR 不升、calls 不升、J 严格升**，其中 `J=mean-CVaR95/4-calls/100`。小数只供展示，不参与预算判断。

## 抽样证据与历史排除

历史摘要集有 6,480 项，输入与保存副本字节一致。两个 domain 各有 256 个连续 proposal，合计 512；历史命中 0、peer collisions 0。保存公众世界逐一匹配各 domain 首 256 个非历史 proposal，未把已接受 peer 加入排除集合，未进行去重或替换。

本次没有实际 peer 碰撞事件，因此不能把零碰撞写成“已实验覆盖碰撞分支”；校验的是固定规则、已保存完整序列及源码身份。一个 entropy tape 的长度和哈希及调用声明一致，没有 RNG 重放。哈希不证明操作系统熵质量或真实调用时间顺序。

## Paired inference 与保存 bootstrap 证据

- 96/96 个 paired empirical 差值身份哈希一致。
- 192/192 个 Hoeffding radius/lower 标量身份哈希一致，96/96 个 simultaneous 标记一致；其中 8 项标记为正。这些标记属于各自的 mean 或 calls 比较，不是四预算总体成功证明。
- 保存 bootstrap draws 的字节 pin、4000 × 96 F64 形状和有限性通过。192 个 percentile 端点逐值一致；本次未使用所允许的 1 ULP 插值容差。
- 没有重新生成 bootstrap 样本或权重。没有保存的重采样权重可供独立重放；配对/分层算法通过来源源码检查，draws 检查限于已保存数值及 percentile 计算。

形式 simultaneous mean/calls 结论只针对 IID/OOD 等权总体混合；domain 结果为描述性。有限经验 PMF 的 pooled CVaR 不构成已建立的 population CVaR 结论。生成世界也不是新鲜真实市场标签或 realized PnL。

## 来源差异保留

| 来源角色 | SHA-256 |
|---|---|
| fresh Actor/proposal source identity | `513a41c9cf3066b22eefa288cb7a5c787d9f8e5fa7f8aa63e7c343c7dbc0f643` |
| fresh interface | `baa1448886666163e534eaf88c0a460ddd2740b47a0b5f9087fb48c168b30ffd` |
| fresh closure 的 vendor value-core | `b98f3c44bbb181f348d9e25e593ad2d160afbfb6a9ccd1af3d6e3c328e4e1314` |
| scientific risk evaluation 的 original value-core | `2f0127f8c9207a15047ec1a46fb6ecefcede8eab64f24c9f616bb2d701c0e82f` |
| development fit archive | `89222a8786150149a470e5462ef78d1073bd69056d704f96e7360a0acc2bc0f5` |

不同来源角色没有合并成“完全相同实现”。保存的 original177 qualification 与固定 fixture 的 H49、输出、mask、action、score pins 相同；本复核只验证保存记录与 fixture 的身份，没有重新执行 Actor，也没有把有限 qualification 扩大为任意未来输入的实现等价证明。

接口与 adapter 仍保留旧历史集合/批采样 helper；本次 fresh 驱动使用固定 6480 历史摘要和单 proposal 接口。旧 helper 常数没有被当作当前 fresh512 的有效排除集。

## Manifest 与验证范围

FAMILY、INTENT、源码、开发参数及成员 pins 均检查。原 RESULT 直接绑定 family、qualification、statistics、bootstrap draws；未直接绑定顶层 graph/action/PMF 清单。复核验证顶层清单内所有成员 pins、保存其读取时摘要，并匹配全部原统计身份；不把读取时摘要冒称原始顶层承诺。public-world 清单另有在首次 fresh outcome 读取前捕获的 pin。

calls/fees/completion 是保存逐世界期望的精确再聚合；没有从 payoff-only PMF 恢复调用轨迹，也没有重跑完整状态图/PMF 引擎。保存的 fresh 隐藏特征/父输出只有 hash，没有完整数组可供本次独立重算。

审核器最终源码冻结发生在 root 完成通知之后、任何 fresh statistics 或 PMF 读取之前；已有独立数值公式更早已在 development 复核中固定。这个时间边界保留在 plan，不冒称整个审核器在抽取 fresh entropy 前就已完成。

## 可引用的哈希

| 文件/证据 | bytes | SHA-256 |
|---|---:|---|
| fresh512_review.public.json | 471424 | `10b98d92c6b25960599e0ac939a187c292ca13029767b45f0fa0129b60b93478` |
| 原完成 RESULT | 1486 | `c3742cc298c26e6f03703746c5acfe78b07e03b4df72052b4dc6a4aaf4e409d9` |
| 原 STATISTICS_RESULT | 275558 | `289ce6fed1b5d4841a77cdde5e27d4a5bd0401bc8769b56016d647b7b6e7d04e` |
| 有序 PMF 字节集合 digest | — | `77538e7c5c2af9af65df8ab7521b28ccf211715c1c79f8422c207915ecee8a96` |

公开文件仅包含聚合指标、标签、计数和哈希；不含私有逐世界/状态数据行、私有操作路径或巨大分数字符串。源码与可移植命令见 `fresh512_preparation.public.md`。所有本次新增文件均以 fresh512 命名，原开发复核和主 agent 源码未修改。

## pooled512 / learned：全部 15 标签

| 固定标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.202191925365 | 1.24108555928 | 4.43816291431 | -0.152461093597 | PPPF | FFPF |
| exact_fixed_eta_teacher | 0.335996093244 | 1.19137952840 | 4.71653040581 | -0.00901409291440 | PPFP | PPFP |
| root_adam__endpoint | 0.149143775867 | 1.20272640013 | 3.21401868322 | -0.183678010998 | FPPF | FPPF |
| root_adam__ray | 0.221889407182 | 1.21763000667 | 4.59523335869 | -0.128470428072 | PPFP | PFPP |
| root_direct__endpoint | 0.125812442315 | 1.21273246965 | 3.26908100396 | -0.210061485137 | FPPF | FPPF |
| root_direct__ray | 0.222316634283 | 1.21771585236 | 4.59271831565 | -0.128039511963 | PPFP | PFPP |
| teacher_support_adam__endpoint | 0.219672340082 | 1.20457449447 | 3.92985889096 | -0.120769872445 | PPPP | PPPP |
| teacher_support_adam__ray | 0.227944102048 | 1.21151356924 | 4.42745231803 | -0.119208813443 | PPPP | PPPP |
| teacher_support_direct__endpoint | 0.184460425888 | 1.20978357560 | 3.79766484243 | -0.155962116438 | FPPF | FPPF |
| teacher_support_direct__ray | 0.222642193629 | 1.21800523624 | 4.43198581865 | -0.126178973619 | PPPP | PFPP |
| teacher_support_no_extra_features_adam__endpoint | 0.201054106197 | 1.21437414756 | 3.92256283861 | -0.141765059079 | FPPP | FPPF |
| teacher_support_no_extra_features_adam__ray | 0.221406683052 | 1.21538895521 | 4.56333894702 | -0.128073945221 | PPFP | PFPP |
| teacher_support_no_extra_features_direct__endpoint | 0.179986774808 | 1.21081551307 | 3.84171435768 | -0.161134247036 | FPPF | FPPF |
| teacher_support_no_extra_features_direct__ray | 0.221316436326 | 1.21826424400 | 4.42873826749 | -0.127537007348 | PPPP | PFPP |
| zero159 | 0.215996277671 | 1.21465842259 | 4.61514417842 | -0.133819769762 | PPFP | PPPF |

## pooled512 / independent：全部 15 标签

| 固定标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.214019066882 | 1.23927527234 | 4.43839983212 | -0.140183749525 | PPPF | FFPF |
| exact_fixed_eta_teacher | 0.348931403823 | 1.19053311065 | 4.71627489289 | 0.00413537723169 | PPFP | PPFP |
| root_adam__endpoint | 0.167048983315 | 1.20122095236 | 3.21341915210 | -0.165390446296 | FPPF | FPPF |
| root_adam__ray | 0.235504291147 | 1.21654586087 | 4.59538694515 | -0.114586043522 | PPFP | PFPP |
| root_direct__endpoint | 0.143278419769 | 1.21069617845 | 3.26853722428 | -0.192080997086 | FPPF | FPPF |
| root_direct__ray | 0.236003261738 | 1.21664040901 | 4.59284383167 | -0.114085278831 | PPFP | PFPP |
| teacher_support_adam__endpoint | 0.234812868443 | 1.20374150430 | 3.92952207298 | -0.105417728362 | PPPP | PPPP |
| teacher_support_adam__ray | 0.241856272529 | 1.21058442741 | 4.42721969027 | -0.105062031227 | PPPP | PPPP |
| teacher_support_direct__endpoint | 0.199432623939 | 1.20906611804 | 3.79740247709 | -0.140807930343 | FPPF | FPPF |
| teacher_support_direct__ray | 0.236625704647 | 1.21690311454 | 4.43189201473 | -0.111918994136 | PPPP | PFPP |
| teacher_support_no_extra_features_adam__endpoint | 0.217395789725 | 1.21311693864 | 3.92203184440 | -0.125103763380 | PPPP | FPPF |
| teacher_support_no_extra_features_adam__ray | 0.235377146573 | 1.21436722263 | 4.56323944263 | -0.113847053511 | PPFP | PFPP |
| teacher_support_no_extra_features_direct__endpoint | 0.195530742180 | 1.20978435878 | 3.84131624208 | -0.145328509936 | FPPF | FPPF |
| teacher_support_no_extra_features_direct__ray | 0.235315160565 | 1.21713122524 | 4.42861359525 | -0.113253781699 | PPPP | PFPP |
| zero159 | 0.229811156120 | 1.21360151404 | 4.61534130016 | -0.119742635391 | PPFP | PPPF |

## iid / learned：全部 15 标签

| 固定标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.248062231598 | 1.21504243613 | 6.39273633599 | -0.119625740794 | PPPF | FFPF |
| exact_fixed_eta_teacher | 0.364162327144 | 1.17325557646 | 5.67406656739 | 0.0141077673562 | PPPP | PPPP |
| root_adam__endpoint | 0.148313805725 | 1.20952989257 | 3.84491424749 | -0.192517809894 | FPPF | FPPF |
| root_adam__ray | 0.260037837690 | 1.21695320361 | 6.47057885447 | -0.108906251758 | PFFP | PFPP |
| root_direct__endpoint | 0.125199399348 | 1.22269343910 | 3.73104143672 | -0.217784374794 | FFPF | FFPF |
| root_direct__ray | 0.263680656021 | 1.21643983995 | 6.46777133987 | -0.105107017364 | PFFP | PFPP |
| teacher_support_adam__endpoint | 0.240321370497 | 1.19791462082 | 5.22453092837 | -0.111402593991 | FPPP | FPPP |
| teacher_support_adam__ray | 0.264182320950 | 1.20602768249 | 6.09501106108 | -0.0982747102828 | PPPP | PPPP |
| teacher_support_direct__endpoint | 0.219279373359 | 1.21839246151 | 4.73059062516 | -0.132624648270 | FFPF | FFPF |
| teacher_support_direct__ray | 0.258086361258 | 1.21521804517 | 6.10027712964 | -0.106720921331 | PFPP | PFPP |
| teacher_support_no_extra_features_adam__endpoint | 0.229657009368 | 1.20873018552 | 5.15932515737 | -0.124118788585 | FPPF | FPPF |
| teacher_support_no_extra_features_adam__ray | 0.262431721685 | 1.21159273620 | 6.39069649950 | -0.104373427360 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__endpoint | 0.208636772819 | 1.21439689231 | 4.73876261295 | -0.142350076389 | FPPF | FFPF |
| teacher_support_no_extra_features_direct__ray | 0.258938544467 | 1.21311274362 | 6.05953617861 | -0.104935003224 | PPPP | PPPP |
| zero159 | 0.251003461932 | 1.21347355095 | 6.50623957627 | -0.117427321567 | PPFP | PPPF |

## iid / independent：全部 15 标签

| 固定标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.258943622266 | 1.21455835052 | 6.39276129627 | -0.108623578326 | PPPF | FFPF |
| exact_fixed_eta_teacher | 0.376188298765 | 1.17304904298 | 5.67356656658 | 0.0261903723533 | PPPP | PPPP |
| root_adam__endpoint | 0.166516076149 | 1.20824775932 | 3.84398925280 | -0.173985756208 | FPPF | FPPF |
| root_adam__ray | 0.270395225155 | 1.21638534486 | 6.47074938119 | -0.0984086048719 | PFFP | PFPP |
| root_direct__endpoint | 0.142849882979 | 1.22109709577 | 3.73035473813 | -0.199727938344 | FFPF | FFPF |
| root_direct__ray | 0.274124247465 | 1.21590378597 | 6.46788070713 | -0.0945305060989 | PFFP | PFPP |
| teacher_support_adam__endpoint | 0.253362938381 | 1.19769166640 | 5.22409755751 | -0.0983009537949 | FPPP | FPPP |
| teacher_support_adam__ray | 0.274839481264 | 1.20572445150 | 6.09476225515 | -0.0875392541616 | PPPP | PPPP |
| teacher_support_direct__endpoint | 0.233158196983 | 1.21785087459 | 4.73015319477 | -0.118606053612 | FFPF | FFPF |
| teacher_support_direct__ray | 0.269031596491 | 1.21480731936 | 6.09994949535 | -0.0956697283033 | PFPP | PFPP |
| teacher_support_no_extra_features_adam__endpoint | 0.244543709668 | 1.20828966025 | 5.15864527532 | -0.109115158149 | FPPF | FPPF |
| teacher_support_no_extra_features_adam__ray | 0.273065887790 | 1.21116554036 | 6.39064977140 | -0.0936319950139 | PPPP | PPPP |
| teacher_support_no_extra_features_direct__endpoint | 0.223645433712 | 1.21382697492 | 4.73809320122 | -0.127192242031 | FPPF | FFPF |
| teacher_support_no_extra_features_direct__ray | 0.269912233727 | 1.21267923117 | 6.05921966684 | -0.0938497707327 | PPPP | PPPP |
| zero159 | 0.261341591126 | 1.21294586303 | 6.50646962296 | -0.106959570860 | PPFP | PPPF |

## ood / learned：全部 15 标签

| 固定标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.156321619132 | 1.26169321807 | 2.48358949262 | -0.183937580313 | PPPF | FFPF |
| exact_fixed_eta_teacher | 0.307829859343 | 1.20833112673 | 3.75899424422 | -0.0318428647823 | PPFP | PFFP |
| root_adam__endpoint | 0.149973746009 | 1.18600178225 | 2.58312311894 | -0.172357930742 | FPFP | FPPF |
| root_adam__ray | 0.183740976674 | 1.19395543890 | 2.71988786292 | -0.141946761679 | PPFP | PPPP |
| root_direct__endpoint | 0.126425485283 | 1.19770576375 | 2.80712057120 | -0.201072161366 | FPFF | FFFF |
| root_direct__ray | 0.180952612545 | 1.19583131112 | 2.71766529143 | -0.145181868149 | PPFP | FFPF |
| teacher_support_adam__endpoint | 0.199023309667 | 1.19184491484 | 2.63518685355 | -0.125289787579 | PPFP | PPPP |
| teacher_support_adam__ray | 0.191705883146 | 1.19815137901 | 2.75989357499 | -0.135430897355 | PPFP | PFFP |
| teacher_support_direct__endpoint | 0.149641478416 | 1.18790506994 | 2.86473905970 | -0.175982179666 | FPFP | FPFF |
| teacher_support_direct__ray | 0.187198025999 | 1.20472992130 | 2.76369450767 | -0.141621399402 | PPFP | PFFP |
| teacher_support_no_extra_features_adam__endpoint | 0.172451203026 | 1.19494545535 | 2.68580051985 | -0.153143166010 | PPFP | FPPF |
| teacher_support_no_extra_features_adam__ray | 0.180381644418 | 1.19831727052 | 2.73598139453 | -0.146557487156 | PPFP | FFFF |
| teacher_support_no_extra_features_direct__endpoint | 0.151336776798 | 1.19612326937 | 2.94466610242 | -0.177140701569 | FPFP | FFFF |
| teacher_support_no_extra_features_direct__ray | 0.183694328186 | 1.20908069869 | 2.79794035636 | -0.146555250051 | PPFP | PFFF |
| zero159 | 0.180989093409 | 1.19570520124 | 2.72404878057 | -0.145177694708 | PPFP | PPPF |

## ood / independent：全部 15 标签

| 固定标签 | mean | CVaR95 | calls | J | 对 E6 | 对 zero159 |
|---|---:|---:|---:|---:|:---:|:---:|
| e6 | 0.169094511498 | 1.25767499022 | 2.48403836797 | -0.170164619737 | PPPF | FFPF |
| exact_fixed_eta_teacher | 0.321674508881 | 1.20621375518 | 3.75898321919 | -0.0174687621045 | PPFP | PFFP |
| root_adam__endpoint | 0.167581890480 | 1.18420589152 | 2.58284905141 | -0.154298072913 | FPFP | FPPF |
| root_adam__ray | 0.200613357139 | 1.19074950026 | 2.72002450911 | -0.124274263017 | PPFP | PPPP |
| root_direct__endpoint | 0.143706956559 | 1.19547980211 | 2.80671971043 | -0.183230191072 | FPFF | FFFF |
| root_direct__ray | 0.197882276010 | 1.19280354588 | 2.71780695621 | -0.127496680021 | PPFP | FFPF |
| teacher_support_adam__endpoint | 0.216262798505 | 1.18600028155 | 2.63494658846 | -0.106586737767 | PPFP | PPPP |
| teacher_support_adam__ray | 0.208873063793 | 1.19314319582 | 2.75967712539 | -0.117009506415 | PPFP | PFFP |
| teacher_support_direct__endpoint | 0.165707050896 | 1.18658447435 | 2.86465175941 | -0.159585585286 | FPFP | FPFF |
| teacher_support_direct__ray | 0.204219812802 | 1.19984231485 | 2.76383453410 | -0.123379111251 | PPFP | PFFP |
| teacher_support_no_extra_features_adam__endpoint | 0.190247869782 | 1.18872899573 | 2.68541841348 | -0.133788563285 | PPFP | FPPF |
| teacher_support_no_extra_features_adam__ray | 0.197688405357 | 1.19473038918 | 2.73582911387 | -0.128352483077 | PPFP | FFFF |
| teacher_support_no_extra_features_direct__endpoint | 0.167416050647 | 1.19411994379 | 2.94453928293 | -0.160559328130 | FPFP | FFFF |
| teacher_support_no_extra_features_direct__ray | 0.200718087402 | 1.20609796040 | 2.79800752365 | -0.128786477934 | PPFP | PFFF |
| zero159 | 0.198280721113 | 1.19234641846 | 2.72421297736 | -0.127048013276 | PPFP | PPPF |

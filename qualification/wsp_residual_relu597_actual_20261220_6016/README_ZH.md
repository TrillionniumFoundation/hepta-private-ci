# ReLU597：唯一残差候选、零控制与完整原件闭合

## 实际结论

同一次冻结执行已经完成，完整原始输出已保存，独立 after-only 复核通过。唯一候选采用 **α=1、k=0**，在全部597点的固定输入上完成残差运算和零控制。恰好四个目标点由 READ（2）变为 WAIT（1）；其他593点的全部六个Q字逐字保持。

四点为全局330、333、336、339，对应 iid00 的 local11、14、17、20。完整278状态候选动作字节与此前保存的四点恢复计划相同，SHA-256 为 c6edf7055a137ac07414cd067bcc33c8739d44f76ac4a058d7368f4ea858d43b；另一319状态世界的动作全部保持原e6。这里比较的是同一批保存输入与父输出，没有新计算原Actor、原body/head、DP、LP或训练。

该结果是新增混合激活容量的有限行为资格：原48个tanh单元保持，新增一个ReLU，参数payload为696 B、活跃新增参数87个；若写成同层稠密网络，参数由4324增至4414，即增加90个。它不是原48宽或原196-head预算内的修复，也不声称重新通过固定H的原46686合同、完整177世界或NDU费用决策。

## 实际候选的完整身份

候选由固定父工件、固定算子源码和唯一新参数payload共同定义：

| 组成 | 字节数 | SHA-256 |
|---|---:|---|
| 原e6父checkpoint | 162017 | e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4 |
| residual_gate_core.py | 9466 | 7ca98afac33fc20e39a53af476539de1221eb50927dc3a6af79976b0067da95f |
| RESIDUAL_PARAMETERS.f64le | 696 | 90d6ad0792024e4a29a6ecb079154f67986f690811ff8051c00b1f4c97328279 |
| RESIDUAL_MODEL.json | 967 | ce6aaa9832f8047e850957995eb04ca64ae6bec88b10f1a7d1ffd48307945683 |

新方向直接采用原已返回LP_X87的前86个F64原字，没有重新拟合、归一化、量化或选择另一个方向。最后一个候选字是α，保存原字3ff0000000000000，即精确的1；零控制最后一个字是规范+0。k=0是预冻结族“整数k≥0且2^k有限”中的最小者，不是对所有实数尺度或所有负整数指数的最优性声明。

算子运行时只接受参数、X85和原父六Q，不接受状态ID。评测器使用固定行身份检查结果，不把四点ID写成模型的运行时分支。

## 完整行为与数值记录

实际完成4次固定目标预读、597次零控制、597次唯一候选，共1198次门计算。控制先逐点检查原方向的精确signed margin、γ171·S与subnormal绝对项、实际舍入误差和严格符号，再进入候选阶段；这597行精确计算是本次真实新增的诊断成本。

独立 closeout 没有重新计算点积、误差界、α或argmax。它读取全部597条GATE_BOUND和597条PAIRED_ROWS原件，核对行号、目标成员、完整分页、记录的全部布尔结果以及对应原始字节流：

- 597行门记录共有3582项保存谓词，全部true，失败行为空。
- 597行配对记录共有3586项保存谓词，全部true，失败行为空。
- candidate/control两份完整597×171中间字流逐字相同。
- 四份预读的完整171中间字分别与其后同一行控制字流逐字相同。
- α=0控制的全部597×6个Q原字与保存的父Q相同；候选C593也保持全部六Q。
- 四T仅改变Q1；其余五Q字（包括两个Belief terminal字）逐字相同，四个保存动作均为READ→WAIT。
- 7份原始fenv32记录、对应label与序号完整。保存的整数控制位显示x87/SSE均RNE、FTZ/DAZ关闭、六个exception masks全开；0 audit denial、0partial file、0writer poison。

这些检查验证的是本次输出原件之间的完整一致性与保存判定，不将 after-only 字节处理计作第二次科学运算。原接口消费已保存父六Q和X85；它不等价于已经在新输入上完成一次冷启动的完整Actor管线部署资格。

## 实际计算与费用

| 本次记录的工作 | 实际数量 |
|---|---:|
| 新gate计算 | 1198 |
| gate F64乘法 | 101830 |
| gate F64加法 | 103028 |
| 正门残差乘法/加法 | 各4 |
| residual forward | 1194 |
| 原父Q字节直接返回 | 1190 |
| 精确门乘积 | 50745 |
| 精确sum和absolute-sum加法 | 各51342 |
| 精确界行 | 597 |
| first-legal决策 | 1194 |
| first-legal分数比较 | 3270 |
| 唯一尺度选择 | 1 |
| 实际参数加载 | 2 |
| fegetenv / fegetround | 各7 |

这次只有1个新候选和1个同结构α=0控制。原始Actor/body/head、DP、LP、训练、tanh/exp、RN32均未新增。门和精确验证工作不能因这些旧调用为0而隐去。

| 计时范围 | 实际值 |
|---|---:|
| child wait4 user CPU | 0.876130 s |
| child wait4 system CPU | 0.377011 s |
| child wait4总CPU | 1.253141 s |
| 父观测child wall | 1.551957837 s |
| worker入口CPU增量 | 1.170125460 s |
| worker进程CPU快照 | 1.241087280 s |
| worker入口wall | 1.453970337 s |
| parent归档后CPU增量 | 0.149908537 s |
| parent归档后wall | 1.764374091 s |

以上范围重叠，不相加成一个新的“总耗时”。worker记录了542次只读、82009551 B，其中含运行时和源码前后完整核验；这些校验开销保留在实际CPU/wall中。此处没有能耗或延迟优势结论。

## 原件留存与中断历史

唯一原外部调用是807782/session82665，终态13c57b exit0；child_returncode0、overall_passed=true、timeout=false、unknown_launch_outcome=false。原科学状态没有因随后的网络中断变为未知。

根节点第一次4文件Library上传在OUTPUTS.zip（files[0]）遭遇exec-server transport closed，没有返回成功ID；离线阶段的Git记录明确为RAW_ARCHIVE_RETENTION_PENDING_ENVIRONMENT_OFFLINE。环境恢复后，仅回收并保存同一次运行原文件，没有重跑科学。此前pending记录完整保存在history目录，现态为RECOVERED_AND_RETAINED。

完整OUTPUTS.zip为4508830 B，SHA-256 bf2da886c92bea6e0ebf5bcc5148ff49de30dfc4801680f6510c25e863a86642。实际复核包括全部132个ZIP成员（未压缩4489558 B）、76个retained raw文件（2848453 B）及47项冻结闭包（1572301 B）；每件archive内容均与原文件逐字相同。独立复核报告52646 B，SHA-256 cdd1abae687d410cd2ab6682aceb87545e808a0d7e868fba8c21307186ff8fa0。

冻结方法中的SOURCE_ONLY保留为原准备时状态；较早的容量费用静审也保留其当时未读实际结果的范围。本次实际状态以本报告与OBSERVED_EXECUTION_STATUS.json为准。

完整原件：[OUTPUTS(20261221-162910).zip](https://chatgpt.com/library?file_id=libfile_fde3_f-b1332327f3048191a2d7800f71a4254e_8da960a3c0b48191a74898256d846263&account_id=personal)。
父过程回执：[PROCESS_RECEIPT(20261221-162911).json](https://chatgpt.com/library?file_id=libfile_fde3_f-5fce0fab5df48191844537d3b3f07b65_8da960a3c0b48191a74898256d846263&account_id=personal)。
初始工具：[RELU597_ACTUAL_INITIAL_TOOL_ORIGINAL.json](https://chatgpt.com/library?file_id=libfile_fde3_f-59c9354a7dc88191975df264a3abb914_8da960a3c0b48191a74898256d846263&account_id=personal)。
终态工具：[RELU597_ACTUAL_TERMINAL_TOOL_ORIGINAL.json](https://chatgpt.com/library?file_id=libfile_fde3_f-1ce5b217e580819183332f8c215de215_8da960a3c0b48191a74898256d846263&account_id=personal)。

## 价值与后继研究的边界

完整iid00动作字节实现了既有c6edf恢复计划，因此在先前同状态、固定共同两law和支付/终止语义保持的条件下，可连接已保存a/b推导所证明的策略逐状态支配关系。这里没有重新求V、占用、首次到达概率、决策步数或NDU分数，也没有据此给出每个根的严格增益或可支付费用。

后继如要回答根状态改善和额外门费用，应另行冻结必要DAG计算，并计入新DP成本。当前结果不自动推广到未检查世界、不改变旧e6完整177世界的失败历史、不将新增容量称为原预算内免费修复。

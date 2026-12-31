# 四坐标有限 Gplus 控制与共享参数检查：v1r1 完整负例优化

状态：SOURCE_ONLY；actual=null；author_approved=false。本包等待独立 source review 和 root 执行。作者未运行构图、求值、导数、negative 或 reader。已保存的 c441/497e 源码与497e实际均不计本包实际；c441的CI身份不冒充本机来源。

直接父源687da1ee首次实际以exit1失败；40数学原件及N01–N05的完整前缀保留，但缺少成功关闭与完整16负例，不能被本包继承为成功。v1r1仅优化完整负例的重复解析／复制／序列化，并加入失败阶段、实际信号和CPU观测；数学、输入、全16变异与资源帽不变。完整等价证明、失败范围和下一次原字对照门见OPTIMIZATION_PROOF_ZH.md。

## 入口

RUN_Q4.py 是独立 producer；READ_Q4.py 是 fresh saved reader。二者仅用 Linux/Python 标准库。必须使用 Python -E -s -S -B -u，cwd=/，新输出目录由运行时 O_EXCL/create-only 创建。准确 argv、外部 timeout/tee、root review 与实际 exec/poll 原件合同见 EXECUTION_CONTRACT_ZH.md 和外部 delivery templates。

数学源分层：

- physical_model.py 原字：独立作者的合成四坐标完整历史图。
- 六份原核：概率约束 Gplus、有理/Q96、独立 prefix/平方验证。
- q4_control.py：完整 own/optimal 值、可行 selected-own、质量/现金/风险分解。
- q4_directions.py：raw moments JVP 与 pairwise variance q/psi reverse。
- q4_suite.py：唯一13点、18表、五个补充单行调用的固定编排。
- q4_read_graph/control/directions/suite：完整保存关系，零求根、零 producer 或 physical builder 导入。
- q4_negatives.py 与 q4_read_negatives.py：独立构造/重建16个完整非no-op错误原件。
- 两份negative模块各用最多两条完整原字缓存；每次使用仍重新读取、核SHA/EOF/token并与缓存原字全字相等。变异原件仍完整保存，不是补丁摘要。
- q4_bounded_runtime/local_origin/saved_origin：来源、真实本地进程、绝对时限和全部原件。

## 实现范围

保留原合同 Q1、Q2、Q4、Q6、Q7；Q3随机后费与Q5 Reset来源也由完整原件核查。Q8共享actor表示性、真实模态模型、hard codec、零p物理激活、law统计校准、神经参数全局最优、梯度训练更新均不在本次通过范围。

每个 theta 有564节点、814合法动作、104 Flow；固定Q4策略实际可达28节点。两请求mu恒为1/2，root用期望而非再加一个Gplus。所有 primitive JVP 是固定history对共享theta的总导数，只接 scalar NDU 反向一次。

13个theta包括baseline和三个轴各±1/64、±1/128。baseline的physical图复用 beta=.5与beta=0，但数值表分别重新计算。完整编排是15张主beta表、3张beta0表，3749个单行Gplus调用、3149个根构造；三方向由一次moment pass传播，反向一次。reader核3149个不同正例根见证，其中一个补充根另作tau关系重读；negative检查会再消费已有见证，不能把这个数量误写成全部内部检查调用数。

OPTIMAL.chosen_action 只是max-lower hint。真正可行 lower取重新计算的完整SELECTED_OWN。所有未达policy-gap门和候选增益门的HOLD保留。有限差分没有截断误差界时仅作诊断，不强迫其与真实导数区间重叠，更不把重叠当充分证明。

T/I/A/V在本包只是有理合成坐标。alpha与nominal law真实进入该模型，但没有真实媒体生成或foundation训练资格。详情、导数证明和最小反例见PROOF_ZH.md。

## 完整原件

producer保存40个完整数学文件、16个完整negative对象、两个注册输入原字、数学/negative索引、全部source原字、before/after、REQUEST、PROCESS、RESULT、receipt。reader在原producer目录只读全字，按pin/EOF/token双读；它保留完整索引与独立核验结果，不用摘要替代原producer文件。最终交付必须同时保留producer与reader两个完整目录及各自外部stdout/stderr/exec/poll原件。

外层最坏资源退出可能没有最终receipt/ZIP，只有此前已经fsync的前缀与外部日志；这类情况是失败，不把可解析局部对象升级为成功。

PARENT_687D_SOURCE.original.zip保全旧冻结源。FAILED_PARENT_EVIDENCE.original.zip包含全部101件失败文件的完整字节索引及明确枚举的27个小原件；87,514,966B完整失败前缀本体继续由root在原actual目录保全，本包没有声称把全部失败大档嵌入source。Git未上传，未来actual均为空。

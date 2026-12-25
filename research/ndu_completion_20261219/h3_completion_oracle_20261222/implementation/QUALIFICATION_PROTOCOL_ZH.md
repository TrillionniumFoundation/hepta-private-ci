# H≤3 公开历史、完成可行性和仿射价值：有限资格协议

## 状态与研究范围

本组为 SOURCE ONLY 候选。所有期望值和计数在任何 profile 构造、求解或策略枚举前手工固定；AST/字节核验不算科学执行。先独立静态审阅、正式冻结、Git 固定提交逐字回读及真实发布收据，再授权唯一有界运行；失败保存，不改案例、菜单、值或阈值重跑。

模型是正确公开 belief 核的有限树。history 是完整公开 action/receipt 序列，严格延长且全局唯一；相同 action 和 receipt 必须指向同一状态，不以隐藏原子分支提供不同后续动作。输入必须已完成正确的公开条件化；本实现不从任意潜变量数据推断 belief，也不凭 `public_view` 标签证明其充分性。目标/隐藏 bit/隐藏 u 只有合同允许的公开信息或 belief 可用。

`beta` 是单位物理时间折扣，0<β≤1，不是此前 CE 的风险参数。节点保留剩余整数时间、逐分量硬预算、输出完成 mask、committed、公开信息和动作核。duration/charge 是同一公开 receipt 的已冻结持时/收费；flow 是冻结的局部折扣净收益，已包含声明的效用费用。硬资源 charge 与效用费用允许不同单位，均在结果中保留。

非 STOP 必须消耗正时间。STOP 先检查源状态完成、持时和费用，再结算并吸收；committed 输出和偏好不再更新，终端收益折扣至共同初始截止。空菜单或任何严格正概率分支不能完成返回 infeasible，不返回零价值。p=0 分支仍在语法树和清单中，执行可行性仅忽略恰好零；没有小概率阈值。

只实现仿射 `sum p*(flow+β^duration*child_value)`。先布尔完成可行性，再对安全纯动作取最大值；无一般非线性 A、混合策略最优性、模型参数优化、连续 SDE/HJB 或自然多模态效果声明。所有 profile 的 H≤3，三个新生成核的共同 H=3；旧 H=2 的 6 fit 不重新运行，也不与新核作效果相减。全部本次 fixture 只有一个硬资源分量；代码允许1至4分量不代表已做多维案例资格。

## 两种算法与同一见证

`public_oracle.py` 先做 forall 正支持的 viability，再算仿射 Bellman 值，按原菜单顺序打破精确动作平局；返回一份完整可达 policy。`replay_witness` 对同一 policy 重放每条正概率路径，同时给出收益、累计费用、剩余预算和完成结果。累计费用从本 profile 的 root 开始，不重复计入历史已付费用；逐分量 worst cost 未必来自同一路径，所以完整 leaves 同时保存。

`enumerate_policies.py` 不导入或调用 Oracle/safe/viable/solve。它从所有非 committed 节点的原始语法菜单作笛卡尔积，包括不可负担、不可完成和未到达节点的赋值；空菜单用唯一 None 占位，实际到达则拒绝。它自己逐路径检查时间/费用/完成，用共同 root 截止的 β^H 计算终值，并保留全部赋值。best 从 None 开始，因此负最优值不被零替换。

原始 full assignment 可能只在 off-path 节点不同；它们不是独立样本，也不是不同可达 policy。保存 maximizing full assignments 和去重后的 maximizing reachable policies。`Solution.tied_actions` 只描述当前节点动作并列，不能当成完整活动政策集合、完整政策唯一或 gradient_contract 的严格 policy gap。唯一根动作/下游 tie 的专门案例应有 1 个根动作、2 个可达最优 policy。

所选 DP policy 另填充原始 off-path 默认赋值，交独立逐路径评价；逐叶 path/probability/value/charges 必须精确相同。不是分别报告最有利价值和另一份最便宜见证。

## 预冻结案例和计数

`frozen_expectations.py` 的 28 行逐项固定 nodes/actions/outcomes/raw/feasible/value/local ties/完整最大赋值数/可达最优政策数。预期总计 215 节点、172 动作、187 outcome 原子、2235 个完整 raw assignments、2224 个可行 assignments；8 个 root 不可行、2 个 root 最优值为负。这些是预测，必须以实际完整输出核对后才称通过。

覆盖：相反公开 u 的 refine0/refine1、隐藏 u 与揭示 u（13/20 与 31/40）；隐藏 bit 可测最优 1/2 与公开 bit 的 1；末步无法完成、未完成 STOP、空菜单；概率 1/4 或 1/1000 的高费分支拒绝，与恰零分支对照；有费 STOP、持时超限/可行结算、已 committed 空政策、完成且 h=0 的有费 STOP；共同终端折扣值 −3/40；同见证预算1/2对应2/5与4/5；规划1/4+完成1不可负担，而删规划费的反例可行。删费版本是错误口径对照，不是免费部署规划器。

新三核事前固定 w=σ(u)∈{1/4,1/2,3/4}，Ψ=w(1−y0²)+(1−w)(1−y1²)−(y0−y1)²/5，target=(0,0)、H=3、B=3、β=9/10。偏好在单核内固定（a_u=ν=λ_formation=0），这里使用公开 w，不数值计算 logit/exp；这是仿射特例，不是此前默认形成动力学或新的 HCSN 模型。

joint 消耗1格、硬资源3/2、效用费1/100；公开 receipt C/A/B 概率1/2、1/4、1/4，输出分别(1/2,1/2)、(1/2,1/4)、(1/4,1/2)。顺序两次各消耗1格、硬资源1、效用费27/1000，完成输出(1/4,1/4)。完成后可 STOP 或精修任一输出到0；精修消耗1格、硬资源1、效用费1/100，且每条路径最多一次，之后只有 STOP。STOP 本核费用/持时均0；joint 不强制立即 commit。

每新核 33 节点、30 动作、32 原子、729 raw assignments。端点权重 joint 值8359/12800、seq值207711/320000，优势79/20000；中点 joint40337/64000、seq102033/160000，seq优势2381/320000。端点9个最大 full assignments但1个可达最优policy；中点324个 full assignments对应4个可达最优policy。root action frontier 包含最优后续策略，不能误称 root-only 承诺策略基线；这种受限策略比较须另声明政策类。

计划 612 个具名精确检查：28×(1个独立选中policy可行性+20项检查)、全局顺序/总清单2项、22项跨案例对照。科学 records 计划2506行=28 profile+215 node_solution+2235 raw_policy+28 case_result；每个 record 保留负值、不利赋值及拒绝原因。源码身份/环境/日志门不混入612科学检查数。

## 执行身份、失败和证据

正式 SOURCE_FREEZE 只能由真实元数据生成：schema `hepta.ndu.h3-public-oracle.source-freeze.v1`，files 为本目录发布 payload 的有序 `{path,bytes,sha256}` 列表，runtime 为固定解释器版本、解析后 executable 身份及全部准许 stdlib/扩展模块文件身份。准备阶段可仅导入标准库观察这份闭包，禁止导入本候选、构造案例或求解。运行前仍需 fresh 字节核验。

实际运行源码目录必须只包含冻结 payload 和 SOURCE_FREEZE.json，无额外目录、symlink 或可遮蔽模块。原 CORE_MANIFEST 和静态审阅工具回包属于独立 review 目录，不放运行源码树。发布收据 schema `hepta.ndu.h3-public-oracle.publication.v1`，绑定固定 publication、source_freeze_sha256、相同 files 列表、readback_all_equal=true 和真实 git_exit_code=0；若需字段投影，应保留原工具收据并明确为派生投影。

拟使用已观察 ROG `/usr/bin/python3.14`，先 fresh 只读元数据确认具体身份，再固定 `-I -S -B` 和独立 fresh pycache 路径。源码显式检查 optimize=0 与 __debug__；禁止 -O/-OO。metadata 通过不是科学通过，不假定当前 runtime 仍等于旧版本。

单 Python 无科学子进程；H 直接拥有实际进程，建议单次外部90s/512MiB/CPU100%/nice10，内部60s从 main 入口计，包括核验。具体 H 请求与原幂等 key 另经根审定。源码 SHA/实际发布收据/严格目录在本地模块导入前核对，模块导入后再次核闭包，再构造 profile；最终重复全身份和 loaded-module 门。

fresh output 与源码分离，create-only。CHECKS/RECORDS 逐行 flush/fsync；日志异常锁存、首失败停。RESULT 保留 traceback、partial count 和首末身份；MANIFEST 枚举全部已写 payload，排除自身，禁止清空失败目录。内部 RESULT.passed 不能代替外部真实 OS 退出；末尾I/O或deadline失败可能留下内部RESULT，但外部exit非0必须判整次失败。保存 H start/status/read 原件、双EOF和真实终态；unknown只观察原身份，不换key重试。

本资格不保证 kernel I/O 可抢占；内部时间检查在受控边界，外部 H 是硬时间/资源边界。main计时、H端到端时间各自报告，不相加；不称推理延迟benchmark。保存所有原始输出再做公开数据投影；不因负结论新增样本/菜单或训练。

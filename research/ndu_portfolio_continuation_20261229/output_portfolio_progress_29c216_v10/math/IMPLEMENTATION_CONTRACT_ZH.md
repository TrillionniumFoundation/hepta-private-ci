# 联合策略—参数参考控制合同

## 固定身份与输入

算子完全沿用父 f030585868aaffff9d581d52a052c89fe566fc037c8955cf746ad428bf6f8512。新实验标识为 ndu.q4.gamma1.policy-parameter-grid.v1。三个输入都按完整字节 pin 固定：JOINT_INPUT.json 是本次有限范围；FIXED_INPUTS.json 是原 gamma1 13 点登记；PHYSICAL_INPUT.original.json 是完整物理输入。实际只能由根独立审阅后在新任务执行。旧 gamma0.8 及旧 gamma1 的 actual 均不能作为本包 actual。

STATE_BEFORE 是本次 θ=(0,0,0) 加原固定历史策略 π_fixed 的参考状态，generation=0。它不是对项目状态或父实验已提交状态的观测，也不覆盖此前参考提交文件。本次若通过，STATE_PENDING/reader STATE_COMMIT 保存新的三 Fraction 参数和全部564个状态动作表，generation=1；项目权重永不写入。

## 两角色接口

producer 接口 jp_suite.produce(joint_raw,duration_raw,physical_raw,emit,guard)，随后 jp_negatives.produce(read_raw,emit,guard)。13次fresh build_graph；每点完整图上先算 OPTIMAL，再以完整展示标签重算 SELECTED_OWN。基点额外重算原 π_fixed。共27张值表，不省略未选动作，也不把optimal child填到own表。每点selected policy冻结后计算三方向moment JVP和q/ψ reverse，两个区间交集非空才保存。

独立reader接口 jpr_main.verify(joint_raw,duration_raw,physical_raw,load,positive_pins,guard)，返回review、尚无外层准入的reference commit和negative context；再调用jpr_negatives.verify(read_raw,all_pins,context,guard)。reader不导入physical_model、gplus_kernel、q4_control、dc_control、jp_suite、jp_directions或producer negative模块；从保存图的原primitive关系、独立平方验证、完整前缀和自己的Bellman/own重建。

共享jp_contract/jp_registry只承担固定输入、身份、范围。policy_identity是完整564项choices canonical ASCII JSON的byte/SHA，不是只核reachable子表。解析严格拒绝重复key、float/nonfinite、bool冒充exact int/rational。

## 数值与策略边界

全部exact Fraction和outward Q96 witness。入参域合法不保证8192-bit中间帽必不耗尽；超限或超时保全失败前缀，不改判通过。KernelBudget计数仅覆盖显式调用，不是Python内部全部操作。

OPTIMAL first-max-lower是展示标签，不自动等于精确argmax；可执行lower来自另一个完整own递推。每点保存全状态动作margin；只有全部多动作状态margin>0，才把该冻结策略导数同时解释为局部Bellman导数。否则只声明冻结策略导数。π选择和max不参与求导。primitive的dp/dquality已是共享θ总导数，不能再沿physical parent反传一次。

## 提交门

全部12个参数候选保留。参数强门 candidate own.lower > baseline optimal.upper；相等及区间重叠未通过。通过者按gain.lower最大、登记顺序破平局。没有参数通过时，只在baseline selected own.lower > refined baseline fixed own.upper时提交POLICY_ONLY_IMPROVEMENT；参数状态仍HOLD。否则完整HOLD。

finite_registry_optimum_enclosure只包围登记13点和有限完整历史策略类的最优值，不是连续盒[-1,1]^3上界；submitted_policy_registry_gap_upper完整保留。每候选与基点selected及原fixed的quality、compute、duration、time、risk差均保存，NDU改进不自动代表质量改进。

## 输出与执行边界

119数学原件：101positive+MATH_INDEX、16完整非no-op mutation+NEGATIVE_INDEX。单逻辑件最多32MiB，数学累计512MiB且写前不可退款。具体owner采用可逆分片/完整压缩归档时，仍需logical SHA、EOF、offset、长度与总字节全核，不能把压缩摘要代替原件。两个独立进程、完整stdout/stderr/exit/source/input前后和receipt由新owner接链；reader成功后才可写成功reference commit，根仍需核实际外层原件。

无训练、H/native调用或Git写入；全部作者actual=null、root flags=false。历史父PASS不是本包PASS。

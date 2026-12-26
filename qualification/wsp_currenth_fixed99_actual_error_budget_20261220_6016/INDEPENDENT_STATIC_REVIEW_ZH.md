# 固定 99 比较：当前 H 与实际终值的独立静态复核

日期：2026-12-20。审阅者：neuron_resume20。仅完整读取源码与数学稿，不执行其 calculate / main、旧 check / main、解析器功能测试、法向量重建、sqrt、LP、head 或模型。

## 审阅原件

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| currenth_fixed99_error_budget.py | 13227 | f8b58ed7e6bc339568ca66d12adc6a739ef8a04ceafa2f28c81a8a36ca4af3b4 |
| Hepta_CurrentH_Fixed99_Explicit_Error_Budget_20261220_ZH.md | 7146 | 05872e54fd39319ff7c9d0d5523b9960a54f1eaab0a51f59fde124fa987c2cda |
| verify2288_from_raw_inputs.py（只复用数字解析函数） | 10980 | 41cbd97fbb8315b866aaeb1ace1dab4bc35c57ecfdf704b8c136259ea5040a6b |

完整源码读取实际工具 chunk 为 b059c2 与 7973a7。本次静审没有调用上述科学程序。

## 数学结论

已逐项复核比较方向、常数符号、参考中心和误差权重，未发现阻止冻结执行的数学问题。

对每个支持比较，代码用 winner 的 Q 行加 h49、competitor 的 Q 行减 h49；non-Q difference 同样按 winner 正、competitor 负累加本次两个实际 terminal 字，STOP 为精确 0。因此参考差为 A_i x+d_i，必要比较在放宽 strict 后要求 A_i x >= -d_i-E_i。

固定原正乘子得到 n=sum(lambda_i A_i) 与 T0=-sum(lambda_i d_i)-n·r，候选球给出 n·(x-r)<=sqrt(rho²||n||²)。故 T0-加权误差>球支持才是排除方向；实现符号与数学稿一致。r 来自原 R 的前三行，固定 Belief 的距离从完整196维 R4预算中扣除，rho²=16-||B_BP4-B_R||²，且必须与原 proof 的精确有理数一致。

代码只检查含 Q 的原比较，因此每行 Q 误差乘数为1或2、terminal乘数为0或1。WQ=sum(lambda_i*m_i)、WT=sum(lambda_i*t_i) 与规则 WQ*epsilon_Q+WT*epsilon_T<M 正确。两个 terminal 直接取保存的各自实际字，不依赖 sigmoid 理想式或反对称聚合，即便将来 signed zero 或舍入边界不同也不把一个通道偷偷替换为另一个。

sqrt_upper 令 a=floor(sqrt(floor(x*2^160)))，在2^-80网格上取相同下界或下一格，并用有理平方验证 lo²<=x<=hi²。该网格给出向外上界，M=T0-hi 是严格裕量下界。另行检查 T0>0 且 T0²>rho²||n||² 允许区分“精确零误差分离”与“当前网格已给出正误差预算”；M<=0 不被误称可行。无浮点 sqrt 或浮点正性决策。

## 身份和调用边界

17 个角色全部显式固定，输入每件<=4MiB、合计<=8MiB。HEAD_RESULT.outputs 正确使用实际字段 path，而非 name。HEAD_Q、HEAD_ROWS、两个 profile 的长度/SHA与原 RESULT 逐项绑定；head 协议的原 BP4/H/mask/label/row/aggregation身份也与重建输入核对。

全部2288 label与合法mask重建5760个含Q比较，并核原顺序前四列。第五列只检查Boolean范围；它代表旧 changed 标记，数学重建不使用该列。旧比较文件完整SHA已绑定，因此这不引入新目标或对原顺序的重选。原 marginals 的每一个保存 binary64字按原最大负值规范化，逐项与原99正权重相等、其余为0，未重新解LP或改变lambda。

支持集合与原98状态聚合相符；所有涉及terminal的支持状态必须恰等于原固定50集合。50行身份、H行SHA、Q6原字和合法动作/既有label逐项检查，使用的是新实际读回而不是旧Q字。

原 reader 源在非 __main__ 的命名空间中 exec，仅定义纯函数并导入标准库。完整静读确认它没有顶层 check 或 main 调用；新源码只调用 npz 和 tensors。F32经struct提升到Python binary64后再转 Fraction，数值表示精确；NPZ要求固定成员、dtype、shape、有限数据、无pickle。旧 gamma100计算仍只是定义存在，从未被新重建调用，也不会移植到当前平台。

## 条件性解释必须保留

- actual_all_candidate_FP_error_bound_qualified=false 与 actual_FP_domain_exclusion_admitted=false 是必要且正确的输出门；正M本身不证明当前BLAS满足全候选误差界。
- epsilon_Q 必须包含所宣称实现相对保存 H 精确点积的全部误差；完整Actor若重新计算H，额外表示变化也必须计入。
- epsilon_T=0 只在未来执行终值字完全保持同一合同下成立，不能由当前50项单端点读回自动推广到所有新候选或不同运行平台。
- 必要比较将strict放宽为weak只支持排除；不支持通过时宣称first-legal-argmax可执行。
- 实际源码要求rho²>0；数学稿讨论了rho²=0及负值，但对本次冻结输入采用正半径gate，不是通用退化分支求解器。
- bound内部8CPU/25wall门槛与外层10/11CPU等限制仍应在执行协议中保留；本审阅未做耗时实测或许诺。
- 本次复核不是原99的新执行结果，不生成新候选，不提供全2288质量或root NDU结论。

静态结论：原固定99 / 当前保存H / 实际50终值的条件性误差预算方案数学和输入绑定一致，可由root在完整协议与外层封套审阅后作唯一精确执行；本审阅未授权或启动执行。

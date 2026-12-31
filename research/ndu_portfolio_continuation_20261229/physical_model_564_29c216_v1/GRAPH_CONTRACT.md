# 四坐标完整历史图接口 v1

## 身份与未执行状态

本包实现固定合成契约 c76f2cf94c78097c98bd444b81e77aac9eee6761 §8 的 physical primitives。全盒数学依据是最终 115b006ff244a1fc960443049a5fc3444a7d87e8；旧 c796 原文和唯一文案差分原件保留。

本包只有一个新活跃模块 source/physical_model.py。所有实际生成、G+值、JVP检查、反向、候选和训练状态均为 null。作者只读源码并进行字节、JSON、AST、ZIP 元数据操作；没有 import 本模块或调用其函数。这里的三方向 JVP 是待执行代码，不是已经获得的 actual。

该模型是显式有理合成映射。T/I/A/V 是四个坐标标签，不是已接真实文本、图片、音频、视频模型。没有 native、HIA、模型资产、随机采样器或硬 codec。

## 1. 调用入口与参数

- build_graph(theta) 接受严格 tuple[Fraction, Fraction, Fraction]；各坐标位于 [-1,1]，已约分分子与分母的绝对 bit length 均不超过64。
- bool、int、float、list 不作为 theta 的隐式可转换输入。Fraction 分母必须为正。
- 返回内存中的完整 graph 字典。所有有理量均为标准库 Fraction；整数计数保持 int。
- graph_to_wire(graph) 只编码该内存图，不是来源或数学 verifier。
- canonical_graph_bytes(graph) 产生排序键、ASCII JSON、无空格、末尾一个 LF 的完整字节；完整 JSON 超过32MiB即拒绝，不裁剪。
- 不提供执行命令或 owner normal。后续受审 runner 才能调用入口；它必须保存 source/input before-after、完整 graph 与实际生命周期。

FIXED_INPUTS.json 完整登记所有固定参数和13个 theta 点：baseline，以及每个坐标 ±1/64、±1/128。模块同时允许盒内其他64-bit有理 theta，但该可调用域不意味着新增实验已获批准。根文件 fixed_inputs_sha256 绑定完整原件；调用者仍须核实际文件，不能仅信返回的 hash 字符串。

## 2. 固定模型

坐标顺序 T,I,A,V；方向顺序 theta1,theta2,theta3。两个请求 raw0 是 (1/4,1/4,1/4,1/4) 和 (1/2,1/4,1/2,1/4)。固定 mu=(1/2,1/2)，setup 费用/资源均为0。

n0=2，k0=1，b0=8；h=1/4，rho=1，gamma=4/5，主 beta=1/2、独立 beta=0 对照，P=1/2000。模块不计算任何风险值，beta 字段只是明确后继算子身份。

origin=raw0+theta1*(1,-1,1,-1)/32。初始工作 z=origin，初始 raw=raw0；二者不能混同。Reset 工作状态回同一请求、同一共享 theta 的 origin，raw 和原历史继续保留。

A 的 alpha=(3/8+theta3/32,1/8-theta3/32,3/8+theta3/32,1/8-theta3/32)；B 交换高低组。A law 读 z_T+z_A，B law 读 z_I+z_V：
t=1/4+selected_sum/4+theta2/32。
p=p_minus+t*(p_plus-p_minus)，p_minus=(1/8,3/8,3/8,1/8)，p_plus=(3/8,1/8,1/8,3/8)。

atom 顺序严格 e0=0000、e1=1010、e2=0101、e3=1111。每个 atom 的真实更新 z'_m=(1-alpha_m)z_m+alpha_m*e_m，raw'=z'。概率只是名义条件 law p，不是风险 q，不可用 q 重写物理图。

## 3. 图结构、顺序和费用

node_order 是生成 preorder：节点自身、完整 Reset 子树、A 的 e0..e3 子树、B 的 e0..e3 子树。它不是 value 计算顺序。后继值层可递归或按 rank=2*n+k 升序求值；adjoint 可按相反依赖方向。每条非 Stop 边严格降 rank。

每个节点都有 Stop；k>0 有 Reset；n>0 有 A、B 两个 Flow。合法 labels 的固定顺序是 stop, reset（若有）, A, B（若有）。terminal n=0,k=1 仍保存 Reset。全部声明动作均有预算可继续至 Stop，不按费用或结果裁掉动作。

| kind | 当前费用/资源 | child 与费用位置 | clock |
|---|---|---|---|
| Stop | P / 1 | quality(raw)-P；无 child 决策节点 | 不推进 |
| Reset | P / 1 | child 的 z=同 theta origin，raw carry；不折扣 | n 不变 |
| Flow A/B | pre P / 1 | 原子 post r_i*P / r_i，r_i=1+1{i=3}；child budget=b-1-r_i | n减1，推进h |

后继值接口必须使用 Stop=g-P，Reset=V_child-P，Flow=-P+gamma*Gplus(p, V_child-r_i*P)。该公式只在文档定义，primitive 模块没有实现 Gplus。root 是 sum_x mu_x*(V_root-setup)，不是再做一次初始 Gplus。

paid_undiscounted_fees=(8-b)*P 仅记录进入该节点前真实已付费用。它不是折扣后的目标值，也不含尚未执行的 Stop 费用。Reset 不恢复 n、时间或预算，不退款；其耗费会反映在 b。

## 4. 稳定字段

graph 顶层包含 schema、operator_id、mathematical_contract_git、positivity_theory_git、fixed_inputs_sha256、jvp_convention、reference_model_only、coordinates、directions、parameters、h/rho/gamma/beta_primary/beta_control/price、initial_n/k/budget、root_aggregation、requests、node_order、nodes、fixed_own_policy、counts、per_request_counts、graph_build_scope、risk_values_computed、reverse_computed。

requests 是两个记录的 tuple：id/index、mu/dmu、parameter_ref、raw0/draw0、origin_id/origin/dorigin、root、setup_fee/dsetup_fee/setup_resource_units。

nodes[id] 含 id、request_id/index、parameter_ref、parent、history、n/k/b/rank、clock/reset_count、origin_id/origin/dorigin、z/dz/raw/draw、spent_resource_units/paid_undiscounted_fees、actions、legal_labels、visible_state、fixed_own_choice。

parent 要么根的 None，要么完整 node/action/kind/atom_index 身份。id 由请求和完整历史产生，例如 x0/root/A/e3/reset/B/e0；绝不按 z/raw 数值相等合并。history 每项为 ('flow',label,atom_index) 或 ('reset',)。

action 都含 id/label/kind。Stop 另含 quality/dquality、stop_fee/dstop_fee、resource_units/budget_after/clock_after、child=None。Reset 另含 child/reset_fee/dreset_fee/discount、n_after/k_after/budget_after/clock_after、完整 z/dz 前后、raw/draw 前后和 origin_id/parameter_ref。Flow 另含 pre_fee/dpre_fee/pre_resource_units/budget_after_pre、discount/time_increment/dtime_increment、alpha/dalpha、selected_coordinates、mixture_parameter/mixture_jvp、p/p_jvp、law_kind、law_input、physical_input、parameter_ref、atoms。

每个 atom 有 id/index/bits、p/dp、post_fee/dpost_fee/post_resource_units、budget_after/n_after/k_after/clock_after、child、physical_output(z,dz,raw,draw)。每个 Flow 保存四个 atom，零省略不被允许；本模型名义 p 全正。

## 5. 三方向 JVP 的准确含义

所有带 d 前缀的 physical 字段都是：固定已发生的动作和 atom 历史，对同一共享 theta 的总方向导数。顺序固定为3个坐标基方向。物理向量的 shape 是 tuple3 × tuple4；概率 p_jvp 同样是 direction-major tuple3 × atom4。atom.dp 是该 atom 的 tuple3。

原公式：
dorigin[theta1]=(1,-1,1,-1)/32，其他方向0；
dalpha[theta3]=A符号/32或B相反符号/32；
dt=(dz_selected1+dz_selected2)/4+dtheta2/32；
dp=dt*(1/4,-1/4,-1/4,1/4)；
dz'=(1-alpha)*dz+dalpha*(atom-z)，draw'=dz'；
Reset dz_after=dorigin，draw_after=draw_before；
dquality=sum(draw)/4。

参数 theta2 改变条件 law，但在固定 atom 历史下不直接改变 z。因此 dz 的 theta2 方向为0不等于目标对 theta2 的梯度为0；law 导数仍非零，值层必须使用 psi·dp。

后继有两种合法、不能混加的路线：
1. scalar NDU DAG 对 value children 作 reverse，累计每个实际 Stop 的 omega*dquality 和每个 Flow 的 omega*gamma*psi·dp。这里 dquality/dp 已是共享 theta 总导数。
2. 独立 physical local VJP 从保存 operands 推局部 partial，沿物理链回传同 theta。

若采用第1条，不得再把总 JVP 当 local partial 沿 parent 加一次。若两条都实现，应保存为两个独立结果供一致性检查，不能把其梯度相加。费用/clock/mu 的 JVP 全零；外部 mu 不训练。

## 6. 固定可见策略和完整图边界

Q4 policy 只依赖已完成历史：root=A；root/A/e0=B；root/A/e3=reset；该 reset child=B；其余Stop。fixed_own_policy.choices 覆盖全部564节点，reachable_nodes 另列真正选择可达的28节点。所有名义分支都计入可达，不按风险 q 删除边。

visible_state 只含当前 request/history、n/k/b/clock、z/raw/origin、合法 mask；不含未来 quality、最优 action、child value 或 target。该显式历史规则可部署在本合成接口上，但没有证明它可由共享线性 head 表示，也没有训练或泛化结论。

| 范围 | nodes | Stop | Reset | Flow | atoms | actions |
|---|---:|---:|---:|---:|---:|---:|
| 每请求完整树 | 282 | 282 | 73 | 52 | 208 | 407 |
| 两请求完整树 | 564 | 564 | 146 | 104 | 416 | 814 |
| 每请求 own 可达 | 14 | 10 | 1 | 3 | 12 | 14 selected |
| 两请求 own 可达 | 28 | 20 | 2 | 6 | 24 | 28 selected |

逻辑结构是纸面证明和源码断言，不是本次运行测量。13个登记 theta 若全部生成，合7332节点、10582全动作、1898Reset、1352Flow、5408atom；不同 beta 的风险重算另计，本模块不会把它们算作免费实际。

## 7. Wire、保全和后继验收

Fraction 编为唯一具名对象 {"q":["numerator","denominator"]}，分子分母为规范十进制字符串，分母正且约分；tuples 编为 JSON arrays。所有其他 int 仅用于有限计数/枚举，未标记的大整数禁止。boolean 与 int 在独立 reader 必须严格区分。

编码器只服务已构造图。独立 reader 应从完整保存图逐项核 source/input pins、所有字段与完整 key set、固定2根、父子身份、preorder/合法动作全覆盖、资源/clock账、origin/raw桥、名义 law、primitive 等式及三方向公式；它不得导入本 producer 或重新构造图冒称独立保存审阅。应保留所有拒绝输入原件，不能只改 digest。

本包不含这样的独立 reader、风险核、owner 或安装器。源码冻结不使任一 future normal 获准。MAX_WIRE_BYTES 只限制本单个 JSON 输出，不能代替 total disk、AS、CPU、原始流保全或不可延长 close 的完整执行证明。详见 PRIMITIVE_JVP_AND_SIZE_PROOF_ZH.md 和 FUTURE_INTEGRATION_PLAN.json。

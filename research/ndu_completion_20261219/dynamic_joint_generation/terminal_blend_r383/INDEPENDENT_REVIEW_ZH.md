# Terminal blend V2：独立源码与数学窄审

对象为完整25件包c0f5e267c1102f5a299e20852b22a70f27685b5c，194650 bytes / b1eabebd899200b6d9f5633b69249e06dc1cc55fbe68810363b74c1c1419b38d。完整取回并核25成员pin；本轮全文读两runtime、81行THEORY、完整CONTRACT和V1→V2说明diff。不是把25件都新增声称全文语义审阅。原training_models和ContextStream在前轮已全读，本轮重接相关完整函数。

## 1. 源身份及结论范围

- terminal_output_blend.py：14742B/e3a07de3a22c3006dd9af9c2fe937b62aef6db72a8c5b71ea108c128eab2e649。
- composite_live.py：15314B/cef0019db1b68217bcbee37a837ed425c6e2a56abb390fd442c0efa60daa766b。
- 原training_models.py：77a119db5359172231959ec154464404a806fa60，8586B/815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8。
- 原ContextStream：7c8b77c7327e9d8fc296a2a195f0ca90265b6daf，12478B/6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1。

在固定真实asset、固定law、明确费用/时点、完整单调盒与可信单线程前件内，未见阻止后继有界资格的确定数学或源码错误。下面列明条件与尚未接合项。全审阅0 AST/import/Torch/model/risk/H/isqrt/provider/普通ref变更。

## 2. 精确负MSE凹性与Hessian

原总终值为G=-1/4-(1/2)MSE_image-(1/4)MSE_speech。固定两个同模态输出z1,z2、target y和有效坐标，z(t)=z1+t(z2-z1)。该模态偏好lambda为1/2或1/4，故
G(t)=G(0)-2lambda mean((z1-y)(z2-z1))t-lambda mean((z2-z1)^2)t^2。
它是精确二次凹payoff，不是仿射payoff，也不是混合保存score。

固定P、beta>=0、delta>0时，原F(Y)=E Y-beta delta(sqrt(1+Var(Y)/delta)-1)关于Y凹。共同净payoff盒宽D且beta D<=1，给d=1-beta(Y-mu)/psi>=0、E d=1，其中psi=sqrt(1+v/delta)。逐事件凹性先用F保序，再用F凹性，得到F(Y(t))凹。须覆盖整个控制段、两输出凸插值及所有费用，不只两个端点。

设g=grad Y、c=Cov(Y,g)，文稿公式
Hess F=E[d HessY]-(beta/psi)(Cov(g)-cc^T/(delta+v))
正确。对任意a，(a^T c)^2<=v Var(a^Tg)，第二括号PSD。若全域||HessY||<=L_Y、||g||<=G_bound，则非负归一d给||HessF||<=L_Y+beta G_bound^2，不需额外(1+beta D)L_Y。共同凸C有二阶界时再加L_C。

最小标量固定费用下image一/二阶界1、speech界2正确，故L_F<=1+beta或2+4beta。它们不是全NN参数界。共同H在所有RHS对应根域上递增且H'>=m，保argmax并使RHS gap除以m；不声称H^-1复合仍凹。

固定law不能省。取delta=1、Y=(0,-1)不变，p0(t)=1/4+t²/4、p1=1-p0，t∈[0,1]。概率全正、payoff宽1，原beta约.1仍在单调盒内，但F''(0)=1/2-beta/(8sqrt(19/16))>0。每事件payoff都是常数凹函数而整体局部凸。gate law、生成bank或费用若随t改变，不能套固定P的Hessian；须纳入其真正导数/另证全目标。

## 3. 实际asset与失败链

原ContextStream._invoke在body返回后写SUCCEEDED/slot_after；advance/decode保留实际completed MAC字段。port核同一generation、相邻event index、slot、phase/status/MAC以及prefix连续1→2。集成live只把实际decoded reconstruction交给capture_successful_tick；baseline初始只作NONASSET，没有调用反事实PrefixTable.prepare。

两advance预算使非平凡bank限同模态两prefix；各生成一个不同模态会拒绝blend。未混合的另一输出可保留baseline，但不是blend资产。每个asset clone后核data_ptr独立、完整字节、原输出不变；使用前后再核id/version/content。公开字典和张量仍是可信单线程API，不构成恶意Python权限边界。

COLLECTING→SEALED→MIXED→COMMITTED→EVALUATED路径可接合。live先TERMINAL_SEALED；两乘、一加、clamp和另一输出clone全部完成、源重新核对后，一次替换整个current_outputs，不改hidden。commit后ACTIVE-only gate/tick/outputs拒绝，stop改走committed核对。

失败保留clone/算术STARTED或RETURNED、完成量、已返回_private；也保留clone失败前已经发生的decode/state/stream原件。live与port commit_effect不能解释成失败后回滚。原第一错误及两次terminal scoring的attempt/completed保留；started但未完成行不代表实际内核0工作。失败poison且不自动再生成/评分。重复stop拒绝并可把违规使用标失败，但此前完成值和记录不被抹除。

V2正确区分不向混合/selector输入target质量与integrity fence可能hash已登记target bytes；target_reads=0仅是port本身范围，不能外推整条路径0字节访问。选择weight的外部actor仍须独立满足target-free输入合同。

## 4. 费用与registry接入

clone量：image两asset12544B+另一speech32768B=45312B；speech两asset65536B+另一image6272B=71808B。每个weight含端点都执行2乘+1加+1clamp，784或4096元素，没有非零权重计费的不连续。7个私有张量payload分别70400B、202880B，不等于总RSS/归档大小。

两次同模态生成加两encoder，image MAC383488、speech807424；gate每次1944另计。940544的反事实全表不是免费live缓存。validation/hash/allocation/I/O仍未计价，与complete_physical_cost_established=false相符。

port费用明确在terminal扣，旧mask与setup保持原时点。这是新声明目标，不能把旧backup或实际逐时硬件成本自动继承。旧fixed_policy_value没有blend输出/费用分支，必须新建完整terminal/cost备份。

prepaid_setup_fee镜像整个base+selector+replanning extra_setup_fee且不重复扣，正确；金额相等不证明外部invoice实际应用。新registry的PrepaidSelectionInvoice.invoice_id是label、非强制SHA，其manifest只含新增selector/replanning。后继adapter不能直接将label当prepaid_setup_invoice_sha256，或只hash该子invoice冒充whole ledger；应固定包含base extra、selector/replanning manifest、total与episode binding的canonical整单对象，并核total等于同CostContract.extra_setup_fee。

旧join_live_prefix核输出等于原prefix字节，混合后通常不成立。不能删除旧核后冒称原资格仍成立；需要明确control类型和actual decode→cache seals→weight/收费→算术中间物→整对commit→新terminal backup链。新分支未闭合时registry继续拒绝PHYSICAL_CONTROL是正确行为。

原tensor_identity只含shape/dtype/device/sha256，tensor_bytes先detach，不含requires_grad/grad_fn。所以autograd prefix与no_grad live不因这些元数据自动冲突；真正重算字节相等仍须当次join，源码可兼容不等于实际已通过。

## 5. IEEE与严格值桥

t=n/65536及补数都是精确二进制有理，和为1。条件于CPU binary64 round-to-nearest、分离eager两乘一加、无overflow且输入幅度<=1，u=2^-53：两product总绝对误差<=u加subnormal余量，add误差<=u(1+u)加余量，总小于4u=2^-51。clamp投影到含理想输出的区间不放大误差。此为条件推导，不把代码字面当硬件IEEE已合格。

精确评价返回words时，image MSE误差<=2epsilon+epsilon²、speech<=4epsilon+epsilon²；原偏好给保守quality误差2epsilon+3epsilon²/4，单模态可更紧。machine MSE reduction、Fraction→float fee/subtraction、H近似、selector误差均另计。

文稿第71行F_machine/Q_machine应按上下文仅理解为“返回output words上的精确real-lift F/H”，不是当前stop返回Torch scalar。后继记录建议明确此命名，避免漏项。源已保terminal_value_is_strict_interval=false及净盒/H域未核，不能据输出界翻成true。

若gap已在部署格点对全连续域证明，不再重复加量化误差。若理想提案仅取最近65536格点而未重算gap，距离<=2^-17、speech斜率2给额外2^-16 RHS误差。理想连续最优、实际格点最优和同格点word实现必须区分，各自一端/两端实现误差按比较式保留。

## 6. 后继可验证范围

没有发现需要改变本V2数学/逻辑的确定阻断；whole发票接线、非仿射新terminal backup和新registry分支仍是实际未完成接口，不以本文填补。

后继有界owner需绑定真实decoder provenance、no_grad模式、实际mutations/失败前缀、端点与内部权重、相同/不同asset、完整复制/算术费、commit后拒绝tick、一次stop及完整_private原字节。净tariff盒/H域、原machine评分与strict real-lift差异应单独报告。可以先做有限机制资格，但不能称完整NDU/模型收益已完成。

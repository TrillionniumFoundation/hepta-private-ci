# 新调用方有限资格计划（D，尚未执行）

此资格仅验证新 Python 3.14.4 / NumPy 2.3.5 调用方与已完成 R2 资格及保存审计的固定三份 pre-confidence artifact。不会重新编译、重新生成 R2 的32,236案例或改任何原件。全部候选和SOURCE_FREEZE须先发布，再由根代理另行授权唯一资格；首次失败保留并停止，不按结果调参。

## 确切有限组件数量

每profile 80个raw96 vector：anchors 4、onehot 10、正负RNE midpoint 24、零/次正规/正规/单位边界magnitudes 20、r边界8、invalid/priority 14。每profile状态为成功62，Core12=4、13=4、14=3、15=3、16=4。三profile共240个vector，逐一以独立scalar Fraction与有号floor/parity求RNE和整数dot，对比NumPy与真正融合HIA；另核NumPy实际RNE向量全部96整数。

每profile另6个ABI/length fixture：source超768、source null、output null、重叠、source长760、output长16。所有非null指针来自当次存活的两个1024B自有allocation，核完整before/after。状态依次1<<32、2<<32、2<<32、4<<32、10、11；共18次真正FFI，全为预声明拒绝，不截断u64、不因拒绝重试。

以上258次native调用：186成功/72拒绝，成功dot为53,568 Linear MAC。另用实际r=1025及相应真实大B/spent调用三profile的两guarded控制器，共6决策，其中HIA3次状态16；两者均真实执行288-MAC F64回退且完整语义比较。固定组件native共261次，186成功/75拒绝；真实路径额外native决策只按观察报告，不预写常数。

每profile另14个纯严格动作判据fixture，共42项：含STOP两动作菜单的threshold−1、threshold、threshold+1，以及全同分/仅STOP。分别核实数误差界与整数接受阈值，gap等于整数threshold应接受。另100个菜单/责任整数fixture。这些逻辑检查不伪记成神经或native执行。

## 原训练两行与路径

仅解码旧train_inputs.npz前两行id=[1059,205]，读取NPY头和精确前缀，保留原F32/F64 dtype，在实际path内提升F64。资格role核身份时排除整个外部inputs.npz，不打开外部数组或targets。

三seed×两输入×五真实配置=30条新路径；两个guarded的完整semantic record和image逐位相同。legacy/static另与冻结single_path.rollout在同一新环境内比对，共12条原参考。这检验新环境中的原生成器语义，不将旧3.12环境的字节结论自动迁移。

另显式route override fixture核STOP/T/TI/I/IT：三seed×两输入×五路线=30条新路径，另30条旧static路线参考。override仍先真实执行一次旧F64 actor dot，再记录原动作并替换为预定合法动作，真实288费用保留。它只验证路由、载荷、RNG和账本，不能说真实策略自然访问了这些路线或用于HIA效果。自然route/fallback覆盖单列，未访问分支明确保留。

共102条实际生成路径：30真实新配置、30override、42旧参考。另五配置×三seed=15次低于admission的拒绝请求，用禁止generator调用的probe，预期零Linear/零FFI；不计入102条生成路径。静态T admission 8992、普通F64 6080、guarded 6368按不同合同检查。

## 新环境与收尾

先实际核FE_TONEAREST、NumPy/解释器身份、OpenBLAS C getter单线程。getter缺失或数目不符是前置失败，不能默认为通过。原件直接gzip保存，全部attempt/result/异常和两层真实退出保留。source/environment/model身份首末一致仍需owned外层实际wait和最终ECHILD，才可用作正式计时前置。

当前只有源码及AST，没有import fixtures、生成案例、解码参数/输入、调用编译器/模型/native。记录开销属于后继正式路径时钟；该窗口不代表无记录的生产部署延迟。

# 真实冻结策略 → 原native gate → 同一live owner：仅一次FINISH0

本次拟执行旧development第一cohort（seed1011101_mean_matched_steps25）、cap16、eta0=1.0。实际训练已记录该点选择FINISH0；旧144根决定全FINISH0、768子决定全FINISH1仍原样保留。此实验只接通可部署的真实决策/消费边界，不称发现新策略、动态continue、质量改进或速度优势。当前仅源码/协议和旧文件schema准入准备，尚未执行新模型或本审计。

## 1. 冻结依赖与科学动作

POLICY与原三份inference源码来自95a5dde9 / c55224ab；新增plan_semantics.py与owned_planner.py来自已发布6f725900，四组stdlib reference已实际通过，结果为3b0d3c1966076c64b07b4faa797e4562d2657102。原.so仍为44e30028f9dd1ddcf5b9aa829cd92d31379f74a6，已经完成6785项标量验证及另一次固定16NFE真实接线；不重编译、不替换tensor后端或权限策略。

旧HIA runner仅以legacy_hia_runner.py名字导入write/git/load_module三个纯工具函数，不调用其execute或固定16NFE路线。HiaChoice仅复用原字节/平台/ABI加载器与原function对象；不调用其固定SCORES的choose方法。新的actual FFI计数及记录在本runner唯一调用边界维护。

精确源blob、旧equal63c8b045最终protocol8202689a、owner/adapter与数据SHA都列于PROTOCOL。请求准备将它们放在同一新namespace的sources目录；result与execution目录在sources之外。源码、旧资产、冻结参数及既有结果保持只读。

## 2. 模型加载前的合同

先核全部源和最终equal admission。复用已验证schema_admission逐项核旧12cohort/24份NPZ的flat摘要与完整metadata；它不调用Torch。额外核旧FINISH RESULT完整SHA、第一case的key/prefix_step/terminal_sha256，以及OUTPUTS.npz完整SHA和指定FINISH0成员的NPY v1 header：little-endian float32、形状(8,768)、C order。只解析header，不载入旧终点值或计算质量，避免再次在付费模型调用后才发现字段/成员/schema错误。

随后准入原native库，并加载完整冻结POLICY与三份原inference模块。FrozenPlanner构造只加载固定系数，尚不求值head。最后调用完全不改的admission.prepare加载原CPU venv、75个decoder权重、原source AST、原context与noise。其生成路径不载入target；本runner不调用evaluation_inputs或质量模块。

DEVELOPMENT_EXPECTATION.json是从已经执行过的旧DEVELOPMENT_DECISIONS.json只读抽取的唯一指定记录，并保存整文件SHA/Git身份。它只用于之后的独立核验，不输入policy特征，也不替代实际decision。指定原FINISH0终点SHA来自已保存结果，仅用于真实FINISH完成后的字节核验。

## 3. 真实顺序与费用

1. 从同一原始context/noise建立两个独立PrefixCursor，注册一次process owner：cap16、inherited0、reserve2、revision0。cursor内部旧budget50只保留原实现兼容，不能授权模型调用。
2. 原FrozenPlanner在原noise处一次绑定policy、eta0=1、cap16与完整state/model binding。第二planner通过同一进程语义registry访问该绑定；尝试把同一路径重新绑定为eta=.125必须被拒绝。另一个旧revision token在head/native之前被拒绝。
3. 主planner和alias planner各对相同当前state/context/noise作一次原head计算；共两次标量head prepare，零模型/零native。全部真实分数、head0 full列2、eta、live remaining、owner receipt与计划必须逐项相同。调用方没有读未来state或使用目标质量。
4. 将主计划完整记录flush/fsync，再把实际plan.native_arguments送入原.so一次。由真实分数的有序编码产生ID；若实际返回与原plan不符，或原policy此点不再是已注册的FINISH，则保留失败，不强制FINISH，也不扩大成continue实验。实际native调用为1次。
5. accept_native复核同一live owner/token与语义绑定后，原OwnedTerminal.begin正式预留/扣计两次真实CFG decoder调用，原meter独立计量。成功后owner revision0→2、status closed、entered=completed=2；remaining14仍未被消费，但关闭的路径不能用它重开。与旧FINISH0终点逐字比对，原noise状态保留。
6. 保留六个零新增native/模型的拒绝记录：alias重绑risk、初始旧revision、模拟错误返回ID2、关闭后prepare、关闭后的已选计划复用、terminal alias重复交付。模拟ID2不是一次真实native返回，也不表示本试验执行了full continue；真正full列到ID1的通用语义由既有证明及reference覆盖。

只计一次实际支付的2 batch/16 sample NFE，72个Linear层调用，1,097,859,072 Linear MAC；一个conditional和一个unconditional分支。两个planner评估是标量critic重复核对，不重复模型工作。原固定16NFE轨迹、旧schema失败2NFE、historical unknown各保留原身份和账本，不与本次覆盖或抵消。

## 4. 独立审计与实际边界

科学进程成功后只运行一次独立reader。它只导入NumPy和冻结direct_oracle，不导入producer policy、planner、owner、HIA加载器或Torch，也不再次调用模型/native。它从保存的float32原始观察重建70位Decimal统计、head值与eta时钟，核对旧development原记录和实际投影分数，绝对容差2e-12事前固定；这不是统计泛化或统一条件价值误差证明。

十组固定核对：源/native/模型前数据准入；原始当前观察与owner token；独立Decimal分数/risk与alias一致性；一次真实native有序选择和零模型选择成本；唯一terminal非退款操作与unused14关闭；旧FINISH0终点及prefix保持；独立整数层级MAC与真实入口/完成；原先两次decoder完整trace；六个零工作拒绝；75权重、RNG、forward和无训练/质量调用。

当前状态只有k0，terminal eta按实际2 NFE给出eta0D2。这里没有实际在k1重新决策，没有执行受风险影响的continue，也没有把理论全域eta时钟证明冒充多步部署验证。完整旧/新8评价属于独立冻结的离线读者；此接线不重新评分或更新参数。

## 5. 资源与失败保全

仍使用正常HeptaRuntime。优先云资源只能在原CPU资产与精确环境合同满足时使用；本次具体请求拟绑定现存desktop原venv（Python3.12.3、NumPy2.4.6、Torch2.14.1+cpu等原包），单线程CPU，无GPU、安装或模型下载。科学内90秒，独立audit30秒，outer150秒，4GiB、CPU100%、nice5、BLAS1；新的source/request经根审冻结后才允许一次实际派发。

一次create-only namespace，完整CLAIM/START/DISPATCH/END、原生start/status/read、stdout/stderr、MODEL_BINDING、DATA_ADMISSION、FINISH_DATA_ADMISSION、决策、真实FFI、owner/stage/独立meter、NPZ和独立audit均保全。实际模型进入后即付费；验证失败不退款、不将failed owner重开。unknown只调和同一个原身份，禁止自动换key或科学重跑。本文件不声称本次已经成功执行。

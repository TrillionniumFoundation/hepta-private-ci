# 首达完整 law／cap 梯度：实际执行结果

## 已完成结果

冻结源码 [9c5125a4769754602437ec110ad15de7ce9c35b4](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9c5125a4769754602437ec110ad15de7ce9c35b4/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/first_passage_sensitivities) 的248项验收全部通过，实际执行一次，没有重试或修改源码／容差。七组参数的全部25个坐标，共175个解析梯度，对独立mp80完整值复扰动的最大绝对差为4.440892098500626e-16；七个CE的最大差为1.3877787807814457e-16。六个额外mp80对称差分的最大差为9.497957975668214e-14。

248项中，238项包含数值比较，另10项为8个拒绝检查、1个漏law反例和1个左右导数分离检查；全部ID唯一，failures为空、fatal为null。原始记录见 [RESULT.json](results_v1/RESULT.json)、[CASES.jsonl](results_v1/CASES.jsonl) 和 [OPERATORS.jsonl](results_v1/OPERATORS.jsonl)。

## 来源、资源与实际计时

六份使用的源／依赖先从上述commit取回，与本地逐字节比较；五份新文件加原reference kernel全部相同，执行后也全部未改变。独占RUN_ONCE_CLAIM禁止同一wrapper重复执行。完整记录见 [SOURCE_BINDING.json](execution_v1/SOURCE_BINDING.json)、[START.json](execution_v1/START.json)、[END.json](execution_v1/END.json)、[RUN_ONCE.py](execution_v1/RUN_ONCE.py)、[STDOUT.raw.txt](execution_v1/STDOUT.raw.txt) 和 [STDERR.raw.txt](execution_v1/STDERR.raw.txt)。

| 项目 | 实际记录 |
| --- | --- |
| UTC开始／外层结束 | 2026-12-18 09:52:47.271703／09:57:26.126937 |
| America/New_York | 04:52:47–04:57:26 EST |
| 科学脚本wall／CPU | 273.01995843000077／243.242498832秒 |
| 外层总wall | 278.906919295001秒 |
| 子进程user／system CPU | 244.870319／2.539299秒 |
| 子进程peak RSS | 77872 KiB |
| 子进程／wrapper退出码 | 0／0 |
| stderr | 空，0字节 |

科学脚本计时从导入和来源检查后开始，外层包含启动／导入与资源管理；两者不混用。实际环境为Python3.12.16、NumPy2.3.5、SciPy1.17.0、mpmath1.3.0。BLAS和OpenMP相关线程均固定为1。外层墙时上限1200秒、子进程CPU上限1000秒、地址空间上限1GiB。本次是本地CPU数值核验，没有GPU、训练或真实生成器调用。

## 覆盖范围和实际数值

15个Params坐标及两个continuation各5个坐标均进入解析总梯度。hit使用固定v支撑的u=T v，timeout使用固定w支撑的y=b−sigma sqrt(T) w；law与payoff路径变化各计一次，包括mu、sigma、初值、阈值、reset、cap、真实后时间／预算、物理／效用成本、rho、随机折扣及continuation参数。

独立oracle在物理u和未标准化距离b−y上积分原始反射image-pair，不复用生产cap、Value.at、score或标准化核。80位小数完整值复扰动步长固定1e-20；六个额外对称差分步长固定1e-6。生产梯度本身没有使用有限差分或自动微分库。

| 固定情形 | cap | CE | dQ/dmu | dQ/dB | dQ/drho |
| --- | --- | ---: | ---: | ---: | ---: |
| 正漂移，时／预算／状态续值 | budget | 0.072821838138 | 0.433393427773 | 0.258720342841 | −0.123864429817 |
| 负漂移，时／预算／状态续值 | deadline | −0.396468718021 | 0.160446391374 | 0.042249225994 | −0.029829034876 |
| 零漂移，时／预算／状态续值 | budget | −0.211007892916 | 0.391771579505 | 0.036475202848 | −0.118260503860 |
| 正漂移，常数续值，临界费用 | budget | −0.192291881518 | 0.431879375496 | 0.129995899215 | −0.163469280565 |
| 负漂移，常数续值，超临界费用 | budget | −1.427991718442 | 0.110199549903 | −1.138562483918 | −0.040031945136 |
| 正漂移，rho=0 | budget | 0.174674976067 | 0.433700379074 | 0.284823505267 | −0.127599204050 |
| 正漂移，rho=1e-8 | budget | 0.174674974791 | 0.433700379335 | 0.284823505174 | −0.127599204124 |

临界／超临界相对于无限时域的正费用指数矩阈值；当前动作都有有限cap，未使用非法实平方根公式。全部负值和负梯度保留。

## 方法上的直接结论

正漂移常数续值的临界例中，mu的payoff路径贡献为0，但完整dQ/dmu=0.4318793754955159。差额来自真实首达／存活law；只更新continuation会漏掉这一项。

固定cap切换例的budget分支左导数为0.2948529579560427，独立单侧差分为0.2948531232589874；deadline分支右导数为0。接口因此拒绝相等cap处的经典梯度。该单侧差分误差1.6530294466576834e-7使用预注册5e-5容差，不应混入175项复扰动的最大差。

负漂移超临界例实际dQ/dB=−1.1385624839178998。当前动作随预算增加而强制延长等待，负预算导数是合约机制，不能裁成0后称为最优资源影子价格。控制层应显式选择时长，并在嵌套可行域等条件下讨论最优V的预算单调性；对应解析说明合并到上级控制时长文档。

rho=0的风险方向独立满足−Var(q)/2：实际−0.12759920404985634，对照−0.12759920404985628，差5.551115123125783e-17。rho=1e-8时通过稳定expm1与二阶余项计算，没有把质量误差除以小rho来构造梯度。

## 数值边界与剩余连接

七组完整operator中，原始总质量最大残差2.220446049250313e-16；25坐标总质量导数最大残差同样为2.220446049250313e-16。没有对物理分支重归一或中心化score。最大的线性化积分误差估计为3.1323921016187886e-12；它与独立逐点比较共同构成本次证据，不是整个参数域的严格舍入界。

八个拒绝检查覆盖cap相等、零deadline、零budget cap、过小正rho、过大rho、参数幅度、state_scale和continuation系数边界。rho=0、delta=0等非负参数域边界的梯度按可行单侧方向解释。

本次为单cell、常系数、有限预算原子联合CE的完整law／cap／参数梯度提供了实际独立验收。多步控制、未知law校准及真实encoder／generator的参数映射仍需各自的连接与证据。

| 原始文件 | SHA256 |
| --- | --- |
| results_v1/RESULT.json | 6efd617908b59dc133a6f639aaf53fb04bc7bd4c651d2e940b2416c1d6447dbd |
| results_v1/CASES.jsonl | 108a6afa9c1f3bdad3f5a70019e138990ab71394dbb486ce1f75d7e8e15e2ccb |
| results_v1/OPERATORS.jsonl | b0a1f1b9a085851767a384766868b7fb9cd4a7054ba1ab770e4ef99a512def87 |
| execution_v1/SOURCE_BINDING.json | 063fd89a9f0b5f9fd331eace965023679cf89282ddff584d7978eb2825c18e52 |

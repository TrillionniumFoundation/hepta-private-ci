"""Frozen ctmc CPU payload; execute only after independent approval."""
import json
import time
PAYLOAD_STARTED=time.perf_counter()
SOURCE_COMMIT='91a95f434195d249c56f75e8a0da54df0572452d'
REQUEST_ID='hcsn-state-generator-r5-20261230-v1'
FILES=json.loads('{"tools/hcsn/state_generator_20261230_r5/EXECUTION_PROTOCOL_ZH.md":"# R5 CTMC 固定12例执行协议（事前）\\n\\n## 科学身份和准入\\n\\n请求ID固定为 hcsn-state-generator-r5-20261230-v1。源码、输入摘录和本协议全部先提交 Git并逐字节核对，独立审阅完成并由根代理放行后，只进行一次科学面板。不得用新请求规避未知执行，不因失败更换参数、K、精度或门。\\n\\n科学入口为 python -m tools.hcsn.state_generator_20261230_r5.qualify，参数 --output-directory 与完整 --source-commit。实际执行必须由独立父控制包装启动，不能直接在未限额解释器中导入 NumPy 或模型。包装在科学子进程启动导入前设置实际单CPU affinity、RLIMIT_AS软硬均1GiB，以及四个线程变量均1；读取并绑定实际 FE_TONEAREST、CPython3.12/3.13/3.14、NumPy2.3.5。科学源码自身复查资源与舍入状态，并在预检中用四个固定乘法检查 Python/NumPy 的逐渐下溢及次正常输入；这不是新金融或轨迹求值，成本计入预检。此版本不依赖 mpmath、SciPy 或 Gaussian 程序。\\n\\n## 固定面板\\n\\nD=.32；mu=-.2,0,.2；a=.85；h=.2；R=4。fresh为活动.45，mixed为半份活动.25、四分之一活动1.25、四分之一不应期年龄.1。时刻 .2,.6,1.2。所有原始物理设置与原R4相同。\\n\\n均匀格距 coarse=.125、fine=.0625，活动节点31/63，六次首达含两吸收态的计算维数188/380。初态和reset仅在事件边界做相邻正hat；实际质量归一到2^48并单列字节误差。上出口失败从不回注。原42/78重心网格结果不改变。\\n\\nK固定192/512，Poisson区间整数分母2^512，exp缩放512和Taylor48阶固定。每格共享12张u=.1至1.2的权重表。无选择性增大K、无路径模拟、无全节点真值表。\\n\\n## 输入和判定门\\n\\nREFERENCE_INPUTS.json是固定R4原件的只读摘录，保留原失败 acceptance、39行已算参考及来源。新参考/金融/Gaussian/路径/LP/优化调用严格0。\\n\\n每个CDF与累计事件的数值误差上界<=1e-10；固定Poisson尾<=1e-20。所有36个点的“保存参考误差上界+CTMC数值误差”分别须<=coarse .02或fine .01。任何失败按实际保存，不使用原total-nodal-defect，也不把点对照通过称为全空间弱误差证明。完整理论空间条件仍开放。\\n\\n## 科学预算\\n\\n科学墙钟<=180秒，总子流程含归档<=240秒，实际1CPU、1GiB地址空间。父进程施加240秒外部硬超时；先TERM并保留限定清理宽限，再KILL时仅汇报已持久化证据及未知部分。父控制面实际限额和成本另外记录，不能用提交请求值冒称所有限制已直接读回。\\n\\n固定操作上限同时作为完整面板预期计数：\\n\\n| 项 | 上限 |\\n|---|---:|\\n| 权重表 | 24 |\\n| Taylor项 | 1176 |\\n| 外向平方 | 216 |\\n| Poisson递推 | 8472 |\\n| 生成元 | 6 |\\n| 生成元行 | 1704 |\\n| 矩阵幂步 | 2112 |\\n| 幂行分量 | 691968 |\\n| CDF查询 | 240 |\\n| 加权项及同输入有理点积项 | 84720 |\\n| 累计分量 | 72 |\\n| 最终检查点 | 36 |\\n\\n完整面板的计数应恰好等于表值，超限在工作前拒绝。每个幂行3乘2加，初态观察2乘1加，加权项1乘1加。所有实际数组、精确有理前缀及日志均计入成本；没有速度优势的预设。\\n\\n## 部分结果与归档\\n\\n每个模型、格式、分量和点记录在工作前挂载。scope事件逐项写压缩日志并flush/fsync；阶段PROGRESS用临时文件替换。正常异常或TERM尽量finally保存已生成的幂数组、源身份、结果、精确误差、日志和异常。内存数组在归档前可能尚未落盘，OS强杀不能声称保留所有未归档前缀。\\n\\n保存 RESULTS.json、POWERS_AND_GENERATORS.npz、REQUESTS.jsonl.gz、源manifest、协议、参考摘录、artifact manifest、原始ZIP及独立 EXECUTION_RECEIPT。科学 acceptance与最终 receipt必须分别读取；exit0只表示正常完成路径，不能替代误差门。\\n\\n## 资源生命周期\\n\\n优先HeptaRuntime Colab，其次Kaggle，使用fresh inventory及正常plan/execute/collect/release。隔离其他owner未知资源；未知执行仅查询恢复同一request。云不可用且本面板未科学提交时，须按根代理许可使用一次明确标注的ROG CPU回退，不隐藏provider差别。结束回收本任务资源并保存原job及终态；不得为凑时长安排周期任务或循环重跑。\\n","tools/hcsn/state_generator_20261230_r5/NUMERICS_ZH.md":"# R5 固定 CTMC 原型的数值合同\\n\\n## 1. 研究对象和旧结果\\n\\n本文件实现同目录 THEORY_ZH.md 的连续时间生成元方向。原 R4 重心投影的失败仍有效：12 例均未通过其完整门，36 点中只有21点通过 split 门，另有5个 fine 真实误差下界超过 .01。新的生成元不能改写原失败结果。\\n\\n新原型只比较同一固定布朗首达/reset 模型的36个保存参考点。这里没有证明 THEORY_ZH.md 式(23)要求的全时间首达 CDF 空间误差，因此不得把下述数值区间升级为对原扩散的全域空间误差界。\\n\\n固定 D=8/25，mu=-1/5,0,1/5，reset a=17/20，h=1/5，R=4。观察时刻 .2,.6,1.2；fresh 初态 x=.45；mixed 为 .5 delta_.25 +.25 delta_1.25 +.25 refractory-age-.1。均来自原 R4。累计事件是到达零的次数，不应期结束不另算事件。\\n\\n## 2. 空间生成元与一次投影\\n\\n均匀网格 coarse delta=1/8、fine delta=1/16，瞬态活动节点为 delta,2delta,...,R-delta，分别31和63个。零为下吸收出口，R为上失败出口，均不作活动代表。与 R4 带锚点网格的42/78状态数不同，此处没有声称同维度成本。\\n\\n活动跳率 r_plus=D/delta^2+mu/(2delta)、r_minus=D/delta^2-mu/(2delta) 严格正。nu=r_plus+r_minus=2D/delta^2。在无边界内部，Qx=mu、Qx^2=2mu x+2D。不存在每个有限时间步再做空间投影的额外方差注入。\\n\\n四个固定初态/reset 距离均严格处于活动节点范围。先用相邻两节点的正 hat 权重定义理想网格初始分布及 reset 分布；它们保持均值。实际存储分布的两项取分母2^48的非负整数且和精确为1。它们的实际均值偏差和全 L1 差 epsilon_alpha 单独保存，不把实际舍入权重称为精确保均值。\\n\\n## 3. 一条六次首达序列\\n\\n使用六个相同瞬态活动块。每一块的下出口进入下一块的理想 reset 分布，最后一块的下出口进入 success。所有块的上出口进入 failure。success/failure 均吸收。\\n\\n总维数为6*31+2=188和6*63+2=380。令 Q6 为该增广生成元，P=I+Q6/nu。所有行非负且和1；每行至多3个非零。计算一次 v_j=P^j e_success。若需要第 n 次下命中的分布，从第6-n块的初始分布取 v_j 即可，因为它还需恰好 n 次下命中。\\n\\n确定不应期仅把观察时间改为 u=T-(n-1)h。u<=0 的该项为零，因为初始活动等待时间严格为正。T<=1.2 最多6项。mixed 的原始不应期年龄为 .1，剩余时间 .1，因此其相应项从 a 出发，在 T-.1 求累计事件。这个构造没有用指数等待时间替换确定 h；也没有声称是任意在线历程的有限状态齐次日历时间 Markov 闭合。\\n\\n## 4. 有理 Poisson 权重区间\\n\\ncoarse 固定 K=192，fine 固定 K=512。每格只构造 u=.1,.2,...,1.2 的12张权重表，在三个漂移之间共享。z=nu*u 最大为24576/125=196.608。\\n\\n为包围 exp(-z)，先令 x=z/512<2/5，取正 Taylor 和 S=sum_(j=0)^48 x^j/j!。余项满足\\n\\n0<exp(x)-S<= [x^49/49!]/[1-x/50] = R48。\\n\\n故 exp(-x) 在 [1/(S+R48),1/S] 中。端点先按分母2^512向外取整，再连续平方9次，每次均向外取整，得到 exp(-z) 的有理区间。没有调用浮点 exp 或把高精度点值当作区间。\\n\\n再用 w_(j+1)=w_j*z/(j+1) 的非负区间递推，直至 K+1。每步端点仍向外取到同一分母。利用已证明的单项概率<=1可取区间交集。有限 Poisson 尾满足\\n\\ntau_K <= upper(w_(K+1)) / [1-z/(K+2)]。\\n\\n固定尾门为1e-20。尾门失败即保存失败，不能更换 K。取每个区间中点转实际 F64，允许极小值下溢为0，但逐项用实际解码有理数计算最大端点差，并累加成 epsilon_weights。保存每个权重的上下整数、实际 hex、精确有理值和误差。有限部分和只作当前时刻概率的包围，不声称整个时间函数本身就是 CDF。\\n\\n## 5. 同一存储矩阵、乘加与总数值界\\n\\n理想 P 每行以精确 Fraction 构造。实际存储 P_hat 每行前三槽的非负整数以2^48为分母，前若干项向下取整、最后项补足行和。它保持概率质量；实际 F64 转换精确。保存全行 L1 差的最大值 epsilon_P。reset 分布在矩阵行中的存储误差已包含其中，不另重复加收。\\n\\n两套矩阵均为随机矩阵，因而\\n\\n||P^j-P_hat^j||_infinity <= j epsilon_P。\\n\\n用完整正 Poisson 权重求和得生成元存储误差 z epsilon_P。初始分布的 epsilon_alpha 只加一次；它不按每步乘 j。\\n\\nF64 矩阵幂每行使用三个独立乘法、两个独立加法，不调用 BLAS 点积。令 u_round=2^-53、eta=2^-1074。对累计 k 个正运算阶段，使用\\n\\nE(k)=(k*u_round+k*eta)/(1-k*u_round)。\\n\\n逐步正矩阵行和为1，递推可得幂误差 E(5j)；再加两个乘法和一个加法的初态观察，统一用 E(5K+3) 包围所有 j。正常/次正常舍入均已含在保守 eta 项内。实际运行要求 IEEE binary64、FE_TONEAREST、固定 NumPy2.3.5，并在导入后用四个固定ABI乘法检查逐渐下溢及次正常输入未被flush；再核对有限、非负和该值上界。\\n\\n最后的加权和按明确顺序执行 F64 乘加，同时用 Fraction 对同一组实际 F64 输入求精确点积，直接记录实际加权和舍入差 E_sum。其与经典 gamma_(2(K+1)) 加次正常项的界还要相容。\\n\\n得到每个理想有限网格 CTMC 的当前 CDF 数值误差：\\n\\nE_num <= tau_K + epsilon_weights\\n       + stored_weight_mass * E(5K+3)\\n       + E_sum + epsilon_alpha + z epsilon_P。\\n\\n所有项均为保存的精确有理上界。CDF 真值的包围再与[0,1]相交，这是数学概率范围，不是裁切未合格的点估计。\\n\\n累计事件逐项相加，再以实际 F64 结果对精确有理同输入和计算加法误差；mixed 权重组合也如此。CDF与最终累计事件的固定数值门均为1e-10。\\n\\n## 6. 保存参考的点对照\\n\\n原 R4 RESULTS 的完整 SHA256、执行ID及固定提交写入 REFERENCE_INPUTS.json。只摘录已保存的39行参考（36个初态分量及3个上尾值）、原始最终点区间和元数据。原科学 acceptance=false 明确保留；失败来自逼近门，不把已完成的参考原语重新求一遍。新 Gaussian/参考/金融/随机路径调用均为零。\\n\\n对每个新累计事件 F64 值 q，保存原目标区间 [l,u]，先得到 max(|q-l|,|q-u|)，再加 CTMC 数值误差得到理想有限 CTMC 与该扩散真值的保守点误差上界。类似地保存严格误差下界 max(0,l-q,q-u)-E_num 的非负部分。\\n\\n固定 coarse门.02、fine门.01。这个资格只覆盖既定36个点，不证明其他初态、时刻、漂移、边界、在线耦合、长期率或参数梯度。保存的 Brownian M_R 不是 CTMC 尾误差，此处不借它填补尚未证明的空间界。\\n\\n## 7. 成本和未闭合项\\n\\n两格共24张权重表，6个共享生成元，2112次稀疏矩阵幂更新，691968个行分量更新；12例、72个累计分量、240个 CDF项、84720个加权项，最终36点。原始幂数组全部保留，不能把共享计算误称零成本。精确有理区间和点积的时间、日志、内存、包装及归档均分别记录。\\n\\n仍未闭合：全时间首达空间误差、边界角点与初态正则性、任意移动边界、一般金融参数梯度、连续在线 age 状态的有限近似误差，以及大模型或运行时收益。本文件不将经典 birth-death 逼近或 uniformization 称为新的数学发明。\\n","tools/hcsn/state_generator_20261230_r5/README.md":"# 连续时间生成元：固定首达/reset 原型\\n\\n理论起点见 [THEORY_ZH.md](THEORY_ZH.md)，数值包围与共享六次首达构造见 [NUMERICS_ZH.md](NUMERICS_ZH.md)，固定12例和预算见 [EXECUTION_PROTOCOL_ZH.md](EXECUTION_PROTOCOL_ZH.md)。\\n\\n当前状态：三份 Python 源仅做 AST 解析和文件身份检查，模型导入与科学运行均为0；独立审阅及资源包装准入后才可运行一次面板。参考为原 R4 保存的39个值，新参考求值为0。原重心投影失败结果保持不变。\\n\\n本原型只资格有限 CTMC 的数值运算和既定36个参考点，空间统一误差式(23)仍未闭合。没有声称有限状态精确闭合、移动边界、全网梯度或性能优势。\\n","tools/hcsn/state_generator_20261230_r5/REFERENCE_INPUTS.json":"{\\n  \\"schema\\": \\"hepta.hcsn.ctmc.frozen-reference-input.v1\\",\\n  \\"source_commit\\": \\"9ce173ce79e0dc88171858e138f1937c68f43a9e\\",\\n  \\"source_science_commit\\": \\"c55e33d0433666cfbec1573bfe14aba8e971b7a1\\",\\n  \\"source_execution_id\\": \\"e6475acb-cef9-4c54-8ea8-dd6218b12ff5\\",\\n  \\"source_path\\": \\"tools/hcsn/state_barycentric_20261230_r4/results/RESULTS.json\\",\\n  \\"source_sha256\\": \\"4fcebf11262eaf2780d280599e41061c494be31b0fc8843c4d81fab556f0cb28\\",\\n  \\"source_bytes\\": 3092711,\\n  \\"source_acceptance\\": false,\\n  \\"original_reference_requests\\": 39,\\n  \\"new_reference_evaluations\\": 0,\\n  \\"references\\": {\\n    \\"status\\": \\"completed\\",\\n    \\"drifts\\": {\\n      \\"0\\": {\\n        \\"status\\": \\"completed\\",\\n        \\"components\\": [\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.20846835079976977,\\n              0.20846835079977016\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.4846950027981958,\\n              0.4846950027981961\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.0004760973616083579,\\n              0.00047609736160869257\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"1/10\\",\\n            \\"enclosure\\": [\\n              0.00077965041255416,\\n              0.000779650412554629\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.4779146812884773,\\n              0.4779146812884789\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.7163279177047581,\\n              0.71632791770476\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.04371003139576749,\\n              0.043710031395768796\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"1/2\\",\\n            \\"enclosure\\": [\\n              0.13304631531864697,\\n              0.13304631531864805\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.7144308112152702,\\n              0.7144308112152725\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.9509994111966282,\\n              0.9509994111966302\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.16246655016612627,\\n              0.16246655016612851\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"11/10\\",\\n            \\"enclosure\\": [\\n              0.336267838954156,\\n              0.3362678389541582\\n            ]\\n          }\\n        ],\\n        \\"targets\\": {\\n          \\"fresh@1/5\\": [\\n            \\"938857986980385/4503599627370496\\",\\n            \\"3755431947921547/18014398509481984\\"\\n          ],\\n          \\"mixed@1/5\\": [\\n            \\"8742799706376763/36028797018963968\\",\\n            \\"8742799706376777/36028797018963968\\"\\n          ],\\n          \\"fresh@3/5\\": [\\n            \\"8609345522262703/18014398509481984\\",\\n            \\"2152336380565683/4503599627370496\\"\\n          ],\\n          \\"mixed@3/5\\": [\\n            \\"7248148103698871/18014398509481984\\",\\n            \\"7248148103698899/18014398509481984\\"\\n          ],\\n          \\"fresh@6/5\\": [\\n            \\"804377583792773/1125899906842624\\",\\n            \\"6435020670342205/9007199254740992\\"\\n          ],\\n          \\"mixed@6/5\\": [\\n            \\"2702985299197087/4503599627370496\\",\\n            \\"5405970598394193/9007199254740992\\"\\n          ]\\n        },\\n        \\"tail\\": {\\n          \\"status\\": \\"completed\\",\\n          \\"distance\\": \\"4\\",\\n          \\"time\\": \\"6/5\\",\\n          \\"enclosure\\": [\\n            0.000005011672175499205,\\n            0.000005011672176725978\\n          ]\\n        }\\n      },\\n      \\"-1/5\\": {\\n        \\"status\\": \\"completed\\",\\n        \\"components\\": [\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.23904687746164224,\\n              0.23904687746164266\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.5227304195235659,\\n              0.5227304195235664\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.0006997690732697604,\\n              0.000699769073270365\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"1/10\\",\\n            \\"enclosure\\": [\\n              0.001014087946832281,\\n              0.001014087946832858\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.5492294229826779,\\n              0.54922942298268\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.7801710752101341,\\n              0.7801710752101362\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.0637136916304771,\\n              0.06371369163047996\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"1/2\\",\\n            \\"enclosure\\": [\\n              0.17179095754368973,\\n              0.1717909575436912\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.8490142846080242,\\n              0.8490142846080319\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              1.0776578135929806,\\n              1.0776578135929888\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.2382244379345126,\\n              0.23822443793452266\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"11/10\\",\\n            \\"enclosure\\": [\\n              0.4404294827410741,\\n              0.440429482741081\\n            ]\\n          }\\n        ],\\n        \\"targets\\": {\\n          \\"fresh@1/5\\": [\\n            \\"8612571426082661/36028797018963968\\",\\n            \\"2153142856520669/9007199254740992\\"\\n          ],\\n          \\"mixed@1/5\\": [\\n            \\"4716055571000207/18014398509481984\\",\\n            \\"589506946375027/2251799813685248\\"\\n          ],\\n          \\"fresh@3/5\\": [\\n            \\"4947018849371401/9007199254740992\\",\\n            \\"1236754712342855/2251799813685248\\"\\n          ],\\n          \\"mixed@3/5\\": [\\n            \\"2021943744366999/4503599627370496\\",\\n            \\"4043887488734017/9007199254740992\\"\\n          ],\\n          \\"fresh@6/5\\": [\\n            \\"1911810207896463/2251799813685248\\",\\n            \\"7647240831585921/9007199254740992\\"\\n          ],\\n          \\"mixed@6/5\\": [\\n            \\"1595383024966075/2251799813685248\\",\\n            \\"6381532099864375/9007199254740992\\"\\n          ]\\n        },\\n        \\"tail\\": {\\n          \\"status\\": \\"completed\\",\\n          \\"distance\\": \\"4\\",\\n          \\"time\\": \\"6/5\\",\\n          \\"enclosure\\": [\\n            0.00001689988163376639,\\n            0.00001689988164548279\\n          ]\\n        }\\n      },\\n      \\"1/5\\": {\\n        \\"status\\": \\"completed\\",\\n        \\"components\\": [\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.18044204983986104,\\n              0.18044204983986137\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.4471150217809308,\\n              0.44711502178093115\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"1/5\\",\\n            \\"enclosure\\": [\\n              0.00032037762727890146,\\n              0.00032037762727917825\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"1/10\\",\\n            \\"enclosure\\": [\\n              0.0005961515498216045,\\n              0.0005961515498219437\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.4098699793102647,\\n              0.40986997931026553\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.6526923585447046,\\n              0.6526923585447056\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"3/5\\",\\n            \\"enclosure\\": [\\n              0.02915832339031873,\\n              0.029158323390319554\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"1/2\\",\\n            \\"enclosure\\": [\\n              0.10094795267364279,\\n              0.1009479526736434\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"9/20\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.5907333712094354,\\n              0.5907333712094368\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"1/4\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.8328365979048796,\\n              0.8328365979048812\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"5/4\\",\\n            \\"time\\": \\"6/5\\",\\n            \\"enclosure\\": [\\n              0.1059676660906321,\\n              0.10596766609063361\\n            ]\\n          },\\n          {\\n            \\"status\\": \\"completed\\",\\n            \\"distance\\": \\"17/20\\",\\n            \\"time\\": \\"11/10\\",\\n            \\"enclosure\\": [\\n              0.24868036449414457,\\n              0.24868036449414602\\n            ]\\n          }\\n        ],\\n        \\"targets\\": {\\n          \\"fresh@1/5\\": [\\n            \\"6501109987366133/36028797018963968\\",\\n            \\"6501109987366145/36028797018963968\\"\\n          ],\\n          \\"mixed@1/5\\": [\\n            \\"8062763542858333/36028797018963968\\",\\n            \\"1007845442857293/4503599627370496\\"\\n          ],\\n          \\"fresh@3/5\\": [\\n            \\"1845890286092061/4503599627370496\\",\\n            \\"7383561144368259/18014398509481984\\"\\n          ],\\n          \\"mixed@3/5\\": [\\n            \\"808109587732403/2251799813685248\\",\\n            \\"808109587732405/2251799813685248\\"\\n          ],\\n          \\"fresh@6/5\\": [\\n            \\"1330213295227065/2251799813685248\\",\\n            \\"5320853180908273/9007199254740992\\"\\n          ],\\n          \\"mixed@6/5\\": [\\n            \\"284334935073723/562949953421312\\",\\n            \\"2274679480589791/4503599627370496\\"\\n          ]\\n        },\\n        \\"tail\\": {\\n          \\"status\\": \\"completed\\",\\n          \\"distance\\": \\"4\\",\\n          \\"time\\": \\"6/5\\",\\n          \\"enclosure\\": [\\n            0.0000013870264127300822,\\n            0.0000013870264133480838\\n          ]\\n        }\\n      }\\n    },\\n    \\"full_nodal_reference_table\\": false,\\n    \\"top_level_value_requests\\": 39\\n  }\\n}\\n","tools/hcsn/state_generator_20261230_r5/SOURCE_MANIFEST.json":"{\\n  \\"schema\\": \\"hepta.hcsn.ctmc-source-manifest.v1\\",\\n  \\"request_id\\": \\"hcsn-state-generator-r5-20261230-v1\\",\\n  \\"files\\": [\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/arithmetic.py\\",\\n      \\"bytes\\": 9344,\\n      \\"sha256\\": \\"18856699c5f4fc15ca1cc1c423a22f8fdc3b0fd276e4cddb467e025c36622d2f\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/model.py\\",\\n      \\"bytes\\": 12830,\\n      \\"sha256\\": \\"8d4ad36875b1af0d83e6b732e1704c2347cb47ef4d19aa1fe3416fe1dff573b7\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/qualify.py\\",\\n      \\"bytes\\": 21345,\\n      \\"sha256\\": \\"db99a300a12e67b3c6f7aff7cfed82111416175be62eba5d5393eca62710a797\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/NUMERICS_ZH.md\\",\\n      \\"bytes\\": 7457,\\n      \\"sha256\\": \\"27d92a905fb901a688801fe727d889a2387dd60ee82bba3025871b765c4d3aaa\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/EXECUTION_PROTOCOL_ZH.md\\",\\n      \\"bytes\\": 4375,\\n      \\"sha256\\": \\"6e99267ddc82715ca23345d6f0ba352a114b7a5b9a4dcd7993779acbc863fe08\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/REFERENCE_INPUTS.json\\",\\n      \\"bytes\\": 12391,\\n      \\"sha256\\": \\"7afa43f15c90b5c9976d15e2957df78ea3f51b0f27d6c0f42e3c22fcf7f194ee\\"\\n    }\\n  ]\\n}\\n","tools/hcsn/state_generator_20261230_r5/STATIC_CHECK.json":"{\\n  \\"scope\\": \\"AST and byte identity only\\",\\n  \\"model_imports\\": 0,\\n  \\"scientific_runs\\": 0,\\n  \\"new_financial_evaluations\\": 0,\\n  \\"new_reference_evaluations\\": 0,\\n  \\"parsed\\": [\\n    \\"tools/hcsn/state_generator_20261230_r5/arithmetic.py\\",\\n    \\"tools/hcsn/state_generator_20261230_r5/model.py\\",\\n    \\"tools/hcsn/state_generator_20261230_r5/qualify.py\\"\\n  ],\\n  \\"manifest_sha256\\": \\"a697ad5ac779d6d78ba52b38ef9e5ee782384d4a997da67bac0df4e1222b77ec\\",\\n  \\"files\\": [\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/arithmetic.py\\",\\n      \\"bytes\\": 9344,\\n      \\"sha256\\": \\"18856699c5f4fc15ca1cc1c423a22f8fdc3b0fd276e4cddb467e025c36622d2f\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/model.py\\",\\n      \\"bytes\\": 12830,\\n      \\"sha256\\": \\"8d4ad36875b1af0d83e6b732e1704c2347cb47ef4d19aa1fe3416fe1dff573b7\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/qualify.py\\",\\n      \\"bytes\\": 21345,\\n      \\"sha256\\": \\"db99a300a12e67b3c6f7aff7cfed82111416175be62eba5d5393eca62710a797\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/NUMERICS_ZH.md\\",\\n      \\"bytes\\": 7457,\\n      \\"sha256\\": \\"27d92a905fb901a688801fe727d889a2387dd60ee82bba3025871b765c4d3aaa\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/EXECUTION_PROTOCOL_ZH.md\\",\\n      \\"bytes\\": 4375,\\n      \\"sha256\\": \\"6e99267ddc82715ca23345d6f0ba352a114b7a5b9a4dcd7993779acbc863fe08\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/REFERENCE_INPUTS.json\\",\\n      \\"bytes\\": 12391,\\n      \\"sha256\\": \\"7afa43f15c90b5c9976d15e2957df78ea3f51b0f27d6c0f42e3c22fcf7f194ee\\"\\n    }\\n  ],\\n  \\"root\\": \\"/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_r5_source_v1\\",\\n  \\"python\\": \\"3.14.4 (main, Aug 20 2026, 10:41:58) [GCC 15.2.0]\\",\\n  \\"seconds\\": 0.006628667993936688,\\n  \\"preparation_job_id\\": \\"1a2cc1f3a11-13a23-47cc\\",\\n  \\"preparation_terminal\\": \\"succeeded\\",\\n  \\"preparation_exit_code\\": 0\\n}\\n","tools/hcsn/state_generator_20261230_r5/STATUS.json":"{\\n  \\"schema\\": \\"hepta.hcsn.state-generator.prototype-preexecution.v1\\",\\n  \\"status\\": \\"source_frozen_waiting_independent_review_and_runner\\",\\n  \\"science_executed\\": false,\\n  \\"model_imports\\": 0,\\n  \\"reference_evaluations\\": 0,\\n  \\"original_barycentric_science_commit\\": \\"c55e33d0433666cfbec1573bfe14aba8e971b7a1\\",\\n  \\"original_barycentric_result_commit\\": \\"9ce173ce79e0dc88171858e138f1937c68f43a9e\\",\\n  \\"original_barycentric_acceptance\\": false,\\n  \\"reference_rows\\": 39,\\n  \\"reference_points\\": 36,\\n  \\"global_spatial_weak_bound_proved\\": false,\\n  \\"dimensions\\": [\\n    188,\\n    380\\n  ],\\n  \\"poisson_K\\": [\\n    192,\\n    512\\n  ],\\n  \\"science_seconds\\": 180,\\n  \\"total_seconds\\": 240,\\n  \\"child_address_space_bytes\\": 1073741824,\\n  \\"actual_cpu_affinity_count\\": 1,\\n  \\"request_id\\": \\"hcsn-state-generator-r5-20261230-v1\\",\\n  \\"source_hashes\\": [\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/arithmetic.py\\",\\n      \\"bytes\\": 9344,\\n      \\"sha256\\": \\"18856699c5f4fc15ca1cc1c423a22f8fdc3b0fd276e4cddb467e025c36622d2f\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/model.py\\",\\n      \\"bytes\\": 12830,\\n      \\"sha256\\": \\"8d4ad36875b1af0d83e6b732e1704c2347cb47ef4d19aa1fe3416fe1dff573b7\\"\\n    },\\n    {\\n      \\"path\\": \\"tools/hcsn/state_generator_20261230_r5/qualify.py\\",\\n      \\"bytes\\": 21345,\\n      \\"sha256\\": \\"db99a300a12e67b3c6f7aff7cfed82111416175be62eba5d5393eca62710a797\\"\\n    }\\n  ]\\n}\\n","tools/hcsn/state_generator_20261230_r5/arithmetic.py":"\\"\\"\\"Outward rational Poisson weights and exact byte-error accounting.\\n\\nNo exponential, Gaussian, trajectory, or scientific work is performed at import.\\nThe finite panel uses rational Taylor bounds, not high-precision point estimates.\\n\\"\\"\\"\\nfrom contextlib import contextmanager\\nfrom fractions import Fraction as F\\nimport json\\nimport math\\nimport time\\n\\nDEN = 1 << 48\\nPOISSON_DEN = 1 << 512\\nUNIT = F(1, 1 << 53)\\nTINY = F(1, 1 << 1074)\\nMAX_SECONDS = 180.\\nLIMITS = {\\n    \\"weight_table\\": 24, \\"exp_series_term\\": 1176, \\"exp_square\\": 216,\\n    \\"poisson_update\\": 8472, \\"generator\\": 6, \\"generator_row\\": 1704,\\n    \\"power_step\\": 2112, \\"power_components\\": 691968,\\n    \\"cdf_query\\": 240, \\"weighted_terms\\": 84720,\\n    \\"component_count\\": 72, \\"checkpoint\\": 36,\\n}\\nGRID_DATA = {\\n    \\"coarse\\": {\\"delta\\": F(1, 8), \\"intervals\\": 32, \\"K\\": 192,\\n               \\"tolerance\\": F(1, 50)},\\n    \\"fine\\": {\\"delta\\": F(1, 16), \\"intervals\\": 64, \\"K\\": 512,\\n             \\"tolerance\\": F(1, 100)},\\n}\\nD, H, RESET, RADIUS = F(8, 25), F(1, 5), F(17, 20), F(4)\\nTIMES = (F(1, 5), F(3, 5), F(6, 5))\\nMU_VALUES = (F(-1, 5), F(0), F(1, 5))\\nDISTANCES = (F(9, 20), F(1, 4), F(5, 4), RESET)\\nNUMERIC_GATE = F(1, 10**10)\\n\\n\\ndef require(condition, message):\\n    if not condition:\\n        raise ValueError(message)\\n\\n\\ndef real_fraction(value):\\n    if not isinstance(value, F):\\n        raise ValueError(\\"This frozen panel accepts explicit Fraction coordinates only\\")\\n    return value\\n\\n\\ndef dyadic(value):\\n    value = float(value)\\n    require(math.isfinite(value), \\"Finite binary64 value required\\")\\n    return F.from_float(value)\\n\\n\\ndef outward(value, up=True):\\n    value = F(value)\\n    candidate = float(value)\\n    require(math.isfinite(candidate), \\"Finite display required\\")\\n    if (up and dyadic(candidate) < value) or (not up and dyadic(candidate) > value):\\n        candidate = math.nextafter(candidate, math.inf if up else -math.inf)\\n    return candidate\\n\\n\\ndef wire(value):\\n    if isinstance(value, F):\\n        return str(value)\\n    if isinstance(value, dict):\\n        return {str(k): wire(v) for k, v in value.items()}\\n    if isinstance(value, (tuple, list)):\\n        return [wire(v) for v in value]\\n    return value\\n\\n\\ndef ceil_ratio(numerator, denominator):\\n    require(denominator > 0, \\"Positive integer denominator required\\")\\n    return -((-numerator)//denominator)\\n\\n\\ndef floor_scaled(value, denominator):\\n    value = F(value)\\n    return value.numerator*denominator//value.denominator\\n\\n\\ndef ceil_scaled(value, denominator):\\n    value = F(value)\\n    return ceil_ratio(value.numerator*denominator, value.denominator)\\n\\n\\ndef arithmetic_envelope(operations):\\n    require(type(operations) is int and 0 <= operations < 1 << 52,\\n            \\"Admitted arithmetic operation count\\")\\n    return (operations*UNIT+operations*TINY)/(1-operations*UNIT)\\n\\n\\nclass Budget:\\n    def __init__(self, hook=None):\\n        self.started = time.perf_counter()\\n        self.hook = hook\\n        self.counts = {key: 0 for key in LIMITS}\\n        self.events = []\\n        self.blocked = []\\n\\n    def tick(self, kind, amount=1):\\n        require(kind in LIMITS and type(amount) is int and amount >= 0,\\n                \\"Declared operation and nonnegative integer amount\\")\\n        elapsed = time.perf_counter()-self.started\\n        if elapsed > MAX_SECONDS or self.counts[kind]+amount > LIMITS[kind]:\\n            event = dict(kind=kind, amount=amount, previous=self.counts[kind],\\n                         elapsed_seconds=elapsed, status=\\"rejected_before_work\\")\\n            self.blocked.append(event)\\n            if self.hook is not None:\\n                self.hook(\\"budget_rejected\\", event)\\n            raise TimeoutError(\\"Frozen time or operation cap\\")\\n        self.counts[kind] += amount\\n\\n    @contextmanager\\n    def scope(self, kind, **metadata):\\n        event = dict(index=len(self.events), kind=kind, status=\\"started\\", **metadata)\\n        self.events.append(event)\\n        if self.hook is not None:\\n            self.hook(\\"started\\", event)\\n        began = time.perf_counter()\\n        try:\\n            self.tick(kind)\\n            yield event\\n            event[\\"status\\"] = \\"completed\\"\\n        except BaseException as error:\\n            event.update(status=\\"failed\\", error_type=type(error).__name__,\\n                         error=str(error))\\n            raise\\n        finally:\\n            event[\\"seconds\\"] = time.perf_counter()-began\\n            if self.hook is not None:\\n                self.hook(event[\\"status\\"], event)\\n\\n    def receipt(self):\\n        return dict(limits=LIMITS, counts=dict(self.counts),\\n                    elapsed_seconds=time.perf_counter()-self.started,\\n                    seconds_limit=MAX_SECONDS, blocked=self.blocked,\\n                    event_status_counts={name: sum(e[\\"status\\"] == name for e in self.events)\\n                         for name in (\\"started\\", \\"completed\\", \\"failed\\")},\\n                    events=len(self.events))\\n\\n\\ndef exp_negative_interval(z, budget):\\n    \\"\\"\\"A rational interval for exp(-z), on 0<z<=196.608.\\"\\"\\"\\n    real_fraction(z)\\n    require(0 < z <= F(24576, 125), \\"Frozen maximum Poisson argument\\")\\n    x = z/512\\n    require(0 < x < F(2, 5), \\"Taylor argument contract\\")\\n    term, partial = F(1), F(1)\\n    budget.tick(\\"exp_series_term\\")\\n    for n in range(1, 49):\\n        budget.tick(\\"exp_series_term\\")\\n        term *= x/n\\n        partial += term\\n    following = term*x/49\\n    remainder = following/(1-x/50)\\n    lo = floor_scaled(1/(partial+remainder), POISSON_DEN)\\n    hi = ceil_scaled(1/partial, POISSON_DEN)\\n    for _ in range(9):\\n        budget.tick(\\"exp_square\\")\\n        lo = lo*lo//POISSON_DEN\\n        hi = ceil_ratio(hi*hi, POISSON_DEN)\\n    require(0 <= lo <= hi <= POISSON_DEN, \\"Exponential probability enclosure\\")\\n    return lo, hi\\n\\n\\ndef poisson_table(grid, duration, budget, record):\\n    require(grid in GRID_DATA, \\"Frozen grid\\")\\n    real_fraction(duration)\\n    require(F(1, 10) <= duration <= F(6, 5)\\n            and (duration/F(1, 10)).denominator == 1, \\"Frozen active-time arguments\\")\\n    settings = GRID_DATA[grid]\\n    delta, K = settings[\\"delta\\"], settings[\\"K\\"]\\n    nu = 2*D/delta**2\\n    z = nu*duration\\n    record.update(status=\\"started\\", grid=grid, duration=duration, nu=nu, z=z,\\n                  K=K, weights_completed=0, weights=[], denominator=str(POISSON_DEN))\\n    with budget.scope(\\"weight_table\\", grid=grid, duration=str(duration)):\\n        low, high = exp_negative_interval(z, budget)\\n        weights, rational_weights = [], []\\n        epsilon, mass = F(0), F(0)\\n        prefix_low, prefix_high = 0, 0\\n        for j in range(K+2):\\n            if j:\\n                budget.tick(\\"poisson_update\\")\\n                denominator = z.denominator*j\\n                low = low*z.numerator//denominator\\n                high = ceil_ratio(high*z.numerator, denominator)\\n                high = min(POISSON_DEN, high)  # proved Poisson probability <= 1\\n            require(0 <= low <= high <= POISSON_DEN, \\"Poisson enclosure\\")\\n            if j == K+1:\\n                record[\\"next_weight_counts\\"] = (str(low), str(high))\\n                next_upper = F(high, POISSON_DEN)\\n                break\\n            midpoint = F(low+high, 2*POISSON_DEN)\\n            value = float(midpoint)\\n            require(math.isfinite(value) and 0 <= value <= 1, \\"Stored Poisson weight\\")\\n            exact = dyadic(value)\\n            error = max(abs(exact-F(low, POISSON_DEN)),\\n                        abs(exact-F(high, POISSON_DEN)))\\n            epsilon += error\\n            mass += exact\\n            prefix_low += low\\n            prefix_high += high\\n            weights.append(value)\\n            rational_weights.append(exact)\\n            record[\\"weights\\"].append(dict(j=j, low_count=str(low), high_count=str(high),\\n                float_hex=value.hex(), stored_exact=exact, coefficient_error=error))\\n            record[\\"weights_completed\\"] = j+1\\n        require(z < K+2, \\"Geometric Poisson tail ratio\\")\\n        tail = next_upper/(1-z/F(K+2))\\n        require(F(prefix_low, POISSON_DEN) <= 1\\n                <= F(prefix_high, POISSON_DEN)+tail, \\"Poisson mass enclosed\\")\\n        require(tail <= F(1, 10**20), \\"Predetermined finite Poisson tail gate\\")\\n        record.update(status=\\"completed\\", tail_upper=tail, coefficient_l1_error=epsilon,\\n            stored_weight_mass=mass, prefix_mass_interval=(\\n                F(prefix_low, POISSON_DEN), F(prefix_high, POISSON_DEN)),\\n            zero_binary64_weights=sum(x == 0. for x in weights),\\n            exponent_evaluations=0, gaussian_evaluations=0,\\n            probability_interpretation=\\"Exact CTMC CDF enclosed pointwise; finite polynomial is not a whole-time CDF\\")\\n        return dict(grid=grid, duration=duration, nu=nu, z=z, K=K,\\n                    weights=tuple(weights), rational_weights=tuple(rational_weights),\\n                    tail=tail, epsilon=epsilon, mass=mass)\\n\\n\\ndef exact_float_dot(weights, values):\\n    \\"\\"\\"The actual sequential binary64 dot plus its exact rational residual.\\"\\"\\"\\n    require(len(weights) == len(values), \\"Dot length\\")\\n    total = 0.\\n    exact = F(0)\\n    for a, b in zip(weights, values):\\n        a, b = float(a), float(b)\\n        require(math.isfinite(a) and math.isfinite(b) and a >= 0 and b >= 0,\\n                \\"Nonnegative finite dot inputs\\")\\n        total = total+a*b\\n        exact += dyadic(a)*dyadic(b)\\n    require(math.isfinite(total), \\"Finite weighted sum\\")\\n    return total, exact, abs(dyadic(total)-exact)\\n","tools/hcsn/state_generator_20261230_r5/model.py":"\\"\\"\\"Fixed uniform-grid CTMC with one shared six-hit uniformization sequence.\\n\\nDeterministic refractory time is an argument shift. Upper killing never resets.\\n\\"\\"\\"\\nfrom fractions import Fraction as F\\nimport numpy as np\\nfrom .arithmetic import (DEN, D, H, RESET, RADIUS, MU_VALUES, DISTANCES,\\n    GRID_DATA, NUMERIC_GATE, UNIT, TINY, require, real_fraction, floor_scaled,\\n    dyadic, arithmetic_envelope, exact_float_dot)\\n\\nHITS = 6\\n\\n\\nclass Cascade:\\n    def __init__(self, mu, grid, budget, record):\\n        real_fraction(mu)\\n        require(mu in MU_VALUES and grid in GRID_DATA, \\"Frozen drift and grid\\")\\n        self.mu, self.grid, self.budget, self.record = mu, grid, budget, record\\n        settings = GRID_DATA[grid]\\n        self.delta, self.K = settings[\\"delta\\"], settings[\\"K\\"]\\n        self.N = settings[\\"intervals\\"]-1\\n        self.dimension = HITS*self.N+2\\n        self.success, self.failure = HITS*self.N, HITS*self.N+1\\n        self.nu = 2*D/self.delta**2\\n        self.minus = F(1,2)-mu*self.delta/(4*D)\\n        self.plus = F(1,2)+mu*self.delta/(4*D)\\n        require(self.N*self.delta == RADIUS-self.delta and self.minus > 0\\n                and self.plus > 0 and self.minus+self.plus == 1, \\"Positive rates\\")\\n        self.destinations = np.zeros((self.dimension,3),dtype=\\"<i8\\")\\n        self.counts = np.zeros((self.dimension,3),dtype=\\"<u8\\")\\n        self.powers = np.full((self.K+1,self.dimension),np.nan,dtype=\\"<f8\\")\\n        self.initials = {x:self.project_once(x) for x in DISTANCES}\\n        self.epsilon_p = F(0)\\n        record.update(status=\\"initialized\\",mu=mu,grid=grid,delta=self.delta,\\n            active_nodes=self.N,cascade_blocks=HITS,dimension=self.dimension,\\n            upper_boundary=RADIUS,lower_exit=\\"reset or final success\\",\\n            upper_exit=\\"absorbing failure; never reset\\",nu=self.nu,\\n            p_minus=self.minus,p_plus=self.plus,K=self.K,\\n            generator_rows_completed=0,powers_completed=0,rows=[],\\n            initial_projections={str(x):r for x,r in self.initials.items()},\\n            cdf_queries=[],component_counts=[],partial_row=None,\\n            per_step_projection=False,exact_deterministic_refractory_shift=True)\\n\\n    def project_once(self,distance):\\n        real_fraction(distance)\\n        require(distance in DISTANCES and self.delta <= distance <= RADIUS-self.delta,\\n                \\"Frozen positive off-boundary initial/reset anchors\\")\\n        coordinate = distance/self.delta\\n        k = coordinate.numerator//coordinate.denominator\\n        if coordinate.denominator == 1:\\n            nodes,ideal = (k-1,k-1),(F(1),F(0))\\n        else:\\n            nodes,ideal = (k-1,k),(k+1-coordinate,coordinate-k)\\n        require(all(0 <= j < self.N for j in nodes)\\n                and all(p >= 0 for p in ideal) and sum(ideal) == 1,\\n                \\"No initial or reset boundary atom\\")\\n        first = floor_scaled(ideal[0],DEN)\\n        counts = (first,DEN-first)\\n        weights = tuple(F(v,DEN) for v in counts)\\n        intended = sum((p*(j+1)*self.delta for p,j in zip(ideal,nodes)),F(0))\\n        stored = sum((p*(j+1)*self.delta for p,j in zip(weights,nodes)),F(0))\\n        require(intended == distance and min(counts) >= 0,\\"Hat moment and positivity\\")\\n        return dict(nodes=nodes,ideal_weights=ideal,counts=counts,\\n            stored_weights=weights,epsilon=sum((abs(a-b) for a,b in zip(ideal,weights)),F(0)),\\n            intended_mean=intended,stored_mean=stored,stored_mean_error=abs(stored-distance))\\n\\n    def _store_row(self,index,entries):\\n        self.record[\\"partial_row\\"] = dict(index=index,phase=\\"exact_entries\\")\\n        require(entries and len(entries) <= 3 and sum(entries.values(),F(0)) == 1\\n                and all(0 <= v <= 1 for v in entries.values()),\\"Exact row mass\\")\\n        ordered = sorted(entries.items())\\n        count = []\\n        for j,(_,value) in enumerate(ordered):\\n            count.append(floor_scaled(value,DEN) if j+1 < len(ordered) else DEN-sum(count))\\n        require(min(count) >= 0 and sum(count) == DEN,\\"Dyadic row mass\\")\\n        difference = F(0)\\n        for slot,((destination,ideal),integer) in enumerate(zip(ordered,count)):\\n            require(0 <= destination < self.dimension,\\"Destination\\")\\n            self.destinations[index,slot],self.counts[index,slot] = destination,integer\\n            difference += abs(ideal-F(integer,DEN))\\n        self.epsilon_p = max(self.epsilon_p,difference)\\n        self.record[\\"rows\\"].append(dict(index=index,\\n            destinations=[j for j,_ in ordered],ideal=[p for _,p in ordered],\\n            stored_counts=count,row_l1_error=difference))\\n        self.record[\\"generator_rows_completed\\"] = index+1\\n\\n    def build(self):\\n        with self.budget.scope(\\"generator\\",grid=self.grid,mu=str(self.mu)):\\n            self.record[\\"status\\"] = \\"building_generator\\"\\n            reset = self.initials[RESET]\\n            for block in range(HITS):\\n                for i in range(self.N):\\n                    self.budget.tick(\\"generator_row\\")\\n                    index,entries = block*self.N+i,{}\\n                    def add(destination,value):\\n                        entries[destination] = entries.get(destination,F(0))+value\\n                    add(block*self.N+i+1 if i+1 < self.N else self.failure,self.plus)\\n                    if i:\\n                        add(block*self.N+i-1,self.minus)\\n                    elif block+1 == HITS:\\n                        add(self.success,self.minus)\\n                    else:\\n                        for j,weight in zip(reset[\\"nodes\\"],reset[\\"ideal_weights\\"]):\\n                            if weight:\\n                                add((block+1)*self.N+j,self.minus*weight)\\n                    self._store_row(index,entries)\\n            for index in (self.success,self.failure):\\n                self.budget.tick(\\"generator_row\\")\\n                self._store_row(index,{index:F(1)})\\n            self.probabilities = self.counts.astype(np.float64)*2.**-48\\n            require(all(dyadic(v) == F(int(n),DEN)\\n                        for v,n in zip(self.probabilities.flat,self.counts.flat)),\\n                    \\"Exact dyadic coefficient conversion\\")\\n            require(all(sum(map(int,row)) == DEN for row in self.counts),\\"Stored row mass\\")\\n            rplus,rminus = self.nu*self.plus,self.nu*self.minus\\n            require((rplus-rminus)*self.delta == self.mu\\n                    and (rplus+rminus)*self.delta**2 == 2*D,\\"Active generator moments\\")\\n            self.record.update(status=\\"generator_completed\\",partial_row=None,\\n                epsilon_p=self.epsilon_p,exact_stored_row_mass=True,\\n                intended_first_moment=self.mu,intended_quadratic_variation=2*D,\\n                stored_integer_denominator=DEN,\\n                source_matrix_nonzeros=int(np.count_nonzero(self.counts)),\\n                three_slot_arithmetic_components=self.dimension,\\n                sparse_payload_bytes=int(self.destinations.nbytes+self.counts.nbytes\\n                                         +self.probabilities.nbytes))\\n        self.powers[0] = 0.\\n        self.powers[0,self.success] = 1.\\n        self.record[\\"powers_completed\\"] = 1\\n        self.record[\\"status\\"] = \\"building_powers\\"\\n        for j in range(1,self.K+1):\\n            with self.budget.scope(\\"power_step\\",grid=self.grid,mu=str(self.mu),j=j):\\n                self.budget.tick(\\"power_components\\",self.dimension)\\n                previous = self.powers[j-1]\\n                value = self.probabilities[:,0]*previous[self.destinations[:,0]]\\n                value = value+self.probabilities[:,1]*previous[self.destinations[:,1]]\\n                value = value+self.probabilities[:,2]*previous[self.destinations[:,2]]\\n                require(np.isfinite(value).all() and np.min(value) >= 0,\\"Positive finite power\\")\\n                require(dyadic(np.max(value)) <= 1+arithmetic_envelope(5*j),\\n                        \\"Power arithmetic envelope\\")\\n                self.powers[j] = value\\n                self.record[\\"powers_completed\\"] = j+1\\n                self.record[\\"maximum_power_value\\"] = float(np.max(value))\\n        self.record.update(status=\\"completed\\",power_float_operations=5*self.K*self.dimension,\\n            power_payload_bytes=int(self.powers.nbytes),\\n            last_power_error_bound=arithmetic_envelope(5*self.K))\\n        return self\\n\\n    def cdf(self,distance,remaining_hits,table):\\n        require(distance in self.initials and type(remaining_hits) is int\\n                and 1 <= remaining_hits <= HITS and table[\\"grid\\"] == self.grid\\n                and table[\\"K\\"] == self.K and table[\\"nu\\"] == self.nu,\\n                \\"Bound shared sequence and weights\\")\\n        record = dict(status=\\"started\\",distance=distance,remaining_hits=remaining_hits,\\n                      active_time=table[\\"duration\\"],initial_block=HITS-remaining_hits)\\n        self.record[\\"cdf_queries\\"].append(record)\\n        with self.budget.scope(\\"cdf_query\\",grid=self.grid,mu=str(self.mu),\\n                distance=str(distance),remaining_hits=remaining_hits,\\n                active_time=str(table[\\"duration\\"])):\\n            self.budget.tick(\\"weighted_terms\\",self.K+1)\\n            initial = self.initials[distance]\\n            offset = (HITS-remaining_hits)*self.N\\n            i,j = initial[\\"nodes\\"]\\n            a,b = (float(v) for v in initial[\\"stored_weights\\"])\\n            values = a*self.powers[:,offset+i]+b*self.powers[:,offset+j]\\n            require(np.isfinite(values).all() and np.min(values) >= 0,\\n                    \\"Finite nonnegative initial observable\\")\\n            power_error = arithmetic_envelope(5*self.K+3)\\n            require(dyadic(np.max(values)) <= 1+power_error,\\"Initial observable envelope\\")\\n            value,exact_sum,actual_arithmetic = exact_float_dot(table[\\"weights\\"],values)\\n            operations = 2*(self.K+1)\\n            gamma = operations*UNIT/(1-operations*UNIT)\\n            sum_bound = gamma*exact_sum+operations*TINY/(1-operations*UNIT)\\n            require(actual_arithmetic <= sum_bound,\\"Observed sum roundoff envelope\\")\\n            parts = dict(poisson_tail=table[\\"tail\\"],weight_storage=table[\\"epsilon\\"],\\n                power_and_initial_dot=table[\\"mass\\"]*power_error,\\n                observed_weighted_sum_arithmetic=actual_arithmetic,\\n                initial_distribution_storage=initial[\\"epsilon\\"],\\n                generator_storage=table[\\"z\\"]*self.epsilon_p)\\n            error = sum(parts.values(),F(0))\\n            low,high = max(F(0),dyadic(value)-error),min(F(1),dyadic(value)+error)\\n            require(low <= high,\\"Nonempty CTMC CDF enclosure\\")\\n            record.update(status=\\"completed\\",value=value,exact_weighted_sum=exact_sum,\\n                numeric_error=error,error_parts=parts,cdf_interval=(low,high),\\n                numeric_gate=error <= NUMERIC_GATE,weighted_terms=self.K+1,\\n                sample_float_operations=3*(self.K+1),\\n                weighted_sum_float_operations=2*(self.K+1),\\n                weighted_sum_arithmetic_bound=sum_bound,\\n                exact_float_dot_products=self.K+1,\\n                uniformization_pointwise_only=True)\\n            return value,error,record\\n\\n    def cumulative(self,distance,duration,tables):\\n        real_fraction(distance)\\n        real_fraction(duration)\\n        require(distance in self.initials and F(0) < duration <= F(6,5),\\n                \\"Frozen count coordinate\\")\\n        record = dict(status=\\"started\\",distance=distance,duration=duration,terms=[])\\n        self.record[\\"component_counts\\"].append(record)\\n        with self.budget.scope(\\"component_count\\",grid=self.grid,mu=str(self.mu),\\n                               distance=str(distance),duration=str(duration)):\\n            total,exact_total,error = 0.,F(0),F(0)\\n            for n in range(1,HITS+1):\\n                active = duration-(n-1)*H\\n                if active <= 0:\\n                    record[\\"terms\\"].append(dict(n=n,active_time=active,exact_zero=True,\\n                        reason=\\"Strictly positive first waiting time\\"))\\n                    break\\n                value,term_error,query = self.cdf(distance,n,tables[(self.grid,active)])\\n                record[\\"terms\\"].append(dict(n=n,active_time=active,\\n                    cdf_query_index=len(self.record[\\"cdf_queries\\"])-1))\\n                total = total+value\\n                exact_total += dyadic(value)\\n                error += term_error\\n            arithmetic = abs(dyadic(total)-exact_total)\\n            error += arithmetic\\n            record.update(status=\\"completed\\",value=total,numeric_error=error,\\n                actual_count_sum_arithmetic=arithmetic,\\n                interval=(max(F(0),dyadic(total)-error),min(F(HITS),dyadic(total)+error)),\\n                numeric_gate=error <= NUMERIC_GATE)\\n            return total,error,record\\n\\n    def saved_arrays(self):\\n        return {key:getattr(self,key) for key in\\n                (\\"destinations\\",\\"counts\\",\\"probabilities\\",\\"powers\\") if hasattr(self,key)}\\n","tools/hcsn/state_generator_20261230_r5/qualify.py":"\\"\\"\\"One frozen CTMC reference panel. No model imports before resource preflight.\\"\\"\\"\\nimport argparse\\nfrom datetime import datetime, timezone\\nfrom fractions import Fraction as F\\nimport ctypes\\nimport gzip\\nimport hashlib\\nimport json\\nimport math\\nimport os\\nfrom pathlib import Path\\nimport platform\\nimport resource\\nimport signal\\nimport struct\\nimport sys\\nimport time\\nimport traceback\\nimport uuid\\nimport zipfile\\nimport zlib\\n\\nHERE = Path(__file__).resolve().parent\\nREPO = HERE.parents[2]\\nREQUEST_ID = \\"hcsn-state-generator-r5-20261230-v1\\"\\nREFERENCE_SHA = \\"4fcebf11262eaf2780d280599e41061c494be31b0fc8843c4d81fab556f0cb28\\"\\nREFERENCE_EXECUTION = \\"e6475acb-cef9-4c54-8ea8-dd6218b12ff5\\"\\nREFERENCE_COMMIT = \\"9ce173ce79e0dc88171858e138f1937c68f43a9e\\"\\n\\n\\ndef require(condition,message):\\n    if not condition:\\n        raise ValueError(message)\\n\\n\\ndef wire(value):\\n    if isinstance(value,F):\\n        return str(value)\\n    if isinstance(value,dict):\\n        return {str(k):wire(v) for k,v in value.items()}\\n    if isinstance(value,(tuple,list)):\\n        return [wire(v) for v in value]\\n    return value\\n\\n\\ndef digest(path):\\n    h = hashlib.sha256()\\n    with Path(path).open(\\"rb\\") as handle:\\n        for block in iter(lambda:handle.read(65536),b\\"\\"):\\n            h.update(block)\\n    return h.hexdigest()\\n\\n\\ndef save(path,value):\\n    temporary = path.with_name(path.name+\\".tmp\\")\\n    with temporary.open(\\"w\\",encoding=\\"utf-8\\") as handle:\\n        json.dump(wire(value),handle,ensure_ascii=False,indent=2,allow_nan=False)\\n        handle.write(\\"\\\\n\\")\\n        handle.flush()\\n        os.fsync(handle.fileno())\\n    os.replace(temporary,path)\\n\\n\\ndef snapshot():\\n    manifest_path = HERE/\\"SOURCE_MANIFEST.json\\"\\n    manifest = json.loads(manifest_path.read_text())\\n    actual = {}\\n    for row in manifest[\\"files\\"]:\\n        relative = Path(row[\\"path\\"])\\n        require(not relative.is_absolute() and \\"..\\" not in relative.parts\\n                and row[\\"path\\"] not in actual,\\"Safe unique source path\\")\\n        path = REPO/relative\\n        require(path.is_file() and not path.is_symlink()\\n                and path.resolve().is_relative_to(REPO),\\"Owned fixed source\\")\\n        actual[row[\\"path\\"]] = digest(path)\\n        require(actual[row[\\"path\\"]] == row[\\"sha256\\"]\\n                and path.stat().st_size == row[\\"bytes\\"],\\"Frozen source identity\\")\\n    actual[str(manifest_path.relative_to(REPO))] = digest(manifest_path)\\n    return actual\\n\\n\\nclass Journal:\\n    def __init__(self,path):\\n        self.raw = path.open(\\"xb\\")\\n        self.stream = gzip.GzipFile(filename=\\"\\",mode=\\"wb\\",fileobj=self.raw,\\n                                    compresslevel=6,mtime=0)\\n        self.events = 0\\n\\n    def append(self,kind,record):\\n        row = dict(sequence=self.events,kind=kind,record=wire(record))\\n        self.stream.write((json.dumps(row,separators=(\\",\\",\\":\\"),allow_nan=False)+\\"\\\\n\\").encode())\\n        self.stream.flush(zlib.Z_SYNC_FLUSH)\\n        self.raw.flush()\\n        os.fsync(self.raw.fileno())\\n        self.events += 1\\n\\n    def close(self):\\n        self.stream.close()\\n        self.raw.flush()\\n        os.fsync(self.raw.fileno())\\n        self.raw.close()\\n\\n\\ndef reference_inputs():\\n    data = json.loads((HERE/\\"REFERENCE_INPUTS.json\\").read_text())\\n    require(data[\\"source_commit\\"] == REFERENCE_COMMIT\\n            and data[\\"source_sha256\\"] == REFERENCE_SHA\\n            and data[\\"source_execution_id\\"] == REFERENCE_EXECUTION\\n            and data[\\"source_acceptance\\"] is False\\n            and data[\\"original_reference_requests\\"] == 39\\n            and data[\\"new_reference_evaluations\\"] == 0,\\"Saved reference provenance\\")\\n    refs = data[\\"references\\"]\\n    require(refs[\\"status\\"] == \\"completed\\" and refs[\\"top_level_value_requests\\"] == 39\\n            and refs[\\"full_nodal_reference_table\\"] is False\\n            and set(refs[\\"drifts\\"]) == {\\"-1/5\\",\\"0\\",\\"1/5\\"},\\"Complete saved panel\\")\\n    count = 0\\n    for mu,row in refs[\\"drifts\\"].items():\\n        require(row[\\"status\\"] == \\"completed\\" and len(row[\\"components\\"]) == 12,\\n                \\"Saved reference drift\\")\\n        expected = [(x,t if x != \\"17/20\\" else str(F(t)-F(1,10)))\\n                    for t in (\\"1/5\\",\\"3/5\\",\\"6/5\\")\\n                    for x in (\\"9/20\\",\\"1/4\\",\\"5/4\\",\\"17/20\\")]\\n        for item,(distance,duration) in zip(row[\\"components\\"],expected):\\n            require(item[\\"status\\"] == \\"completed\\" and item[\\"distance\\"] == distance\\n                    and F(item[\\"time\\"]) == F(duration),\\"Saved reference coordinate\\")\\n            lo,hi = map(F,row_value := item[\\"enclosure\\"])\\n            require(len(row_value) == 2 and 0 <= lo <= hi <= 6,\\"Saved reference interval\\")\\n            count += 1\\n        tail = row[\\"tail\\"]\\n        require(tail[\\"status\\"] == \\"completed\\" and F(tail[\\"distance\\"]) == 4\\n                and F(tail[\\"time\\"]) == F(6,5),\\"Saved Brownian upper-tail value\\")\\n        require(0 <= F(tail[\\"enclosure\\"][0]) <= F(tail[\\"enclosure\\"][1]) <= 6,\\n                \\"Saved Brownian tail enclosure\\")\\n        count += 1\\n        require(set(row[\\"targets\\"]) == {kind+\\"@\\"+t for kind in (\\"fresh\\",\\"mixed\\")\\n                                      for t in (\\"1/5\\",\\"3/5\\",\\"6/5\\")},\\"Saved target keys\\")\\n        for interval in row[\\"targets\\"].values():\\n            require(len(interval) == 2 and 0 <= F(interval[0]) <= F(interval[1]) <= 6,\\n                    \\"Saved target enclosure\\")\\n    require(count == 39,\\"Exactly 39 existing reference rows, no evaluation\\")\\n    return data\\n\\n\\ndef mark_unfinished(value,message):\\n    if isinstance(value,dict):\\n        if value.get(\\"status\\") in (\\"started\\",\\"initialized\\",\\"building_generator\\",\\"building_powers\\"):\\n            value.update(status=\\"failed\\",failure_context=message)\\n        for child in value.values():\\n            mark_unfinished(child,message)\\n    elif isinstance(value,(list,tuple)):\\n        for child in value:\\n            mark_unfinished(child,message)\\n\\n\\ndef execute(output_directory,source_commit):\\n    started = time.perf_counter()\\n    output = Path(output_directory).resolve()\\n    require(not output.exists(),\\"New scientific output directory\\")\\n    output.mkdir(parents=True)\\n    result = dict(schema=\\"hepta.hcsn.ctmc-six-hit-panel.v1\\",request_id=REQUEST_ID,\\n        execution_id=str(uuid.uuid4()),source_commit=source_commit,\\n        utc=datetime.now(timezone.utc).isoformat(),\\n        provider=os.environ.get(\\"HCSN_EXECUTION_PROVIDER\\",\\"unspecified CPU\\"),\\n        status=\\"preflight\\",acceptance=False,checks={},models={},weights={},cases={},\\n        new_financial_evaluations=0,new_gaussian_evaluations=0,new_reference_evaluations=0,\\n        new_stochastic_paths=0,new_lp_solves=0,new_optimizations=0,\\n        observed_reference_points=36,full_spatial_weak_bound_available=False,\\n        timing_scope=\\"Budget scopes nest; do not sum their durations as wall time\\",\\n        scope=\\"Numerical CTMC enclosure plus 36 predeclared saved-reference point comparisons\\")\\n    models,tables = {},{}\\n    budget,journal,npmod = None,None,None\\n    failure,archive_error = None,None\\n    def persist():\\n        if budget is not None:\\n            result[\\"budget\\"] = budget.receipt()\\n        save(output/\\"PROGRESS.json\\",result)\\n    def terminated(signum,frame):\\n        raise TimeoutError(\\"Owned worker termination signal \\"+str(signum))\\n    for name in (\\"SIGTERM\\",\\"SIGXCPU\\",\\"SIGXFSZ\\"):\\n        if hasattr(signal,name):\\n            signal.signal(getattr(signal,name),terminated)\\n    persist()\\n    try:\\n        require(len(source_commit) == 40 and all(c in \\"0123456789abcdef\\" for c in source_commit),\\n                \\"Full fixed source commit\\")\\n        require(sys.platform == \\"linux\\" and sys.implementation.name == \\"cpython\\"\\n                and sys.version_info[:2] in ((3,12),(3,13),(3,14)) and not sys.flags.optimize,\\n                \\"Fixed CPython/Linux environment\\")\\n        require(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53\\n                and sys.float_info.max_exp == 1024,\\"IEEE binary64\\")\\n        affinity = sorted(os.sched_getaffinity(0))\\n        limits = resource.getrlimit(resource.RLIMIT_AS)\\n        require(len(affinity) == 1 and limits == (1<<30,1<<30),\\n                \\"Actual affinity/1-GiB address limit must precede NumPy import\\")\\n        libc = ctypes.CDLL(None)\\n        libc.fegetround.restype = ctypes.c_int\\n        require(libc.fegetround() == 0,\\"FE_TONEAREST required\\")\\n        for name in (\\"OPENBLAS_NUM_THREADS\\",\\"OMP_NUM_THREADS\\",\\"MKL_NUM_THREADS\\",\\"NUMEXPR_NUM_THREADS\\"):\\n            require(os.environ.get(name) == \\"1\\",\\"Single-thread environment before NumPy\\")\\n        result[\\"source_sha256_before\\"] = snapshot()\\n        result[\\"resource_preflight\\"] = dict(affinity=affinity,rlimit_as=list(limits),\\n            rounding_mode=0,before_numpy_import=True)\\n        import numpy as np\\n        from .arithmetic import (Budget,GRID_DATA,MU_VALUES,TIMES,DISTANCES,\\n            NUMERIC_GATE,LIMITS,dyadic,poisson_table)\\n        from .model import Cascade\\n        npmod = np\\n        require(np.__version__ == \\"2.3.5\\",\\"Frozen NumPy 2.3.5\\")\\n        normal = float.fromhex(\\"0x1p-1022\\")\\n        least = struct.unpack(\\"<d\\",bytes.fromhex(\\"0100000000000000\\"))[0]\\n        abi = {\\n            \\"python_gradual\\":struct.pack(\\"<d\\",normal*.5).hex() == \\"0000000000000800\\",\\n            \\"python_subnormal_input\\":struct.pack(\\"<d\\",least*1.).hex() == \\"0100000000000000\\",\\n            \\"numpy_gradual\\":struct.pack(\\"<d\\",float(np.multiply(normal,.5))).hex()\\n                == \\"0000000000000800\\",\\n            \\"numpy_subnormal_input\\":struct.pack(\\"<d\\",float(np.multiply(least,1.))).hex()\\n                == \\"0100000000000000\\",\\n        }\\n        result[\\"gradual_underflow_abi\\"] = abi\\n        require(all(abi.values()),\\"Gradual underflow and subnormal input ABI required\\")\\n        result[\\"environment\\"] = dict(python=sys.version,numpy=np.__version__,\\n                                    platform=platform.platform())\\n        journal = Journal(output/\\"REQUESTS.jsonl.gz\\")\\n        budget = Budget(hook=journal.append)\\n        result[\\"preflight_seconds\\"] = time.perf_counter()-started\\n        refs = reference_inputs()\\n        result[\\"reference_input_sha256\\"] = digest(HERE/\\"REFERENCE_INPUTS.json\\")\\n        result[\\"reference_provenance\\"] = {key:refs[key] for key in\\n            (\\"source_commit\\",\\"source_science_commit\\",\\"source_execution_id\\",\\"source_sha256\\",\\n             \\"source_bytes\\",\\"source_acceptance\\",\\"original_reference_requests\\",\\n             \\"new_reference_evaluations\\")}\\n        result[\\"reference_rows_read\\"] = 39\\n        result[\\"saved_tail_values_not_used_as_ctmc_tail_bound\\"] = True\\n        result[\\"status\\"] = \\"started\\"\\n        persist()\\n        for grid in (\\"coarse\\",\\"fine\\"):\\n            for k in range(1,13):\\n                duration = F(k,10)\\n                key = grid+\\"@\\"+str(duration)\\n                record = dict(status=\\"started\\")\\n                result[\\"weights\\"][key] = record\\n                persist()\\n                tables[(grid,duration)] = poisson_table(grid,duration,budget,record)\\n                persist()\\n        for mu_index,mu in enumerate(MU_VALUES):\\n            for grid in (\\"coarse\\",\\"fine\\"):\\n                key = \\"mu\\"+str(mu_index)+\\"_\\"+grid\\n                record = dict(status=\\"started\\")\\n                result[\\"models\\"][key] = record\\n                for kind in (\\"fresh\\",\\"mixed\\"):\\n                    result[\\"cases\\"][key+\\"_\\"+kind] = dict(status=\\"started\\",mu=mu,grid=grid,\\n                        initial=kind,checkpoints=[],tolerance=GRID_DATA[grid][\\"tolerance\\"])\\n                persist()\\n                model = Cascade(mu,grid,budget,record)\\n                models[key] = model\\n                model.build()\\n                persist()\\n                for duration in TIMES:\\n                    components = [model.cumulative(distance,\\n                        duration-F(1,10) if distance == F(17,20) else duration,tables)\\n                        for distance in DISTANCES]\\n                    fresh = components[0]\\n                    mixed_value = .5*components[1][0]+.25*components[2][0]\\n                    mixed_value = mixed_value+.25*components[3][0]\\n                    exact_mix = (dyadic(components[1][0])/2+dyadic(components[2][0])/4\\n                                 +dyadic(components[3][0])/4)\\n                    mixed_round = abs(dyadic(mixed_value)-exact_mix)\\n                    mixed_error = (components[1][1]/2+components[2][1]/4\\n                                   +components[3][1]/4+mixed_round)\\n                    for kind,value,error,assembly in (\\n                        (\\"fresh\\",fresh[0],fresh[1],F(0)),\\n                        (\\"mixed\\",mixed_value,mixed_error,mixed_round)):\\n                        case = result[\\"cases\\"][key+\\"_\\"+kind]\\n                        point = dict(status=\\"started\\",time=duration)\\n                        case[\\"checkpoints\\"].append(point)\\n                        with budget.scope(\\"checkpoint\\",grid=grid,mu=str(mu),\\n                                          initial=kind,time=str(duration)):\\n                            interval = refs[\\"references\\"][\\"drifts\\"][str(mu)][\\"targets\\"][\\n                                kind+\\"@\\"+str(duration)]\\n                            low,high = map(F,interval)\\n                            actual = dyadic(value)\\n                            observed_upper = max(abs(actual-low),abs(actual-high))\\n                            observed_lower = max(F(0),low-actual,actual-high)\\n                            true_upper = observed_upper+error\\n                            true_lower = max(F(0),observed_lower-error)\\n                            tolerance = GRID_DATA[grid][\\"tolerance\\"]\\n                            point.update(status=\\"completed\\",value=value,value_hex=value.hex(),\\n                                numerical_error_upper=error,numerical_gate=error <= NUMERIC_GATE,\\n                                reference_interval=(low,high),\\n                                observed_binary64_reference_error_upper=observed_upper,\\n                                observed_binary64_reference_error_lower=observed_lower,\\n                                finite_ctmc_reference_error_upper=true_upper,\\n                                finite_ctmc_reference_error_lower=true_lower,\\n                                point_tolerance=tolerance,point_gate=true_upper <= tolerance,\\n                                initial_mixture_arithmetic=assembly,\\n                                numerical_ctmc_interval=(max(F(0),actual-error),actual+error),\\n                                global_spatial_error_bound=False,\\n                                acceptance_scope=\\"This saved reference point only\\")\\n                        persist()\\n                for kind in (\\"fresh\\",\\"mixed\\"):\\n                    case = result[\\"cases\\"][key+\\"_\\"+kind]\\n                    case.update(status=\\"completed\\",accepted=all(\\n                        p[\\"point_gate\\"] and p[\\"numerical_gate\\"] for p in case[\\"checkpoints\\"]))\\n                persist()\\n        result[\\"source_sha256_after\\"] = snapshot()\\n        result[\\"rounding_mode_after\\"] = libc.fegetround()\\n        result[\\"resource_after\\"] = dict(affinity=sorted(os.sched_getaffinity(0)),\\n                                       rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)))\\n        all_points = [p for case in result[\\"cases\\"].values() for p in case[\\"checkpoints\\"]]\\n        all_queries = [q for model in result[\\"models\\"].values() for q in model[\\"cdf_queries\\"]]\\n        result[\\"checks\\"] = dict(\\n            six_shared_generators=len(models) == 6 and all(m[\\"status\\"] == \\"completed\\"\\n                                                       for m in result[\\"models\\"].values()),\\n            twenty_four_shared_weight_tables=len(tables) == 24 and all(\\n                w[\\"status\\"] == \\"completed\\" for w in result[\\"weights\\"].values()),\\n            twelve_cases_completed=len(result[\\"cases\\"]) == 12 and all(\\n                c[\\"status\\"] == \\"completed\\" for c in result[\\"cases\\"].values()),\\n            exactly_thirty_six_points=len(all_points) == 36,\\n            all_reference_point_gates=all(p[\\"point_gate\\"] for p in all_points),\\n            all_numerical_ctmc_gates=all(p[\\"numerical_gate\\"] for p in all_points)\\n                and len(all_queries) == 240 and all(q[\\"numeric_gate\\"] for q in all_queries),\\n            exact_frozen_operation_counts=budget.counts == LIMITS and not budget.blocked,\\n            saved_reference_rows_only=result[\\"reference_rows_read\\"] == 39,\\n            unchanged_sources=result[\\"source_sha256_before\\"] == result[\\"source_sha256_after\\"],\\n            single_cpu_after=result[\\"resource_after\\"][\\"affinity\\"] == affinity,\\n            one_gib_after=result[\\"resource_after\\"][\\"rlimit_as\\"] == [1<<30,1<<30],\\n            rounding_mode_unchanged=result[\\"rounding_mode_after\\"] == 0,\\n            no_global_spatial_bound_claim=result[\\"full_spatial_weak_bound_available\\"] is False)\\n        result[\\"science_seconds\\"] = time.perf_counter()-budget.started\\n        result[\\"checks\\"][\\"science_180_seconds\\"] = result[\\"science_seconds\\"] <= 180.\\n        result[\\"peak_rss_bytes\\"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024\\n        result[\\"checks\\"][\\"peak_rss_one_gib\\"] = result[\\"peak_rss_bytes\\"] <= 1<<30\\n        result.update(status=\\"completed\\",acceptance=all(result[\\"checks\\"].values()))\\n    except BaseException as error:\\n        failure = dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc())\\n        mark_unfinished(result,failure[\\"message\\"])\\n        result.update(status=\\"failed\\",acceptance=False,failure=failure)\\n        if budget is not None:\\n            result[\\"science_seconds\\"] = time.perf_counter()-budget.started\\n    finally:\\n        if budget is not None:\\n            result[\\"budget\\"] = budget.receipt()\\n        if journal is not None:\\n            try:\\n                journal.close()\\n                result[\\"journal\\"] = dict(closed=True,events=journal.events,\\n                    sha256=digest(output/\\"REQUESTS.jsonl.gz\\"),\\n                    bytes=(output/\\"REQUESTS.jsonl.gz\\").stat().st_size)\\n            except BaseException as error:\\n                result[\\"journal\\"] = dict(closed=False,events=journal.events,\\n                    error=type(error).__name__+\\": \\"+str(error))\\n                result.update(status=\\"failed\\",acceptance=False)\\n        result[\\"source_prefix_scope\\"] = (\\n            \\"Model arrays live in RAM until normal/finally archive. Journal phases are flushed/fsynced. \\"\\n            \\"OS hard kill may leave unknown unarchived array prefixes; never infer full retention.\\")\\n        archive = output/\\"CTMC_RESULTS.zip\\"\\n        try:\\n            save(output/\\"RESULTS.json\\",result)\\n            arrays = {key+\\"__\\"+name:value for key,model in models.items()\\n                      for name,value in model.saved_arrays().items()}\\n            if npmod is not None:\\n                with (output/\\"POWERS_AND_GENERATORS.npz\\").open(\\"xb\\") as handle:\\n                    npmod.savez(handle,**arrays)\\n            result[\\"saved_array_payload_bytes\\"] = sum(int(v.nbytes) for v in arrays.values())\\n            for name in (\\"SOURCE_MANIFEST.json\\",\\"EXECUTION_PROTOCOL_ZH.md\\",\\"REFERENCE_INPUTS.json\\"):\\n                (output/name).write_bytes((HERE/name).read_bytes())\\n            result[\\"wrapper_seconds_before_archive\\"] = time.perf_counter()-started\\n            save(output/\\"RESULTS.json\\",result)\\n            paths = sorted(p for p in output.iterdir() if p.is_file() and not p.name.endswith(\\".tmp\\"))\\n            save(output/\\"ARTIFACT_MANIFEST.json\\",{p.name:dict(bytes=p.stat().st_size,\\n                sha256=digest(p)) for p in paths})\\n            with zipfile.ZipFile(archive,\\"x\\",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:\\n                for path in sorted(output.iterdir()):\\n                    if path.is_file() and path != archive and not path.name.endswith(\\".tmp\\"):\\n                        z.write(path,path.name)\\n        except BaseException as error:\\n            archive_error = dict(type=type(error).__name__,message=str(error),\\n                                 traceback=traceback.format_exc())\\n            try:\\n                save(output/\\"ARCHIVE_FAILURE.json\\",dict(result=result,archive_error=archive_error))\\n            except BaseException as failure_to_save:\\n                print(\\"Archive prefix could not be saved: \\"+str(failure_to_save),file=sys.stderr)\\n        elapsed = time.perf_counter()-started\\n        receipt = dict(request_id=REQUEST_ID,execution_id=result[\\"execution_id\\"],\\n            source_commit=source_commit,science_acceptance=result[\\"acceptance\\"],\\n            science_status=result[\\"status\\"],total_seconds=elapsed,total_240_seconds=elapsed <= 240.,\\n            peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,\\n            archive_error=archive_error,\\n            archive_bytes=archive.stat().st_size if archive_error is None else None,\\n            archive_sha256=digest(archive) if archive_error is None else None)\\n        receipt[\\"acceptance\\"] = (result[\\"acceptance\\"] and archive_error is None\\n            and receipt[\\"total_240_seconds\\"] and receipt[\\"peak_rss_bytes\\"] <= 1<<30)\\n        save(output/\\"EXECUTION_RECEIPT.json\\",receipt)\\n        print(json.dumps(wire(receipt),allow_nan=False),flush=True)\\n    return 0 if failure is None and archive_error is None else 2\\n\\n\\ndef main():\\n    parser = argparse.ArgumentParser()\\n    parser.add_argument(\\"--output-directory\\",required=True)\\n    parser.add_argument(\\"--source-commit\\",required=True)\\n    args = parser.parse_args()\\n    return execute(args.output_directory,args.source_commit)\\n\\n\\nif __name__ == \\"__main__\\":\\n    raise SystemExit(main())\\n"}')
FILE_SHA256=json.loads('{"tools/hcsn/state_generator_20261230_r5/EXECUTION_PROTOCOL_ZH.md":"6e99267ddc82715ca23345d6f0ba352a114b7a5b9a4dcd7993779acbc863fe08","tools/hcsn/state_generator_20261230_r5/NUMERICS_ZH.md":"27d92a905fb901a688801fe727d889a2387dd60ee82bba3025871b765c4d3aaa","tools/hcsn/state_generator_20261230_r5/README.md":"49305c74b4584417328409125ff1e12b516aee152ef7b6c706d017ae1f2bc23e","tools/hcsn/state_generator_20261230_r5/REFERENCE_INPUTS.json":"7afa43f15c90b5c9976d15e2957df78ea3f51b0f27d6c0f42e3c22fcf7f194ee","tools/hcsn/state_generator_20261230_r5/SOURCE_MANIFEST.json":"a697ad5ac779d6d78ba52b38ef9e5ee782384d4a997da67bac0df4e1222b77ec","tools/hcsn/state_generator_20261230_r5/STATIC_CHECK.json":"aab1b28db52d487b5c5b518db6c47adf2a6fcac1b7f6f160618f7654da674193","tools/hcsn/state_generator_20261230_r5/STATUS.json":"c9f8fb98e7010471468c62d70d534eb6e75d09e200408150501f74ffaba5de7b","tools/hcsn/state_generator_20261230_r5/arithmetic.py":"18856699c5f4fc15ca1cc1c423a22f8fdc3b0fd276e4cddb467e025c36622d2f","tools/hcsn/state_generator_20261230_r5/model.py":"8d4ad36875b1af0d83e6b732e1704c2347cb47ef4d19aa1fe3416fe1dff573b7","tools/hcsn/state_generator_20261230_r5/qualify.py":"db99a300a12e67b3c6f7aff7cfed82111416175be62eba5d5393eca62710a797"}')
DECLARED_SOURCE_BYTES=72986
CHILD_CODE='"""Owned, gated scientific child. No numerical import before resource admission."""\nimport ctypes\nimport importlib.machinery\nimport importlib.metadata\nimport json\nimport os\nimport pathlib\nimport platform\nimport resource\nimport runpy\nimport signal\nimport sys\nimport types\n\n(root,source,output,commit,parent_pid,parent_ticks,cpu,gate_fd)=sys.argv[1:]\nroot,source=pathlib.Path(root),pathlib.Path(source)\nparent_pid,parent_ticks,cpu,gate_fd=map(int,(parent_pid,parent_ticks,cpu,gate_fd))\nWORKER_BYTES,FILE_BYTES=1<<30,64<<20\nWORKER_CPU=(185,190)\nlimits={"status":"started","pid":os.getpid(),"expected_parent_pid":parent_pid,\n    "expected_parent_start_ticks":parent_ticks,"expected_cpu":cpu,\n    "numpy_already_loaded":"numpy" in sys.modules,\n    "peak_rss_before_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}\n\ndef require(condition,message):\n    if not condition:\n        raise RuntimeError(message)\n\ndef identity(pid):\n    tail=pathlib.Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()\n    return {"pid":pid,"pgid":os.getpgid(pid),"start_ticks":int(tail[19])}\n\ndef pin_threads():\n    for _ in range(3):\n        for item in pathlib.Path("/proc/self/task").iterdir():\n            try:\n                os.sched_setaffinity(int(item.name),{cpu})\n            except ProcessLookupError:\n                pass\n        masks={}\n        for item in pathlib.Path("/proc/self/task").iterdir():\n            try:\n                masks[item.name]=sorted(os.sched_getaffinity(int(item.name)))\n            except ProcessLookupError:\n                pass\n        if masks and all(mask==[cpu] for mask in masks.values()):\n            return masks\n    raise RuntimeError("All child threads must share the admitted CPU")\n\ndef save_limits():\n    path=root/"RESOURCE_LIMITS.json"\n    temporary=path.with_suffix(".json.new")\n    with temporary.open("w",encoding="utf-8") as handle:\n        json.dump(limits,handle,indent=2,allow_nan=False)\n        handle.write("\\n")\n        handle.flush()\n        os.fsync(handle.fileno())\n    temporary.replace(path)\n\nlibc=None\nread_death_signal=None\nsave_limits()\ntry:\n    require(sys.platform=="linux" and os.getppid()==parent_pid,\n            "Registered Linux and still-owning parent required")\n    before_parent=identity(parent_pid)\n    require(before_parent["start_ticks"]==parent_ticks,"Parent PID identity changed")\n    libc=ctypes.CDLL(None,use_errno=True)\n    libc.prctl.argtypes=(ctypes.c_int,ctypes.c_void_p,\n                        ctypes.c_ulong,ctypes.c_ulong,ctypes.c_ulong)\n    libc.prctl.restype=ctypes.c_int\n    # SIGKILL guarantees no live independent session after abrupt parent death.\n    if libc.prctl(1,ctypes.c_void_p(int(signal.SIGKILL)),0,0,0)!=0:\n        raise OSError(ctypes.get_errno(),"PR_SET_PDEATHSIG")\n    def read_death_signal():\n        value=ctypes.c_int(0)\n        if libc.prctl(2,ctypes.byref(value),0,0,0)!=0:\n            raise OSError(ctypes.get_errno(),"PR_GET_PDEATHSIG")\n        return int(value.value)\n    require(read_death_signal()==int(signal.SIGKILL),"Parent-death signal readback")\n    require(os.getppid()==parent_pid and identity(parent_pid)==before_parent,\n            "Parent disappeared during PDEATHSIG installation")\n    limits.update(parent_identity=before_parent,parent_death_signal="SIGKILL",\n        parent_death_signal_readback=read_death_signal(),\n        parent_installation_race_check=True)\n    resource.setrlimit(resource.RLIMIT_AS,(WORKER_BYTES,WORKER_BYTES))\n    resource.setrlimit(resource.RLIMIT_CPU,WORKER_CPU)\n    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))\n    masks=pin_threads()\n    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):\n        os.environ[name]="1"\n    limits.update(affinity_actual=sorted(os.sched_getaffinity(0)),\n        thread_affinities=masks,rlimit_as_actual=list(resource.getrlimit(resource.RLIMIT_AS)),\n        rlimit_cpu_actual=list(resource.getrlimit(resource.RLIMIT_CPU)),\n        rlimit_fsize_actual=list(resource.getrlimit(resource.RLIMIT_FSIZE)),\n        set_before_numpy_import="numpy" not in sys.modules,\n        identity=identity(os.getpid()))\n    require(limits["numpy_already_loaded"] is False\n        and limits["set_before_numpy_import"] is True\n        and limits["rlimit_as_actual"]==[WORKER_BYTES]*2\n        and limits["rlimit_cpu_actual"]==list(WORKER_CPU)\n        and limits["rlimit_fsize_actual"]==[FILE_BYTES]*2\n        and limits["affinity_actual"]==[cpu]\n        and limits["identity"]["pgid"]==os.getpid(),"Child resource admission")\n    libc.fegetround.argtypes=()\n    libc.fegetround.restype=ctypes.c_int\n    limits.update(rounding_mode_before=int(libc.fegetround()),\n        rounding_mode_required="glibc FE_TONEAREST (0); checked, never changed",\n        libc=list(platform.libc_ver()),\n        float_info={name:getattr(sys.float_info,name) for name in\n                    ("radix","mant_dig","max_exp","min_exp","rounds")})\n    require(limits["libc"][0]=="glibc" and limits["rounding_mode_before"]==0\n        and sys.float_info.radix==2 and sys.float_info.mant_dig==53\n        and sys.float_info.max_exp==1024 and sys.float_info.min_exp==-1021,\n        "Binary64/rounding contract")\n    limits["numpy_distribution_version"]=importlib.metadata.version("numpy")\n    require(limits["numpy_distribution_version"]=="2.3.5","Frozen NumPy distribution")\n    owner=json.loads((root/"OWNED_REQUEST.json").read_text())\n    require(owner["request_id"]=="hcsn-state-generator-r5-20261230-v1"\n        and owner["source_commit"]==commit\n        and owner["parent_identity"]==before_parent and owner["cpu"]==cpu,\n        "Owned request binding")\n    limits.update(status="ready_before_gate",scientific_module_imported=False)\n    save_limits()\n    gate=os.read(gate_fd,1)\n    os.close(gate_fd)\n    require(gate==b"G" and os.getppid()==parent_pid\n        and identity(parent_pid)==before_parent\n        and read_death_signal()==int(signal.SIGKILL),"Unique live-parent gate")\n    handshake=json.loads((root/"RESOURCE_HANDSHAKE.json").read_text())\n    parent=handshake["parent"]\n    B=handshake["parent_limit_bytes"]\n    require(handshake["request_id"]==owner["request_id"]\n        and handshake["source_commit"]==commit\n        and handshake["child_identity"]==limits["identity"]\n        and handshake["child_limit_bytes"]==WORKER_BYTES\n        and handshake["total_process_address_limit_bytes"]==B+WORKER_BYTES\n        and (256<<20)<=B<=(4096<<20)\n        and parent["identity"]==before_parent\n        and parent["rlimit_as"]==[B,B]\n        and parent["rlimit_fsize"]==[FILE_BYTES]*2\n        and parent["rlimit_cpu"]==owner["parent_cpu_limits"]\n        and B==owner["parent_limit_bytes"]\n        and parent["thread_affinities"]\n        and all(mask==[cpu] for mask in parent["thread_affinities"].values()),\n        "Actual parent-child resource handshake")\n    limits.update(status="completed",science_gate_received=True,\n        parent_limit_bytes=B,total_process_address_limit_bytes=B+WORKER_BYTES)\n    save_limits()\nexcept BaseException as error:\n    limits.update(status="failed",error_type=type(error).__name__,error=str(error))\n    try:\n        save_limits()\n    except BaseException as recording_error:\n        print("Resource receipt could not be saved: "+repr(recording_error),\n              file=sys.stderr,flush=True)\n    raise\n\nsys.path.insert(0,str(source))\nfor name,path in (("tools",source/"tools"),("tools.hcsn",source/"tools"/"hcsn")):\n    require(name not in sys.modules,"Unexpected preloaded project namespace")\n    module=types.ModuleType(name)\n    module.__package__,module.__path__=name,[str(path)]\n    module.__spec__=importlib.machinery.ModuleSpec(name,loader=None,is_package=True)\n    module.__spec__.submodule_search_locations=[str(path)]\n    sys.modules[name]=module\nsys.argv=["qualify","--output-directory",output,"--source-commit",commit]\ntry:\n    runpy.run_module("tools.hcsn.state_generator_20261230_r5.qualify",run_name="__main__")\nfinally:\n    try:\n        limits.update(rounding_mode_after=int(libc.fegetround()),\n            affinity_after=sorted(os.sched_getaffinity(0)),thread_affinities_after=pin_threads(),\n            rlimit_as_after=list(resource.getrlimit(resource.RLIMIT_AS)),\n            rlimit_cpu_after=list(resource.getrlimit(resource.RLIMIT_CPU)),\n            rlimit_fsize_after=list(resource.getrlimit(resource.RLIMIT_FSIZE)),\n            parent_death_signal_after=read_death_signal(),\n            parent_pid_after=os.getppid(),\n            peak_rss_after_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,\n            numpy_imported_version=getattr(sys.modules.get("numpy"),"__version__",None),\n            post_status="completed")\n    except BaseException as error:\n        limits.update(post_status="failed",post_error_type=type(error).__name__,\n                      post_error=str(error))\n    try:\n        save_limits()\n    except BaseException as error:\n        print("Final resource receipt could not be saved: "+repr(error),file=sys.stderr,flush=True)\n'
CHILD_SHA256='0c9180ef5f13c7171665eebbaae1e2e2e66c71983c51510f3877e0202b2a5918'
"""Owned one-shot CTMC controller with a gated child and complete deadline."""
import hashlib
import json
import math
import os
import pathlib
import resource
import signal
import subprocess
import sys
import time
import traceback
import uuid
import zipfile
from datetime import datetime, timezone

STARTED=globals().get("PAYLOAD_STARTED",time.perf_counter())
DEADLINE=STARTED+240.
MIB=1<<20
PARENT_MIN,PARENT_MAX,CHILD_BYTES=256*MIB,4096*MIB,1024*MIB
FILE_BYTES,ARTIFACT_BYTES=64*MIB,32*MIB
CHILD_CPU=(185,190)
ROOT=pathlib.Path.cwd()/("hcsn_ctmc_"+SOURCE_COMMIT[:12]+"_v1")
REPO,OUT=ROOT/"source",ROOT/"science"
WRAPPER={"schema":"hepta.hcsn.ctmc-cloud-wrapper.v2",
    "execution_id":str(uuid.uuid4()),"utc":datetime.now(timezone.utc).isoformat(),
    "source_commit":SOURCE_COMMIT,"request_id":REQUEST_ID,
    "provider":os.environ.get("HCSN_EXECUTION_PROVIDER","unspecified CPU"),
    "provider_identity_authority":"External HeptaRuntime dispatch/collection receipt",
    "status":"preparing","accepted":False,"child_attempts":0,"child_processes_started":0,
    "science_gate_writes":0,"gate_write_intent":False,
    "wrapper_deadline_seconds":240,"scientific_budget_seconds":180,
    "child_soft_timeout_seconds":225,"child_hard_timeout_seconds":240,
    "parent_extra_cpu_seconds":[60,65],"child_cpu_seconds":list(CHILD_CPU),
    "single_file_limit_bytes":FILE_BYTES,"artifact_profile_bytes":ARTIFACT_BYTES,
    "parent_min_as_bytes":PARENT_MIN,"parent_max_as_bytes":PARENT_MAX,
    "new_gaussian_evaluations":0,"new_reference_evaluations":0,"saved_reference_rows":39,
    "source_progress":[],"artifact_reads":[],"source_sha256":{},"parent_signals":[],
    "global_deadline_triggered":False,"soft_timeout_triggered":False,
    "hard_timeout_triggered":False,
    "provider_release":"External original-request inspect/collect must confirm release",
    "memory_scope":"Actual parent hard budget B plus child hard 1 GiB; never total 1 GiB",
    "durability_scope":"Journal stages are fsynced. Arrays may remain only in RAM until finally archive; hard kill leaves unarchived work unknown."}
child=None
child_identity=None
child_started=None
gate_read=gate_write=None
science=receipt=limits=None
inner_verified=False
parent_stop_raised=False
cleanup_active=False

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def check_deadline(stage):
    elapsed=time.perf_counter()-STARTED
    if elapsed>=240.:
        WRAPPER.update(global_deadline_triggered=True,deadline_stage=stage,
                       deadline_observed_seconds=elapsed)
        raise TimeoutError("Complete wrapper deadline, including archive")

def parent_stop(signum,frame):
    global parent_stop_raised
    WRAPPER["parent_signals"].append({"number":signum,"seconds":time.perf_counter()-STARTED})
    if signum==signal.SIGALRM:
        WRAPPER["global_deadline_triggered"]=True
    if cleanup_active:
        return
    parent_stop_raised=True
    raise RuntimeError("Owned controller interrupted by signal "+str(signum))

def identity(pid):
    tail=pathlib.Path("/proc/"+str(pid)+"/stat").read_text().rsplit(")",1)[1].split()
    return {"pid":pid,"pgid":os.getpgid(pid),"start_ticks":int(tail[19])}

def memory():
    result={}
    for line in pathlib.Path("/proc/self/status").read_text().splitlines():
        if line.startswith(("VmSize:","VmRSS:","VmPeak:")):
            key,value=line.split(":",1)
            result[key+"_bytes"]=int(value.split()[0])*1024
    use=resource.getrusage(resource.RUSAGE_SELF)
    result.update(peak_rss_bytes=use.ru_maxrss*1024,user_cpu_seconds=use.ru_utime,
                  system_cpu_seconds=use.ru_stime)
    return result

def pin_threads(cpu):
    for _ in range(3):
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                os.sched_setaffinity(int(item.name),{cpu})
            except ProcessLookupError:
                pass
        masks={}
        for item in pathlib.Path("/proc/self/task").iterdir():
            try:
                masks[item.name]=sorted(os.sched_getaffinity(int(item.name)))
            except ProcessLookupError:
                pass
        if masks and all(mask==[cpu] for mask in masks.values()):
            return masks
    raise RuntimeError("Every owned parent thread must share the one admitted CPU")

def parent_resources(cpu=None):
    try:
        return {"status":"observed","identity":identity(os.getpid()),
            "affinity":sorted(os.sched_getaffinity(0)),
            "thread_affinities":pin_threads(cpu) if cpu is not None else {},
            "rlimit_as":list(resource.getrlimit(resource.RLIMIT_AS)),
            "rlimit_cpu":list(resource.getrlimit(resource.RLIMIT_CPU)),
            "rlimit_fsize":list(resource.getrlimit(resource.RLIMIT_FSIZE)),
            "memory":memory()}
    except Exception as error:
        return {"status":"unavailable","error_type":type(error).__name__,"error":str(error)}

def dump(path,value):
    temporary=path.with_suffix(path.suffix+".new")
    with temporary.open("w",encoding="utf-8") as handle:
        json.dump(value,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)

def sha(path):
    digest=hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            check_deadline("hash:"+path.name)
            chunk=handle.read(1<<20)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()

def read_result(path):
    record={"path":str(path.relative_to(ROOT)),"status":"started"}
    WRAPPER["artifact_reads"].append(record)
    if not path.exists():
        record["status"]="missing"
        return None
    try:
        check_deadline("read:"+path.name)
        require(path.stat().st_size<=FILE_BYTES,"Result exceeds the admitted single-file cap")
        record.update(bytes=path.stat().st_size,sha256=sha(path))
        value=json.loads(path.read_text(encoding="utf-8"))
        require(isinstance(value,dict),"A result object is required")
        record["status"]="completed"
        return value
    except Exception as error:
        record.update(status="unreadable",error_type=type(error).__name__,error=str(error))
        return None

def terminate_and_reap(process,expected,reason,grace_seconds=0.):
    record={"reason":reason,"needed":process is not None and process.poll() is None}
    WRAPPER.setdefault("termination_attempts",[]).append(record)
    if process is None:
        record["confirmed"]=True
        return
    for sig,grace in ((signal.SIGTERM,grace_seconds),(signal.SIGKILL,10.)):
        if process.poll() is not None:
            break
        if sig==signal.SIGTERM and grace<=0:
            continue
        try:
            current=identity(process.pid)
            if expected is None:
                # A not-yet-reaped direct child cannot have its PID reused.
                tail=pathlib.Path("/proc/"+str(process.pid)+"/stat").read_text().rsplit(")",1)[1].split()
                if int(tail[1])==os.getpid() and current["pgid"]==process.pid:
                    expected=current
                    record["late_owned_identity"]=current
        except (ProcessLookupError,FileNotFoundError):
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            break
        if expected is None or current!=expected or current["pgid"]!=process.pid:
            record.update(identity_mismatch=True,observed_identity=current)
            break
        try:
            os.killpg(process.pid,sig)
            record.setdefault("signals",[]).append(sig.name)
            if sig==signal.SIGKILL:
                WRAPPER["owned_kill_used"]=True
        except ProcessLookupError:
            record["group_already_absent"]=True
        try:
            process.wait(timeout=max(.001,grace))
        except subprocess.TimeoutExpired:
            continue
    record.update(confirmed=process.poll() is not None,returncode=process.returncode)

if any((pathlib.Path.cwd()/name).exists() for name in
       ("CTMC_CLOUD_RESULTS.zip","CTMC_CLOUD_RECEIPT.json")):
    print(json.dumps({"status":"rejected_existing_artifacts","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0}),flush=True)
    raise SystemExit(2)
try:
    ROOT.mkdir(exist_ok=False)
except FileExistsError:
    print(json.dumps({"status":"rejected_existing_run","request_id":REQUEST_ID,
        "source_commit":SOURCE_COMMIT,"child_attempts":0,
        "instruction":"Inspect the original request; never rerun this payload."}),flush=True)
    raise SystemExit(2)

cpu=None
parent_limit=None
parent_cpu=None
try:
    require(sys.platform=="linux","Fixed Linux resource environment")
    for name in ("SIGTERM","SIGXCPU","SIGXFSZ","SIGALRM"):
        signal.signal(getattr(signal,name),parent_stop)
    signal.setitimer(signal.ITIMER_REAL,max(.001,DEADLINE-time.perf_counter()))
    REPO.mkdir()
    before=parent_resources()
    require(before["status"]=="observed" and before["affinity"],"Actual parent preflight")
    WRAPPER["parent_resource_before"]=before
    quantum=64*MIB
    parent_limit=max(PARENT_MIN,
        ((before["memory"]["VmSize_bytes"]+quantum-1)//quantum)*quantum+quantum)
    require(parent_limit<=PARENT_MAX,"Parent exceeds the declared 4 GiB AS ceiling")
    cpu=min(before["affinity"])
    cpu_base=math.ceil(before["memory"]["user_cpu_seconds"]+
                       before["memory"]["system_cpu_seconds"])
    parent_cpu=(cpu_base+60,cpu_base+65)
    old_as=resource.getrlimit(resource.RLIMIT_AS)
    old_cpu=resource.getrlimit(resource.RLIMIT_CPU)
    old_file=resource.getrlimit(resource.RLIMIT_FSIZE)
    require(old_as[1]==resource.RLIM_INFINITY or old_as[1]>=max(parent_limit,CHILD_BYTES),
            "Inherited hard AS cannot admit the declared parent and child")
    require(old_cpu[1]==resource.RLIM_INFINITY or old_cpu[1]>=max(parent_cpu[1],CHILD_CPU[1]),
            "Inherited hard CPU cannot admit declared relative budgets")
    require(old_file[1]==resource.RLIM_INFINITY or old_file[1]>=FILE_BYTES,
            "Inherited single-file hard cap is incompatible")
    # Preserve inherited hard AS/CPU only until the blocked child has forked.
    resource.setrlimit(resource.RLIMIT_AS,(parent_limit,old_as[1]))
    resource.setrlimit(resource.RLIMIT_CPU,(parent_cpu[0],old_cpu[1]))
    resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_BYTES,FILE_BYTES))
    pin_threads(cpu)
    WRAPPER.update(parent_limit_bytes=parent_limit,child_limit_bytes=CHILD_BYTES,
        total_process_address_limit_bytes=parent_limit+CHILD_BYTES,
        parent_cpu_limits=list(parent_cpu),logical_cpu=cpu,
        parent_budget_rule="max(256MiB,ceil(VmSize/64MiB)*64MiB+64MiB), at most4GiB")
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    require(set(FILES)==set(FILE_SHA256),"Embedded source/hash path sets differ")
    actual_bytes=0
    for name,content in FILES.items():
        check_deadline("materialize_source")
        relative=pathlib.Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts,
                "Safe fixed source path")
        record={"path":name,"status":"started"}
        WRAPPER["source_progress"].append(record)
        data=content.encode("utf-8")
        digest=hashlib.sha256(data).hexdigest()
        require(digest==FILE_SHA256[name],"Embedded source identity: "+name)
        path=REPO/relative
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
        require(path.read_bytes()==data,"Materialized source changed")
        actual_bytes+=len(data)
        WRAPPER["source_sha256"][name]=digest
        record.update(status="completed",bytes=len(data),sha256=digest)
    require(actual_bytes==DECLARED_SOURCE_BYTES,"Frozen byte count differs")
    manifest=json.loads((REPO/"tools/hcsn/state_generator_20261230_r5/SOURCE_MANIFEST.json").read_text())
    for item in manifest["files"]:
        require(item["path"] in FILE_SHA256 and sha(REPO/item["path"])==item["sha256"],
                "Frozen manifest differs")
    child_path=ROOT/"child.py"
    child_path.write_text(CHILD_CODE,encoding="utf-8")
    require(sha(child_path)==CHILD_SHA256,"Child source identity")
    owner={"request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,
        "parent_identity":identity(os.getpid()),"cpu":cpu,
        "parent_limit_bytes":parent_limit,"parent_cpu_limits":list(parent_cpu),
        "wrapper_execution_id":WRAPPER["execution_id"]}
    dump(ROOT/"OWNED_REQUEST.json",owner)
    WRAPPER.update(source_identity_verified=True,source_bytes=actual_bytes,
        child_source_sha256=CHILD_SHA256,preparation_seconds=time.perf_counter()-STARTED,
        status="child_starting",child_attempts=1)
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
    env=dict(os.environ)
    for name in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        env[name]="1"
    env.update(PYTHONDONTWRITEBYTECODE="1",
               HCSN_EXECUTION_PROVIDER=WRAPPER["provider"]+"; "+REQUEST_ID)
    gate_read,gate_write=os.pipe()
    check_deadline("child_start")
    child_started=time.perf_counter()
    WRAPPER["child_spawn_outcome"]="attempt_started"
    with (ROOT/"STDOUT.log").open("xb") as stdout,(ROOT/"STDERR.log").open("xb") as stderr:
        child=subprocess.Popen([sys.executable,"-B",str(child_path),str(ROOT),
            str(REPO),str(OUT),SOURCE_COMMIT,str(os.getpid()),
            str(owner["parent_identity"]["start_ticks"]),str(cpu),str(gate_read)],
            cwd=REPO,env=env,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,
            pass_fds=(gate_read,),start_new_session=True)
        WRAPPER.update(child_pid=child.pid,child_processes_started=1,
                       child_spawn_outcome="popen_returned")
        os.close(gate_read)
        gate_read=None
        child_identity=identity(child.pid)
        WRAPPER.update(status="child_ready_wait",child_identity=child_identity)
        # The child inherited the original hard limits; harden parent separately.
        resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
        resource.setrlimit(resource.RLIMIT_CPU,parent_cpu)
        parent=parent_resources(cpu)
        require(parent["status"]=="observed"
            and parent["rlimit_as"]==[parent_limit]*2
            and parent["rlimit_cpu"]==list(parent_cpu)
            and parent["rlimit_fsize"]==[FILE_BYTES]*2
            and parent["memory"]["VmSize_bytes"]<=parent_limit,
            "Actual bounded parent admission")
        WRAPPER["parent_resource_admitted"]=parent
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        ready_deadline=min(DEADLINE,child_started+30.)
        ready=None
        while time.perf_counter()<ready_deadline:
            check_deadline("child_ready")
            path=ROOT/"RESOURCE_LIMITS.json"
            if path.exists():
                ready=json.loads(path.read_text())
                if ready.get("status")=="failed":
                    raise RuntimeError("Child resource admission failed")
                if ready.get("status")=="ready_before_gate":
                    break
            require(child.poll() is None,"Child exited before the scientific gate")
            time.sleep(.05)
        require(ready is not None and ready.get("status")=="ready_before_gate",
                "Thirty-second child readiness deadline")
        require(ready["identity"]==child_identity
            and ready["parent_identity"]==owner["parent_identity"]
            and ready["parent_installation_race_check"] is True
            and ready["parent_death_signal_readback"]==int(signal.SIGKILL)
            and ready["rlimit_as_actual"]==[CHILD_BYTES]*2
            and ready["rlimit_cpu_actual"]==list(CHILD_CPU)
            and ready["rlimit_fsize_actual"]==[FILE_BYTES]*2
            and ready["numpy_already_loaded"] is False
            and ready["scientific_module_imported"] is False
            and ready["thread_affinities"]
            and all(mask==[cpu] for mask in ready["thread_affinities"].values()),
            "Bound child resource receipt")
        handshake={"request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,
            "parent":parent,"child_identity":child_identity,
            "parent_limit_bytes":parent_limit,"child_limit_bytes":CHILD_BYTES,
            "total_process_address_limit_bytes":parent_limit+CHILD_BYTES,
            "logical_cpu":cpu,"wrapper_absolute_monotonic_deadline":DEADLINE}
        dump(ROOT/"RESOURCE_HANDSHAKE.json",handshake)
        require(child.poll() is None,"Child disappeared before the gate")
        check_deadline("scientific_gate")
        WRAPPER["gate_write_intent"]=True
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        require(os.write(gate_write,b"G")==1,"Unique science gate write")
        os.close(gate_write)
        gate_write=None
        WRAPPER.update(science_gate_writes=1,status="child_running")
        dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
        soft_deadline=min(child_started+225.,DEADLINE-15.)
        try:
            child.wait(timeout=max(.001,soft_deadline-time.perf_counter()))
        except subprocess.TimeoutExpired:
            WRAPPER["soft_timeout_triggered"]=True
            terminate_and_reap(child,child_identity,"Declared soft deadline",
                               max(0.,min(15.,DEADLINE-time.perf_counter())))
            WRAPPER["hard_timeout_triggered"]=any(
                "SIGKILL" in row.get("signals",[]) for row in
                WRAPPER.get("termination_attempts",[]))
    WRAPPER.update(child_seconds=time.perf_counter()-child_started,
        child_returncode=child.returncode,
        status="child_terminal" if child.poll() is not None else "child_unknown")
except BaseException as error:
    if child is None and WRAPPER.get("child_spawn_outcome")=="attempt_started":
        WRAPPER["child_spawn_outcome"]="unknown_popen_return"
    if WRAPPER["source_progress"] and WRAPPER["source_progress"][-1]["status"]=="started":
        WRAPPER["source_progress"][-1].update(status="failed",
            error_type=type(error).__name__,error=str(error))
    WRAPPER.update(status="wrapper_failed",accepted=False,error_type=type(error).__name__,
                   error=str(error),traceback=traceback.format_exc())
finally:
    cleanup_active=True
    for fd in (gate_read,gate_write):
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
    gate_read=gate_write=None
    try:
        if child is not None and child.poll() is None:
            terminate_and_reap(child,child_identity,"Owned finally cleanup",0.)
    except BaseException as error:
        WRAPPER["cleanup_error"]={"type":type(error).__name__,"message":str(error)}
    WRAPPER["child_launch_confirmed_absent"]=(child is None
        and WRAPPER.get("child_spawn_outcome") is None)
    WRAPPER["child_termination_confirmed"]=(
        WRAPPER["child_launch_confirmed_absent"]
        or (child is not None and child.poll() is not None))
    if child is not None:
        WRAPPER["child_returncode"]=child.returncode
    if child_started is not None:
        WRAPPER["child_seconds"]=time.perf_counter()-child_started
    try:
        if parent_limit is not None:
            resource.setrlimit(resource.RLIMIT_AS,(parent_limit,parent_limit))
        if parent_cpu is not None:
            resource.setrlimit(resource.RLIMIT_CPU,parent_cpu)
    except BaseException as error:
        WRAPPER["parent_final_hardening_error"]={"type":type(error).__name__,"message":str(error)}
    WRAPPER["parent_resource_after_child"]=parent_resources(cpu)
    cleanup_active=False

try:
    require(WRAPPER["child_termination_confirmed"],"Unreaped child; no archive work admitted")
    check_deadline("evidence_read")
    limits=read_result(ROOT/"RESOURCE_LIMITS.json")
    science=read_result(OUT/"RESULTS.json")
    receipt=read_result(OUT/"EXECUTION_RECEIPT.json")
    progress=read_result(OUT/"PROGRESS.json")
    WRAPPER["resource_limits"]=limits
    WRAPPER["science_status"]=science.get("status") if science is not None else "unknown"
    WRAPPER["science_acceptance"]=science.get("acceptance") if science is not None else None
    WRAPPER["science_execution_id"]=science.get("execution_id") if science is not None else None
    WRAPPER["final_science_receipt"]=receipt
    WRAPPER["last_saved_progress_status"]=progress.get("status") if progress is not None else "unavailable"
    parent=WRAPPER.get("parent_resource_admitted",{})
    parent_after=WRAPPER.get("parent_resource_after_child",{})
    limits_ok=(limits is not None and limits.get("status")=="completed"
        and limits.get("science_gate_received") is True
        and limits.get("set_before_numpy_import") is True
        and limits.get("numpy_already_loaded") is False
        and limits.get("affinity_actual")==[cpu]
        and limits.get("rlimit_as_actual")==[CHILD_BYTES]*2
        and limits.get("rlimit_cpu_actual")==list(CHILD_CPU)
        and limits.get("rlimit_fsize_actual")==[FILE_BYTES]*2
        and limits.get("rounding_mode_before")==0
        and limits.get("post_status")=="completed"
        and limits.get("rounding_mode_after")==0
        and limits.get("affinity_after")==[cpu]
        and limits.get("rlimit_as_after")==[CHILD_BYTES]*2
        and limits.get("rlimit_cpu_after")==list(CHILD_CPU)
        and limits.get("rlimit_fsize_after")==[FILE_BYTES]*2
        and limits.get("parent_death_signal_after")==int(signal.SIGKILL)
        and limits.get("parent_installation_race_check") is True
        and limits.get("parent_pid_after")==os.getpid()
        and limits.get("numpy_distribution_version")=="2.3.5"
        and limits.get("numpy_imported_version")=="2.3.5"
        and parent.get("rlimit_as")==[parent_limit]*2
        and parent.get("rlimit_cpu")==list(parent_cpu)
        and parent.get("rlimit_fsize")==[FILE_BYTES]*2
        and parent_after.get("rlimit_as")==[parent_limit]*2
        and parent_after.get("rlimit_cpu")==list(parent_cpu)
        and parent_after.get("rlimit_fsize")==[FILE_BYTES]*2
        and parent.get("affinity")==[cpu] and parent_after.get("affinity")==[cpu]
        and parent.get("thread_affinities") and parent_after.get("thread_affinities")
        and all(mask==[cpu] for mask in parent["thread_affinities"].values())
        and all(mask==[cpu] for mask in parent_after["thread_affinities"].values())
        and limits.get("thread_affinities_after")
        and all(mask==[cpu] for mask in limits["thread_affinities_after"].values())
        and WRAPPER.get("science_gate_writes")==1)
    identities_ok=(science is not None and receipt is not None
        and science.get("source_commit")==SOURCE_COMMIT
        and receipt.get("source_commit")==SOURCE_COMMIT
        and science.get("execution_id")==receipt.get("execution_id")
        and bool(science.get("execution_id"))
        and science.get("request_id")==REQUEST_ID and receipt.get("request_id")==REQUEST_ID)
    spec_ok=False
    if science is not None:
        models=science.get("models",{})
        cases=science.get("cases",{})
        counts=science.get("budget",{}).get("counts",{})
        abi=science.get("gradual_underflow_abi",{})
        expected_counts={"weight_table":24,"exp_series_term":1176,"exp_square":216,
            "poisson_update":8472,"generator":6,"generator_row":1704,
            "power_step":2112,"power_components":691968,"cdf_query":240,
            "weighted_terms":84720,"component_count":72,"checkpoint":36}
        spec_ok=(len(models)==6 and {m.get("dimension") for m in models.values()}=={188,380}
            and len(cases)==12 and sum(len(c.get("checkpoints",[])) for c in cases.values())==36
            and len(science.get("weights",{}))==24 and counts==expected_counts
            and science.get("reference_rows_read")==39
            and all(science.get(k)==0 for k in ("new_financial_evaluations",
                "new_gaussian_evaluations","new_reference_evaluations",
                "new_stochastic_paths","new_lp_solves","new_optimizations"))
            and science.get("full_spatial_weak_bound_available") is False
            and science.get("environment",{}).get("numpy")=="2.3.5"
            and len(abi)==4 and all(v is True for v in abi.values()))
    inner=OUT/"CTMC_RESULTS.zip"
    if inner.exists():
        WRAPPER["inner_archive"]={"bytes":inner.stat().st_size,"sha256":sha(inner)}
        inner_verified=(receipt is not None and receipt.get("archive_error") is None
            and receipt.get("archive_sha256")==WRAPPER["inner_archive"]["sha256"]
            and receipt.get("archive_bytes")==WRAPPER["inner_archive"]["bytes"])
    WRAPPER.update(resource_contract_verified=limits_ok,
        result_identities_verified=identities_ok,frozen_panel_shape_verified=spec_ok,
        inner_archive_verified=inner_verified)
    WRAPPER["accepted"]=(WRAPPER.get("status")=="child_terminal"
        and child is not None and child.returncode==0
        and not WRAPPER["soft_timeout_triggered"] and not WRAPPER["hard_timeout_triggered"]
        and not WRAPPER["global_deadline_triggered"] and not WRAPPER["parent_signals"]
        and WRAPPER["child_termination_confirmed"]
        and WRAPPER.get("source_identity_verified") is True
        and limits_ok and identities_ok and spec_ok and inner_verified
        and science.get("acceptance") is True and receipt.get("acceptance") is True)
except BaseException as error:
    WRAPPER.update(accepted=False,evidence_read_error_type=type(error).__name__,
        evidence_read_error=str(error),evidence_read_traceback=traceback.format_exc())

WRAPPER["before_archive_seconds"]=time.perf_counter()-STARTED
try:
    dump(ROOT/"CLOUD_WRAPPER.json",WRAPPER)
except BaseException as error:
    WRAPPER.update(accepted=False,wrapper_save_error_type=type(error).__name__,
                   wrapper_save_error=str(error))

archive=pathlib.Path.cwd()/"CTMC_CLOUD_RESULTS.zip"
receipt_path=pathlib.Path.cwd()/"CTMC_CLOUD_RECEIPT.json"
archive_started=time.perf_counter()
archive_error=None
archive_hash=None
archive_bytes=None
try:
    require(WRAPPER["child_termination_confirmed"],"No archive until owned child is reaped")
    check_deadline("outer_archive_start")
    with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as packed:
        for path in sorted(ROOT.iterdir()):
            check_deadline("outer_archive_root_file")
            require(not path.is_symlink(),"No artifact symlink")
            if path.is_file():
                require(path.stat().st_size<=FILE_BYTES,"Single-file artifact limit")
                packed.write(path,path.name)
        if inner_verified:
            check_deadline("outer_archive_inner_zip")
            packed.write(OUT/"CTMC_RESULTS.zip","science/CTMC_RESULTS.zip",
                         compress_type=zipfile.ZIP_STORED)
            for name in ("EXECUTION_RECEIPT.json","ARCHIVE_FAILURE.json"):
                check_deadline("outer_archive_science_receipt")
                path=OUT/name
                if path.exists():
                    packed.write(path,"science/"+name)
        elif OUT.exists():
            for path in sorted(OUT.rglob("*")):
                check_deadline("outer_archive_partial_raw")
                require(not path.is_symlink(),"No artifact symlink")
                if path.is_file() and path!=OUT/"CTMC_RESULTS.zip":
                    require(path.stat().st_size<=FILE_BYTES,"Single-file artifact limit")
                    packed.write(path,"science/"+str(path.relative_to(OUT)))
    archive_hash,archive_bytes=sha(archive),archive.stat().st_size
    check_deadline("outer_archive_completed")
except BaseException as error:
    archive_error={"type":type(error).__name__,"message":str(error),
                   "traceback":traceback.format_exc()}
    try:
        dump(ROOT/"OUTER_ARCHIVE_FAILURE.json",{"wrapper":WRAPPER,"failure":archive_error})
    except BaseException as recording_error:
        archive_error["recording_error"]=repr(recording_error)

parent_final=parent_resources(cpu)
child_peak=limits.get("peak_rss_after_bytes") if limits is not None else None
parent_peak=parent_final.get("memory",{}).get("peak_rss_bytes")
size_ok=archive_bytes is not None and archive_bytes<=ARTIFACT_BYTES
elapsed=time.perf_counter()-STARTED
deadline_ok=elapsed<=240. and not WRAPPER["global_deadline_triggered"]
final={"schema":"hepta.hcsn.ctmc-cloud-receipt.v2",
    "request_id":REQUEST_ID,"source_commit":SOURCE_COMMIT,"wrapper":WRAPPER,
    "archive_sha256":archive_hash,"archive_bytes":archive_bytes,
    "archive_size_within_32_mib_profile":size_ok,"archive_error":archive_error,
    "external_archive_seconds":time.perf_counter()-archive_started,
    "wrapper_seconds_through_archive":elapsed,"wrapper_240_seconds":deadline_ok,
    "parent_resource_final":parent_final,"owned_child_peak_rss_bytes":child_peak,
    "conservative_parent_child_peak_sum_bytes":parent_peak+child_peak
        if parent_peak is not None and child_peak is not None else None,
    "peak_sum_note":"Separate historical peaks, not a simultaneous measured maximum. Hard address budget is B+1GiB.",
    "total_process_address_limit_bytes":parent_limit+CHILD_BYTES if parent_limit is not None else None,
    "acceptance":WRAPPER["accepted"] and archive_error is None and size_ok and deadline_ok
        and not WRAPPER["parent_signals"],
    "provider_release":"Pending external original-request inspect/collect confirmation"}
try:
    with receipt_path.open("x",encoding="utf-8") as handle:
        json.dump(final,handle,ensure_ascii=False,indent=2,allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    final["wrapper_seconds_after_initial_receipt"]=time.perf_counter()-STARTED
    if final["wrapper_seconds_after_initial_receipt"]>240. or WRAPPER["parent_signals"]:
        final.update(acceptance=False,wrapper_240_seconds=False)
        dump(receipt_path,final)
except BaseException as error:
    final.update(acceptance=False,receipt_save_error_type=type(error).__name__,
                 receipt_save_error=str(error))
finally:
    # At deadline only bounded reap/minimal failure bookkeeping remains;
    # neither scientific work nor another archive attempt is started.
    signal.setitimer(signal.ITIMER_REAL,0)
print(json.dumps(final,ensure_ascii=False,allow_nan=False),flush=True)

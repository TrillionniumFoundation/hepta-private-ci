# Q147共同问题唯一编译门

本门先核对历史939b所用完整固定问题，后续训练或原生编辑另经根节点审阅。初值是原R3；939b权重不在输入中，不作warm-start或调参。本门最多一次common compiler，0优化器、0训练、0候选、0Actor、0H生成、0sigmoid/log/tanh、0DP、0新标签。8202次固定B的精确h·ΔB属于实际数学工作，必须计入科学成本。

同题数学保持已静审的common源码：旧19959比较=8865变量+11094常量；新10322比较=4300变量+6022常量；另有原16404条B trust、完整196参数R4和RN32盒。旧C的前147列必须逐字命中独立原SHA c735eb651e4b44ed0d8f17b3b70a82da2868b60aca6280c7abae3743f20e4a56。固定B的d、tangent及曲率余项精确进入Q右端，不能删除非Q语义。

Fresh5的16世界已曝光；不读取Fresh6、不重新choose_witness/argmax。原4448 witness及7140成员H/mask、forced5逐项绑定。目标仍为world1/state86 READ2，四个WAIT1保持原可达路径。历史939b质量和统一θ证据不转移给新参数。

相对已审ebfa稿，common仅增加已计算d列表、原parent数组引用和原centers引用的返回保全；无新增点积、约束或界。逐行E复用，147坐标量化公式仍实际核对并计数。完整差异随包保存。

## 完整原字与结构codec

7个MATRIX_i.npz，每块≤2048行，包含A/rhs/[origin,row_id,gid,w,u]，完整顺序固定为旧8865、新4300。全A/rhs及参数另给raw SHA。H有限且|h|≤1、bias精确1；每个变量行必须含精确±1。

下游不叠加原11数据与15.5MB稠密A，而用H字典、行身份、rhs和原字参数恢复同一A。首门逐13165行与实际dense A全字比对并核整个SHA；后继仅作字节解码，不重做compiler、B dot或bounds。

| 基础工件 | 字节 |
|---|---:|
| old H：8202×49 F64 | 3,215,184 |
| fresh canonical H：4448×49 F64 | 1,743,616 |
| fresh gid：4448 int32 | 17,792 |
| 13165×5 int32身份 | 263,300 |
| 13165 F64 RHS | 105,320 |
| 686 F64参数字 | 5,488 |
| 原R3 gzip | 162,023 |
| 合计 | 5,512,723 |

686词布局：q0[0:147]、lower[147:294]、upper[294:441]、B49[441:490]、parent196[490:686]。基础每件<4MiB，体积不依赖压缩比。

第8件EXACT_CONTRACT.zip包含全部原精确门：13165个active原RHS、11094个old常量RHS、6022个new常量difference以及8202个原d，共38483个有理数。二进制格式是8字节HQ147FR1、uint32条数，每条为sign:uint8、numlen:uint32、denlen:uint32及最小little-endian无符号幅度；零的分子空、sign=0、分母1。完整编码/解码后逐值等同原Fraction，计数38483。

合同还保存常量行身份/严格端点、完整old安全分组、原new witness与两个原target、147个原RN域界、完整source/input pins。旧常量按rhs+2^-36≤0，新常量按原first-legal严格或非严格条件，trust按每个d的1±d≥0承接；没有删门。后续必须绑定已完成首门及原H身份、完整B49字，不能只拿活跃矩阵跳过固定条件。

首门实测8件总字节、每件4MiB与文件数，并为下一source+protocol预留262144字节。仅在总量+预留≤8388608且文件数+2≤16时报告后继标准private-input可装。下一实际source/协议仍须逐字测量；若本门输出不fit，保留完整合同与负结论，不裁数据、不提交训练。原7块dense A独立保全，不放进下一输入包。

## 资源和失败

入口≤262144；本门13个private inputs为11原数据+source ZIP+协议，总量必须实测≤8MiB、每件≤4MiB。科学子进程沿正式CPU45/46、wall60、AS1GiB、FSIZE4MiB、NOFILE64、CORE0、单affinity和nice15。内部用whole-process CPU40/entry-wall55留封包余量。复用原runtime_guard，在NumPy导入前禁止额外线程/进程、SDK、SciPy和网络，保留真实threadpoolctl单线程检查及libm FE_TONEAREST观察。

实际NumPy/Python/BLAS文件SHA与线程/fenv前后保存；不声称旧LP平台等同或NumPy exp全域界。所有输入/source运行前后核SHA，目录及输出create-only。此门没有学习率、seed、候选选择或重复实验。

阶段CPU/wall仅计完整返回的阶段。RESULT的process CPU是形成时刻累计值，entry另报封包后的CPU/wall，正式resource after用于全child成本。失败部分不能因阶段未完成而被忽略。硬终止可能只留最后完整前缀，未观察区间不能报科学0；unknown只同身份对账。

固定收集16产物：7个dense矩阵块、8个shared工件、OUTPUTS.zip；另有官方两份attestation。文件缺失而entry仍存活时，只写明确unavailable占位，不伪造矩阵。原始/部分文件不覆盖，OUTPUTS不包含自身及15个大型单独产物。完整collect上限32MiB；单文件仍≤4MiB。源码没有提高官方限制。

首门实际通过只说明完整固定问题与codec一致。R3是否处于同一directed inner box单独报告；若为false，不准偷偷换初值。参数/Actor/NDU/独立数据/部署资格仍false，训练与原生调用仍0。历史direct冷构造33.970952秒与验收15.372276秒分别列账，本门共享预处理及下一各臂的新成本也分别列账；不把预处理复用当作一般算法效率证明。

## 静态准备状态

只进行了源文件AST/compile语法检查、原字复制/压缩/哈希；没有import科学模块或执行任何新数值函数。本门协议与唯一key冻结后仍需根节点单次执行准入。正常Colab/Kaggle优先，场地等待当前控制资格；不接触旧unknown或Pocket训练。

# Native176 到 variable-index ABI 源码桥接：独立静态审阅

## 结论和执行范围

完整阅读冻结桥接包六件、固定 Hepta runner/buffers/byte ABI 三件，以及原 Native176 router 和 codec V2 body encoder后，未发现两份桥接模块必须修改的数学或接口错误。可准备独立 geometry packing 与合成 transport 控制；本报告不授权新的 HIA、模型或部署执行。

审阅对象是公共仓库 TrillionniumFoundation/hepta-private-ci 的 tree `3bcb021473456dfb529f2987b5564a9ccd4f69b1`，六件共38,031 B。主源身份：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| native176_geometry.py | 6864 | 3bd81b50f0b546bd55e2b8398b30cdcd81d1f2ef168510117c9833ea1bb314bb |
| hia_index_wire.py | 7178 | e9b68fc13c02652de39b73ea190e628c3efe32afbcc6ff9837f955bfb29632fc |

本轮仅文本读取、文件身份和元数据检查；没有 import/执行桥接模块、量化实际 geometry、生成新 body、调用 Core/VM/ELF、运行模型或重放旧 query。原六件不变。逐件阅读范围与身份见 REVIEW_SOURCE_IDENTITIES_V1.json。

## 1. 精确 F32 到 Q16

输入 word 来自固定4字节的 int.from_bytes，因此为 u32。对绝对值位型，指数域 e、尾数域 f 给出精确单位整数 U：次正规时 U=f，否则 U=(2^23+f)2^(e−1)，且 |h|=U2^-149。故对 U/2^133 做 divmod 正好量化 65536|h|。

余数大于一半时进位；等于一半时仅奇数商进位；最后施符号。该顺序对负数也是 ties-to-even，两个符号零均给0，不经过 float。e!=255 与 magnitude<=0x43800000 限定有限且 |h|<=256。此时 U<=2^157，q∈[-2^24,2^24]，q+2^24∈[0,2^25]，u32LE足够。

原 FrozenCellRouter.quantize 的 twice-remainder 比较与本源码逐位等价。本轮未调用任一量化器。私有 helper _q16 本身没有额外 exact-int/u32 门；当前公开 packing 的原始 bytes 路径已提供该约束，因而不是阻断。未来若独立暴露该 helper，不得省去类型门。

## 2. 原件与6272字节布局

原6528 B先通过完整SHA `031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d`。每条544 B由512 B中心F32、24 B不解释的历史系数、8 B平方半径组成。每个半径还核对应RADII，要求0<R<=2^55。

新长度32+12×520=6272。头部magic/version2/N12/u64 generation/dimension128/reserved0，以及每条128个biased u32LE中心加u64LE半径，与已读codec_v2_gate.py一致。第i条从32+520i开始，末条末端恰为6272；不会把历史系数当中心或半径。

generation只接受canonical十进制u64字符串，排除bool、浮点、前导零、负数和溢出。完整值写入头，再拆低/高32位。它属于新profile声明，并非从旧Native176恢复的owner代际。后续作者拟采用新generation=2；实际body仍须一次受审packing后冻结SHA。

verify_stored_weights固定新b7b9ad7b…18432 B候选及c0fcabde…1536 B父行，没有混用历史十二patch或单patch。该函数只证明身份，有限F32/shape/完整父head及76状态仍须loader核实；不能据其返回宣称模型可加载。

## 3. 66对闭球严格分离

设D为中心距离平方，R、S为非负平方半径。两个实闭球严格分离等价于sqrt(D)>sqrt(R)+sqrt(S)，等价于A=D−R−S>0且A²>4RS。A>0不可省略；只比平方会接受某些A<0重叠情形。第二个严格号也必要：相切闭球有公共点，应拒绝。

源码逐对记录D、A、左右平方及判定，先加入pair_certificates，成功后才增加pairs_returned，因此首个失败对有记录。每坐标差绝对值<=2^25，128项距离平方<=2^57，适合u64。但分离证据平方不能只用u64：当前正半径下|A|<2^57、A²<2^114、4RS<=2^112。Python整数算式正确，不得由距离安全错误推出证据平方也可用64位。

固定66对全部通过后，任何有效量化query最多命中一球，first-hit与旧全扫描/重叠拒绝给相同索引。闭球仍用distance<=R；部分和提前排除只能用>R。无效query映射父。这里是条件性源级路由等价，不是对新ELF的全域机器证明，也未用旧24个literal冒充全域证明。

固定SHA会先拒绝修改后的合成geometry，故不能修改生产常量/伪造身份来测试任意roster。固定数据66对检查与一般数学证明必须分开。当前source-only尚无这66对新运行结果。

## 4. 真实runner与ABI

以下Hepta固定commit 2c9b23acfc4d25293797acc22221b1cf0e3e443c的三件已全文读取：

| 文件 | blob | 关键范围 |
|---|---|---|
| hepta/hia_agent_runner.py | df3f4f241c4859fd74e6f31e718890cb2ce502b7 | 97–277、288–323、340–456 |
| hepta/hia_agent_buffers.py | 8c1074a9437d4343f0d00c36b8dc3c24c68ce2a0 | 全文 |
| hepta/hia_native_byte_abi.py | 1c5e935b9544f824b1f589c36d34c8bf8a3aadce | 全文 |

borrowed ABI按query指针/长度、body指针/长度、generation_lo、generation_hi展开六个参数。runner使用c_uint64返回；高32位ABI状态、低32位Core码。wrapper错误返回status<<32，不进入Core。make_call的signatures/cases/kwargs与真run_native_batch签名一致；512+6272=6784 B快照、33312 B单buffer上限、warmup0/repetitions1/capture_buffersFalse都接对。

成功observation没有abi_status，错误为abi_rejected加非零abi_status。wire正确允许成功缺省或整数0，拒绝ABI错误；还核顶层终态、started、退出0、ELF pin、complete、全部调用计数、唯一观察、mismatchFalse、exact u32，以及child报告和parent post-exit两处buffer身份。

Core 0..12映射父/第code−1个patch；0x80000000在固定512 B query和有效body前提下仅作域错误回父。0x80000001/2/3、其它码及非u32均拒绝，不能先截高32位或全压成miss。accepted_route_only保留full-head与parent恢复为False。

accept_result检查的是可信caller直接接收的原返回，不是任意远端JSON的真实性证明。call/trace仍是可变字典；owner必须冻结并留存请求与原结果。合成控制回执不得作为实际HIA证据。

## 5. 下一执行包仍需闭合的边界

下列是原包已经保留的部署前置条件，不要求改写本次两模块：

1. 固定runner单文件不等于可导入的完整Hepta安装。_execution_module及snapshot/byte-wrapper selectors仍引入依赖、资源和环境选择；新owner须绑定完整包、被选helper、平台/解释器和环境。不能绕到裸CDLL。
2. runner拥有child、AS/CPU/wall与kill/reap，但清理超时可能抛异常而非返回结构化UNKNOWN。新owner必须先持久化intent，保留启动未知、清理异常和generation poison，禁止自动重发。
3. 原native模式返回parsed report、stdout/stderr SHA和wall_ns，不返回stdout/stderr原字节或wait4 CPU/RSS。保存完整returned result是准确口径，不可称完整原日志或独立路由CPU。作者已确认后续将这些缺项标null，并由新外层保存整个Runtime child的stdout/stderr和whole wait4，不重复加路由CPU。
4. 正常native截止判断主要在communicate后；快照/解析仍消耗时间。owner在使用route、改head前须核总deadline。wire只接受1..10000 ms，不计算累计剩余预算。
5. 逐hook调用最多88个router child，不是一次常驻ELF。完整50304×128 head、13种预期head身份、全部76状态恢复与多次hash须计成本；三行pin不能代替这些检查。

当前报告没有完整审计Hepta所有import闭包、selector部署或indexed12 Provider新源，也没有确认某个已安装环境可运行它们。今后独立通过的几何/合成传输控制同样不能自动补这些边界。

## 6. 一次小型控制方案

ONE_SHOT_CONTROL_PLAN_V1_ZH.md列出固定40个顶层调用：12量化literal、4packing、3权重身份、7call preparation、14合成结果验收；仅一次有效实际geometry packing。合成transport不import Hepta、不运行ELF，所有伪记录明确TEST_ONLY。普通runner/模型组合须另行准入。

方案是待编写并经Root阅读的harness合同，当前没有任何控制通过结果。固定源可继续进入该步骤；不得把本次静态通过写成packing/HIA/model已成功。原Native176同进程通过与历史跨环境失败、旧Variable24有限资格均保持原状态。

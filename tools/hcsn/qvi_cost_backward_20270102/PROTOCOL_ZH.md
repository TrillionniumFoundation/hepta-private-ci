# QVI 49状态条件成本接口：R0 预声明协议

状态：首次格式化、编译、import或科学运行之前的作者稿。PRED R2 保持中止。当前仅保存源码、协议与来源。
唯一前向是 hepta-private-ci@33b3d2757b91f142b76acc3d07b2e3d780238778 的 codex-rs/hepta-neuron/src/hcsn_qvi.rs，blob2494aed61430e9b3b712dd669d8b1e8de253cc67，逐字保留。依据为已发布成本审阅blob08973b57db4d1d87261a27aa7b57799d72b8208c。
## 1. 合同

cost.rs是独立Rust/std研究接口，不改crate、分类特征、checkpoint、训练或owner。状态顺序A0..A39、Q0..Q7、E，共49项。原8-cell law_step接收8份相同单cell状态/速度，只读第0cell；冻结速度后其质量更新不跨cell。完整8-cell调用成本全部计量。
每步Kernel用49次原law_step基向量提取columns[source][destination]、lower及首次escape-entry marks，不复制rates/kill/B3公式。一般概率forward仍调原law_step。escape-entry使用原基列的线性扩展，避免escaped_after−escaped_before相消。
running_present是源时刻的一步运行费现值；lower_hit_end、escape_entry_end在步末支付。terminal必须给全部49项；beta每步固定，0<beta<=1。running/terminal可有号但必须有限。等待源与hit费独立明示，不从旧Risk反推或重复收取。
路径0..256步，0步是纯terminal；概率严格非负，质量误差<=原1e−9；矩阵非负、列和误差<=1e−12；无裁剪/重归一化。非有限/溢出拒绝。
只准FrozenPath；FeedbackBellman、ParameterGradient在任何law调用前拒绝。scope固定conditional-frozen-single-cell-path-cost。冻结记录不认证来源，不保证改变law后还有效，不是参数梯度/全反馈Bellman。
## 2. 冻结面板

7个一步矩阵(b,v)依次为center=(-1/4,0)、speed_plus=(-2/5,3/5)、speed_minus=(-3/50,-3/5)、lower=(-9/20,0)、upper=(-1/20,0)、b3_knot=(-9/40,0)、new_frame=(-23/100,2/5)。
逐矩阵覆盖全部49个原前向基向量及49个terminal基向量，保存7×49×49=16807个概率项与marks，零概率保留。稠密交错符号payoff配一般混合概率另检对偶。
混合初态在(A0,A39,Q0,Q7,E)上的质量为(1/8,1/8,1/4,1/4,1/4)。成本案例如下。
| 名称 | b0 / 初态 | 速度与步数 | beta |
| --- | --- | --- | ---: |
| a0_short | -1/4 / A0 | 0，4步 | 3/4 |
| q0_short | -1/4 / Q0 | 0，4步 | 3/4 |
| mixed_short | -1/4 / 混合 | 0，4步 | 3/4 |
| moving_mix | -1/4 / 混合 | (1/5,-1/5,2/5,-2/5)重复2次 | 3/4 |
| hit_release | -1/20 / A0 | 0，13步 | 3/4 |
| long80 | -1/20 / A0 | 0，80步 | 1 |
| terminal_only | -1/4 / 混合 | 0步 | 1 |

n从0起，c_n(i)=((i mod7)−3)(n+1)/64，hit fee=(n+2)/8，escape fee=−(n+1)/16，g(i)=((3i mod11)−5)/16。每例保存完整49项u0与final mass、两种成本求和、hit/escape总量。
reference.py只用stdlib Fraction按名义实数常数独立构造矩阵，不import候选。三个4步例各逐路径精确枚举、每例最多20000节点，与独立前向/反向成本精确相等。a0_short另将事件费故意提早一步，必须得到严格更高值，检出支付时钟差。
Q0：b=−1/4,v=0，一步，terminal取原phase_observations全部49项Risk，beta=exp(−R*DT)，其它费用0。保留年龄旧值、配对值与严格正残差；独立Decimal120按原公式核对。
escape：A39单位质量，一步，terminal仅E=1、beta=1；与名义5/16及同源backward对照。它不证明连续域Call误差。
FIFO：正概率支持枚举须得Q7起最早repeat=12步、A0首次=1、原reset首次=4、80步最大可达count=7；Fraction独立核对。有限面板不替代任意合法反馈路径的静态证明。
拒绝门：反馈Bellman、参数梯度、超长路径、费用长度错、beta=0、非有限terminal/fee、负质量、非单位质量、速度越界及边界越界；scope拒绝不增加原law计数。
## 3. 舍入界与限制

同一基向量重复调用检查值相等，不声称一般浮点law有位级线性。一般对偶/成本/独立参考门统一为|a−b|<=2e−12(1+|a|+|b|)，两数须有限；Q0符号与FIFO整数另设门。
Fraction使用名义有理数常数；Rust使用原binary64常数/运算。上述有限门包含常数表示、boundary累计、B3及成本舍入差，Fraction不是原IEEE程序的位级参考。
固定已保存binary64系数T后，可用epsilon=2^−53、gamma128=128epsilon/(1−128epsilon)作保守局部算术预算：forward L1项为gamma128||T||1||p||1；backward残差项为gamma128[||c||inf+beta(||T||1||u_next||inf+||lower||inf|K_hit|+||escape||inf|K_E|)]，另加有限操作的最小subnormal绝对项。128覆盖49项点积及费用组合的最大运算链。
该预算假设固定系数、正常IEEE有限运算与无溢出，不覆盖系数相对连续模型的偏差，不认证exp的全域正确舍入，不是outward区间。有限时域残差按sum beta^n||r_n||inf传播；没有未执行的已测误差。
escape只可乘已声明有界continuation；无限域Call还需尾矩/出口续值界。没有非线性logits误差、训练收益、控制最优性、自然law校准、HIA或手机整图声明。
## 4. 计量与执行门

计划734个native检查、1090个独立参考检查；仅是预定覆盖，不是已通过。计划law尝试6493、成功6491、完整cell更新51928，另49次phase_observations；运行真实计数必须核对。123个条件矩阵各付49次law，另464个实际前向也全部付费。
保留49N提取+N前向成本；编译、native、Fraction/Decimal、序列化、artifact与准备分别记录wall/CPU/RSS和总费用。不宣称更快。预估科学<30秒不是实测。
先核实际Python/rustc/rustfmt/just版本。仓库pin是1.96.0（rust-toolchain blob917d2492264a35bc9c0feaef41878d8825870866）；不改pin，不把别的工具链标1.96。独立tools若用其它已审核编译器，单列真实版本及资格范围。
按原AGENTS与真实just fmt流程先完成新源格式，分别保存作者/格式后身份；原QVI逐字不变。格式后科学输入必须重新冻结；不边跑边改，不直接cargo test。当前本地无rustfmt/just，格式门未完成。
随后由审核后的独立Colab任务以edition2024编译qualification.rs（std-only），执行一次到全新native目录，再运行reference.py。科学子进程实际设置CPU120s、AS512MiB、wall120s；编译资源另行预检记录，不只写JSON限额。
归档原stdout/stderr、退出码/timeout/signal、source before/after、compiler/executable身份与完整结果为单ZIP。失败保留partial；源码、门槛或工具链改变另立后继身份，禁止覆盖R0。
Colab不可用则记录真实阻塞，不把readiness/本地CPU称Colab；不占用他人runtime；终态后回收全部原件并释放本任务。本阶段没有分配runtime、格式/编译、import参考、测试或科学执行。

# 已保存真实 N2 上的 Walsh 初值场与完整递归 NDU：首个集成合同

## 1. 实际范围

本片连接已经分别通过资格的792参数Walsh初值算子、原825327参数自然400图、原生加权有限律回归与原C0 cubic隐式步骤。原400状态是8×(1边界+40active+8age+1escape)，不是400神经元。输入是已完成C0首轮保留的同两行训练输入，不运行基础编码器，不读取新目标或eval。kernel参数保持原字；其概率仍随可见状态变化，反向链保留这条导数。

本片的5棵树均有21节点、20条16tick边。它不是dense初值的线性critic资格，也不重放Walsh局部22中心/4单侧/5秩门或旧原生25/10测试。恰有一次全树递归NDU反传；中心差分使用原h=2^-13及h/2共同方向。

新20参数块共826119词：原17块825327词，加gain392、bias392、mix8。gain/bias/mix只从已成功Walsh NPZ的fwd_002_input_gain/bias/mix读取，绝不重抽样。每cell mix严格位于(0,1)，本次不新增端点数值测试。

## 2. 连续终端函数，完整非线性递归目标

记新Walsh基点树软输出为o⁰_{s,i,m}。采用已经保存的原硬评分G_saved，仅定义这个资格问题的锚：
G_{s,i}(theta)=G_saved_{s,i}+sum_m <C_{s,i,m},o_{s,i,m}(theta)-o⁰_{s,i,m}>。
每个叶/行的四个系数块合计L1范数1/64，按原固定pattern构造一次。它是明确的新连续边界函数，不声称等于新初值树的硬codec质量或硬评分导数。原42 G/M字读取、保存与解码均计入；M是另一个固定独立输入，并不被伪装成由这个G重新生成的moment。

节点emit值为G-9P。每个refine动作由真实新状态的原固定系数映射psi、真实可见kernel概率、两个后继值调用原生population回归，得到nu、Z；随后进入原cubic/tanh² C0，再在其合同规定位置扣18P。动作和context均使用原eta4的entropic聚合。原生worker只复用已成功执行的同SHA单链接二进制，所有100次新LINEARIZE、20次新VJP和HELLO/QUIT共122命令实际记录；不重编译、不重跑旧测试。

因此验证目标不是一个线性critic：连续叶条只是边界定义，内部含原非线性C0、状态依赖固定psi、动作风险倾斜、物理law概率链和context风险倾斜。外部CE分支仅作为独立保存moment的数值诊断，不认证新硬CE或修复CE restoration。

## 3. 单次初值反向的推导

每cell、每行令lambda为混合坐标，r0为原body/encoded/adapter得到的raw边界，u=A z为固定Walsh投影；h=gain_boundary*u_boundary+bias_boundary，48个自由logits同式，第49logit固定0。
r=(1-lambda)r0+lambda*h，b=LOW+SPAN*sigmoid(r)。
q0=(B3Deposit(b),0age,0escape)，P=softmax(v_free,0)，q=(1-lambda)q0+lambda P。

先从各节点汇集head、actor、kernel以及C0 local state seeds；再按逆深度完成20条物理边。此后根carry是整个递归目标对初始四数组的总cotangent。恰在此处调用一次Walsh pullback，不能再调用原initial_pullback并重复加入adapter条。

对该总carry：
beta=bar_b+(1-lambda)<bar_q_active,D'(b)>，
bar_r=SPAN*sigmoid'(r)*beta，
bar_h=lambda*bar_r，bar_r0=(1-lambda)*bar_r，
bar_v=lambda*P*(bar_q-<bar_q,P>)，只保留前48个自由logit条，
bar_lambda=<bar_q,P-q0>+(h-r0)*bar_r。
参数lambda共享同cell两行，故仅沿batch求和。最后一项是边界移动贡献，不能省略。

gain/bias条由latent_bar和u得出；直接z条为Aᵀ(gain*latent_bar)。原r0支路产生body末8、adapter及encoded条。所有物理held输入、actor/kernel输入条先合到encoded bar，再加上述初值encoded条，一次调用原input.pullback。最终embedding/missing bar分别是该input桥返回加Walsh直接条，恰一次。源码记录两个实际返回并逐字核对相加结果。missing保持原离散mask，不作伪连续全树FD；返回的missing bar仅是声明连续输入扩展的局部cotangent。

lambda=0的固定legacy分支与可训练单侧导数合同仍继承原已通过算子；本片仅在保存的内部lambda值接全树，不能据此扩大端点或全域rank声明。实际两行是否满足rank392不在本次矩阵中重新检查。

## 4. 显式额外前置费

旧work()仍拒绝新初值部署tariff。新reference_path_units只给出资格数学式中的旧15/16/34/52分解，绝不代表新初始化免费。
本次固定额外费c=(1,2)/2000是数值资格输入，不是硬件标定。原初始化7、emit9、refine18及setup/copy位置保持；c_i只在每行根值再扣一次，然后做context CE。独立M诊断也在每行path CE后扣c_i一次，保持同一根时点语义。

对raw候选context值v，J(v-c)-J(v)=-log(sum_i rho_i exp(eta c_i))/eta。
因此J(v)-max c<=J(v-c)<=J(v)-min c。导数用已扣费的候选context tilt；root fee bar为其负值。固定资格费对参数导数为0，不能因此在评分里删除。一般C0不现金可加；没有把内部费用搬到根或重用旧树局部优势。

## 5. 唯一新矩阵与解释边界

五树：新base一次，加共同20块/embedding方向在±h、±h/2四次。原17块在原盒内，新增gain/bias/mix按各自盒屏蔽无双侧余量坐标；每块方向规范化。embedding方向在保存的四个球面切向，有限扰动保留原数值准入。所有请求/返回及方向先完整保留，再判FD。

一次完整VJP包含20条物理反传、21个head及readout反传、10个kernel反传、10个C0 batch reverse、一次Walsh初始化、一次旧input桥。原生base20个scalar primal和20个reverse产生280个保存词Fraction比较；它们是本次新状态/新law的独立代数核对，不调用旧测试或第二个solver。整体精度仍是原2e-12精确参考及1e-8+2e-5*max(|FD|,|VJP|)中心差分门。

这验证固定平滑扩展的局部链式法则，不证明全网最优、实际硬质量提高、全树成本校准、自然泛化或生产采用。DENY_ALL保留；原default/external CE consumer、旧源、旧失败原件及Git refs均不改变。


## 6. 记录口径

固定39种命名角色共2267次实际函数调用；每次请求、尝试、返回与保全逐角色核同。serial只作唯一标签，不能当调用次数。native协议另计122命令。重复的身份验证、数组复制、哈希和记录开销包含在实际CPU/wall/字节预算中，不冒称2267是机器指令总数。


## 7. 根费用检查的独立入口

冻结前主审指出，给已扣费的context值反加一次fee再核min/max，不能识别重复扣费。原草稿保留。本版直接从保存的obj.values[()]逐行扣原base_init/setup/copy与声明fee，独立重算净context、根CE和tilt；固定M支路从保存log path mass与M重建完整条件矩，只扣新增fee一次。另检查extra_initial cotangent逐字等于负的实际递归根tilt。该检查复用已返回词，不调用额外C0或新树，原矩阵与容差不变。


## 8. v2保存成员选择修复

v1首跑在输入恢复阶段失败，未执行任何树或C0。原局部资格先执行legacy_exact冷态，因此fwd_001的mix是八个+0；第二次fwd_002才是原trainable基点。v2仅改为读取同一完整SHA绑定NPZ的fwd_002_input_gain/bias/mix。正常只读原件证明两次gain/bias完全相同，第二次mix为原linspace(.15,.7,8)保存F64词。严格内点门保持，未改值、重抽样、挑后续FD输出或放宽检查。原失败与只读证据详见INPUT_SELECTION_REPAIR_V2.json。

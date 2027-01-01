# H36 权重终值族：纯整数实现与条件正确性 V1

状态：SOURCE_ONLY。作者只做文本、Git、JSON和字节身份工作；0 AST、导入、fixture、参考、模型、测试、provider或refs。
本实现落实已接受设计 af014dc7de1dad3f44fac1ae1fc6a2bec664d321 / ROOT532a6cd97c61f5f98558bf67e9ccbc6c89c46243。
原source129 f81fa6baca4288e7707be115bb09089b935d0cda的完整129件逐字作为basis；source96、历史实际、控制器和owner不修改。
新命名空间h36_weight_terminal_v1只有记录算术、全图点包络、有限覆盖状态；没有真实银行构建器、controller替身、dispatch或执行器。

## 1. 真实语义边界

输入是调用方提供的1..4份完整原QualityEvidence bytes，不接受外部Gram、scalar loss代替向量或caller给的point值。
read_evidence按原schema重验F32、两个模态全部元素、原loss和票据形状；该原函数也不能证明外部素材来源真实性。
所有分量必须保存完全相同的I/S目标原字、target tree digest及valid_count，且resource/request-support声明一致；模型参数可不同，原scope完整保留。
PROVIDED_RECORDS_UNAUTHENTICATED和SYNTHETIC_ORDINARY均不是owner许可；后者只标记预声明算术单元样本。
binding的source generation、task、owner、预算、目标、law、base graph摘要是完整外部声明，不是本包已读取核对的运行文件或真实前沿。
fee_clock摘要与实际导入的原整数报价、固定P256字、completion/cleanup、完整物理轴定义比较；prepared另保存实际生成的完整topology。
真实多输出银行、所有模型调用费用的物理可实现性、目标可见性、版本化owner准入仍缺失，返回保持None/DENY_ALL。
私有构造器只防止误接线；Python对象/摘要不是权限凭证。本包没有接纳PreparedFamily后运行旧owner的路径。
依赖常量和caller Work要求同一隔离线程内正常使用，不宣称防止调用方修改Python私有对象或模块常量的安全边界。

## 2. 同一目标的完整原字计算

F32按2^149精确整数缩放。图像输出/目标属于[0,1]，语音属于[-1,1]，语音目标严格小于1。
图像784元素全部有效；语音有效前缀n属于1..4096，但4096个元素都必须通过域门。
定义A^m_ij=Σ_valid(x_i-y)(x_j-y)，D_I=784*2^298、D_S=4n*2^298。
逐元素计算上三角并镜像，保留有号交叉项；不能从各分量scalar loss推断这些交叉项。
对完整闭simplex权重w_i=W_i/Q，有loss_m(w)=Σ_ij W_iW_j A^m_ij/(Q²D_m)。
Gram来自实际提供原向量，故两种loss均在[0,1]；反相关组合可有内部最优，paid零权重坐标不删除。
原固定偏好为0.3和0.4，不能在本包优化偏好；T=10^10。
每节点完整raw终值为原completion/cleanup终值减已完成I/S的质量扣项，text/video不新增内容质量。
四个完成掩码先以共同分母Q²D_I D_S汇总3*10^9和4*10^9两项，再一次ceil扣分。
因此tick=floor(T*raw)，不是分别ceil各模态后相加。原base terminal已是整数tick，不再次舍入。
每模态缺失与完成后的最大扣项相同，完整raw/tick都在[-4,0]；更紧raw界[-1.8005,0]沿已审设计成立，源码仍逐节点实际检查。

## 3. 新版本图和完整点政策

新topology从原四轴枚举2673个候选，筛sum<=36得到2478节点、7844服务边、2415非末TAIL。
服务只用原ndu_legal_actions，保持FULL_PHYSICAL_COST、操作额度、动作顺序及每服务一真实槽。
holding drop用原P256精确rho作ceil，等于原Fraction.from_float(PROFILE[rho])；再加已检查的原HOLDING_MARGIN_TICKS。
dispatch与margin直接取被绑定的原常量，check_profile同时核completion、cleanup及固定原字。
所有费用先检查非负和fee<=1/32，再检查完整P256区间；WAIT每一真实槽收费，cleanup/close只在完整终值中一次。
新图只复用旧Node数据类型和数值内核，不调用旧codec/owner verify替新目标认证。

每点调用原numeric.sweep；原full inverse、树solve、sqrt、log、cosh、模型、native均不调用。
令a_minus=1+rho-lambda、a_plus=1+rho；u<=0时a_plus*u<=h(u)<=a_minus*u，所以g(b)在[b/a_minus,b/a_plus]。
负值方向和全部端点沿原P256向外计算；fee<=1/32<4(rho-lambda)保持递推闭盒，父/子端点均交[-4,0]。
每个节点lower来自同一个选中动作及已保存的完整孩子lower政策；upper取全部合法动作上端最大值。
共享孩子在同一点只有一个已保存政策版本，不能把不同point的值与政策拼接。
policy.version只作为纯数据编码器，scope为本次terminal原件摘要，旧policy数值不当作新值。

全部节点与service/TAIL的fee、raw lower/raw upper/value区间、child version及政策原字完整保留。
未TAIL时当前slot=sum(progress)；已TAIL可slot>sum(progress)，当前值单独调用tail(node,actual_slot)并保存独立current policy原字。
complete_policy列出全进度图政策；已TAIL时当前续行以current_policy_raw和current_path强制WAIT版本为准，不取同progress自由动作代替。
当前路径恰含36-slot个真实槽。该完整数学政策不证明真实owner可行性或额外银行费用已支付。

## 4. 一次floor的唯一修正

C=1/(1+rho-lambda)，n为同一当前slot剩余真实槽数。原βM<1保证坐标单调，固定费用下备份对值是C-Lipschitz。
每条完整政策满足J_tick<=J_raw<=J_tick+C^n/T，对同一固定成功政策集合取max仍成立。
tick lower对应本点完整政策，也是raw可行lower；tick upper是同点全政策upper。
原table.minus[n].power.hi/S给C^n向上界，不接受caller提供的收缩常数。
任一paid-face单元B、代表w_B及L1半径r满足：
V_raw(w)<=u_tick(w_B)+C^n/T+C^n*(7/10)*r。
图像混合输出差<=||Δw||1/2，平方差<=2倍输出差；语音归一平方损失除以4，输出差<=||Δw||1且导数绝对值<=1。
所以两种loss各为1-Lipschitz，固定0.3/0.4给7/10。同一模型费用不随w变化；不同目标/预算/银行必须另建问题。
一次floor修正已含raw与tick差异，不再加第二份误差，也不宣称tick函数Lipschitz。

## 5. 覆盖、空域和失败不变量

初始closed box与非空epsilon-simplex交覆盖完整paid face；unpaid坐标0，paid零权重不删除。
每个cell保存upper，未处理upper=0；lower只能来自本次内部返回的同一w和完整政策。
sample_cell先验代表在cell和完整simplex内，再调用evaluate_point；不接收caller数值缓存。
半径为各坐标到两个box端点距离最大值之和，可取min(2,r)，因为所有比较点属于同一simplex。
修正直接ceil(P_hi*(7*T*r_num+10*r_den)/(10*T*r_den))，与该cell旧upper取min。

闭box与simplex相交当且仅当Σlo<=1<=Σhi：必要性由逐坐标上下界，充分性从lo开始连续分配至hi，达到总质量1。
split对两个子box都精确计算两端总和；违反时保存方向与规范有理数，状态为empty，不允许sample。
只有该精确证据成立的empty可从global upper排除；其完整bounds、继承upper及证据仍在原件中，不能启发式删除。
非空parent的两个闭child联合仍覆盖parent，至少一个child非空。先构造并保留孩子，完成新状态记录及末check后才替换当前头。
所有非空未处理、未采样、已剪枝cell的upper继续参加global max；prune仅在upper<=现有lower时改标签。
在同一问题版本上lower不降、global upper不增；gap反序直接拒绝，不能clip至0。
这是对ROOT preview所指出空box卡upper问题的执行前修订；旧1f64112e…preview保持原字。

Journal.cover_head只是当前进程版本检查，不是跨进程持久化防回滚；旧状态拒绝用作新更新的当前头。
晚失败可能已生成完整新点/children/JSON，但cover头仍为旧已提交版本；trace保留local return及首个原异常/traceback。
PointEvidence的Work snapshot可能在末check前；失败以trace和同一原Work的expired/primary为准，不回写旧原字。
没有退款、自动重试、替代owner或新的执行许可。

## 6. 实现边界

WORK_BITS_AND_RETENTION逐源码给prepare<=11,270,116、point<=29,673,308的逻辑预留界。
最多4次point attempt、32个terminal cells、31次split、64次cover更新，含失败；不是保证它们均能在原100M/300秒内返回。
预算/期限先到不抹掉旧cover、完成原字或未处理upper。固定Work三元组防止同对象跨调用改limit/deadline/started。
数值日志最多82件、64,503,808B；它不是实际owner的存储额度，也不覆盖任意异常文字或整个Python heap。
新source generation由冻结清单给出，绑定中的source_generation仍是外部声明，运行文件验证由未来Runtime另行绑定。
共享逆表仅列已审数学/未实现引用；首版仿射包络不借未运行表缩小误差。
普通源码只有synthetic向量/整数锚与有限失败边界，不产生生产银行、替身controller或新自然模型评测。

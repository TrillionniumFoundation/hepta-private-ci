# 自然四产物接入400-state的新接口说明（未实现、未执行）

## 1. 为什么不能只换一个reader

本设计依赖固定4d54源码的真实4×768特征、旧16-input自然head和原400-state QVI。新模块应在独立profile中实现；当前full_graph885候选不调用这些自然层。不能把847、885、head8或22-block自然权重互相别名，也不能把合成FrozenAffineLawMap当自然目标后验。

第一片冻结foundation encoder，只训练小stem/fusion、QVI body/initial adapter/driver、actor及自然heads。反传到embedding不是foundation encoder finetuning。若后续要更新foundation，必须另提供可运行的原processor、权重、激活和反向资源合同。

## 2. 最小新层和可检验VJP

输入观察对象仅含四份损坏payload、由输入规则得出的mask、四组768维特征及其来源/模型/输入摘要。target不在该对象中。

令 e_m=tanh(W_m z_m+b_m)，每模态4维，拼接成e∈R16。沿旧自然stem形状初始化W_m/b_m，但保留新参数身份。令c∈R4为从输入mask得到的缺失比例，x=tanh(F[e,c]+f)∈R5；F为5×20、f为5，共105个新系数。全链须保存raw，使用稳定tanh导数；禁止把“固定encoder特征”误写成小stem也固定。

初态严格调用旧q.initial_state(body76,x,adapter8×6)。Continue沿原完整状态执行16个tick，held input为x+有界driver。每个child四数组cotangent先相加回parent，再沿所有20段q.pullback，最后仅一次initial_pullback；不能每段重新初始化。

head读出改为可明确反向的16维：
- 前8维 r_i=2(b_i-LOW)/SPAN-1；
- 后8维 s_i=2m_i-1，
  m_i=Σ_j[(j+1/2)/40] active_ij + Σ_k[(k+1/2)/8] age_ik + escape_i。

非负质量且每cell总质量1给出m_i∈[0,1]。对读出cotangent(a_i,c_i)，边界条为2a_i/SPAN，active条为2c_i(j+1/2)/40，age条为2c_i(k+1/2)/8，escape条为2c_i。该16维投影不宣称可逆或覆盖400个自由读出方向；优点是旧head输入宽度不变，且active/age/escape确实参与输出和初态梯度。

四head沿旧shape W_m∈R^(D_m×16), b_m∈R^D_m，D=(16448,3072,16000,12288)。其VJP为外积及W转置乘bar，回传到上述四数组。初始化可把原F32词精确提升为F64，但新整体图、dtype及字摘要不同，不能叫作旧模型逐字恢复。小stem、fusion、body76、adapter48、driver10、actor48和heads总计825327个F64标量；旧自然未使用flow/policy等块不应暗中算入可训练量。

## 3. 两个评分图必须分别命名

实际路径：原memory composition只替换缺失区域，使用原UTF-8/PNG/WAV/AVI编码解码和原精确quality。每个终止叶交付四份合法payload，可见区字节/PCM整数逐字保留。actor与QVI均不接收target。

代理路径：沿旧memory_soft约定，用可微ASCII期望和连续数值作为terminal；真实target仅在offline scorer。文字代理不是实际edit distance，量化codec不是可微图；min四模态quality在tie处没有唯一经典导数，资格须声明使用的分段/次梯度和非tie差分范围。不得使用soft反向后宣称它是actual codec的完整梯度。

第一片在终止叶才产出四payload；中途不以实际生成音频/视频作为新观测。内部创新是声明计算随机性，不是关于隐藏target的查询信息。若未来加入真实输出反馈或外部观测K，需新的可见性、cost、actual/soft双图和Bayes合同，不能沿用此片的资格。

递归结构可复用h1偏好和actor/innovation的状态导数，但terminal从旧42头变成四模态G=sum(q)/8+min(q)/2；新actual NDU由完整实际叶值备份，新soft NDU仅提供提案梯度。外部actual CE按真实路径π×K及全部费用积分。NDU credit不可替代该物理概率，接受门不能用soft CE冒充actual CE。

## 4. 新tariff和公平对照

为了让前瞻实验可审，本规格先固定一个抽象操作账本，不能解读为硬件公平结论：
- 从原始四payload启动时：四个foundation encoder调用4、small adapter/fusion1、initial state1、最终readout1、四head4、四codec4，静态总15单位。
- 动态入口额外actor1；每次Continue再付kernel1、16 ticks、后继actor1，共18。因此dynamic叶总16+18d，d=0,1,2，上限52。
- 每单位price=1/2000。另沿原memory规则加setup1/1024和可见copy样本数/2^24。
- copy-only没有encoder/head/QVI；沿现有真实copy合同付setup、原STOP1/256和原观察字节数/2^24，必须实际交付四payload。
- 评分与全部优化候选的计算单列，不能只按一条部署路径收费。若共享缓存E64，encoder生成成本只实际计一次并摊明来源；冷启动部署仍按四次encoder计价，不伪称免费。

新15/16/34/52不是旧3/4/22/40、19/20/37或旧natural reserve1/8的重解释。所有模型必须在同一新合同重新评分，旧CE只作开发背景。真实processor/encoder、host时间、RSS、bytes、codec时间、优化/拒绝成本另外记录。

static comparator与dynamic从同一新初值复制共同可训练块，独立更新；static没有actor/driver作用，须明示有效参数维数与实际计算不同，不能只称“数组一样大所以容量完全匹配”。固定copy锚始终不更新。任何架构优势结论还需预声明的有效容量/计算匹配分析；首次16组实验只报告具体有限模型的表现。

## 5. 执行前必须新增的源

natural400_input.py：验证输入/embedding来源、纯观察mask、train-only归一化；返回e、x及输入tape。
natural400_readout.py：上面16读出的forward/pullback，全部四数组。
natural400_terminal.py：分别命名actual+soft；真实codecs复用旧字节，target只有scorer可见。
natural400_core.py：真实QVI full-state树、actor、内部可见创新，无target入口。
natural400_adjoint.py：h1/actor/kernel/terminal完整soft链→20carry→唯一initial→x→fusion/stem；固定foundation无伪梯度。
natural400_study.py：一轮完整提案、固定copy/静态对照、actual CE门和NDU选择、完整候选和失败保存。
natural400_data.py：新来源组/旧曝光排除、角色分离、selection封存先于heldout输入。

每个文件应有独立source identity。需要qualify input-only mask、可见字节不变、target扰动不改变生成树、固定head复制、输入/质量矩/full carry方向差分、actor/kernel score遗漏、actual/soft差、全部21路径概率与新费用、静态不调用actor/kernel、以及一次返回保全故障。这里列的是待做工作，当前没有这些实现或数值资格。

资源门不得把6.6MB新F64权重藏入code、拆掉必要原件，或把旧private8MiB输入上限忽略。若每candidate/context分片，完整gradient和pooled-risk归约必须精确绑定同参数、同来源与全部上下文，不能各context分别选择不同模型。实际文件大小、完整归档上限、单文件4MiB限制与时间预算须在执行前由元数据/合成资格核实；当前不声明可塞入某个600秒profile。

## 6. 首轮统计门已经固定

每源组以完整条件路径律得到 M=E[exp(-4R)|观察]，D=M_selected-M_copy。若16个source groups确为从事先声明population独立抽样，选择先于任何测试输入，则以 a=exp(-4)、b=exp(4*(52/2000+1/1024+131072/2^24))，单侧95%界为 mean(D)+(b-a)sqrt(2 log(20)/16)。只在该上界不正且数值误差已外包时可作所声明的CE不降陈述。其余8候选均描述性报告，不能再选一个来套同一界。来源组仅不同但非独立抽样时，本门没有总体含义，只报告新来源有限结果。这个n=16的界可能完全无信息；不得因此扩样或改门。

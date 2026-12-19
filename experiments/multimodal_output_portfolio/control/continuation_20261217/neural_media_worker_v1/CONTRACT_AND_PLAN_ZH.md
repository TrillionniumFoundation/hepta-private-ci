# 自然配对媒体的小型神经生成与有限根 CE：静态实现合同

状态：SOURCE_CANDIDATE_ONLY。四个新 Python 源只写入、文本审读和身份核验；未 AST、import、Torch、forward、反向、codec、区间核或候选执行。
独立阶段，不改首十二次 encoder worker、旧 tiny、原 teacher、生产 Rust 或原严格区间源码。
依据：设计 bbdca2aee9000bda89f6cbca948b7da17751f135；自然清单 da04c042773e088f0e6a4d17b158d497e5c135c6。

## 1. 真实对象与未闭合前提

固定16个participant隔离packet；原video/audio/PTS、许可/MD5/SHA和派生目标由ROOT的独立准备阶段核定。
本worker不下载视频、不调用大encoder、不加载pretrained decoder、不把metadata当原视频已存在的证明。
需要64次新自然输入encoder forward的实际bank；旧12个synthetic向量不能替代。
只接受owner事前冻结的BANK_MANIFEST.json SHA；身份链接本身不证明encoder或自然来源事实。当前没有伪造bank、目标或首跑输出。

## 2. 参数、公共信息与实际媒体

冻结foundation encoder。训练827187个CPU F32小网络参数：adapter 16×772+16；flow 32×44+32和16×32+16；policy 5×22+5；四heads 47808×17=812736。
4×768按mask做masked mean再拼mask，adapter+tanh得h0∈R16。这一压缩没有信息充分性保证；本cohort全四路present。
refine私有head输入为tanh(h+σd)，σ=±1各半，d_i=(2i−15)/240；基线head直接用h。
text64×257 logits，RGB3072，PCM16000，video12288均由权重真实计算；不检索模板、不复制clean target。
公共更新只读旧h、action、实际bytes解码后的15块均值+valid位、预算、mask；私有σ不直接写回actor。
build_tree不接target/packet ID/evaluator。目标只进入训练proposal loss及完整公共树生成后的evaluate_tree。
相同完整public_key（h0原F32字、mask、实际action/bytes）必须得到相同h/p/counts；源码检查，oracle按同键合并。
记录path中的σ仅供积分/审计，不是actor输入。禁止通过私有packet ID分开本应相同的菜单。

text argmax，EOS256截断；无EOS生成64bytes判无效；长度≤63且严格UTF8有效，空文本按实际edit distance评分。
PNG是32×32 RGB8/filter0/CRC/有界zlib；WAV是1秒16kHz monoPCM16；AVI是4帧32×32 rawDIB、4fps和完整headers/movi/idx1。
writer只序列化实际represented head；decoder从真实返回bytes读取整数，不按latent/template比较。每payload≤32768B。
无效text保留正概率并给q=0；结构损坏/非法数值fail closed，不丢分支。无通用codec或自然语义质量保证。
text q=1−byte编辑距离/max(1,两长度)；RGB/video q=1−Σ误差²/(D·255²)，PCM用D·65535²。
Q=Σq_m/8+min(q_m)/2∈[0,1]，精确有理。scorer固定。
费用f(d)=(8+5d+1+1{d<2})/64，d=0/1/2分别10/64、15/64、19/64。
8是共同结构基线；每refine4+policy1，completion reserve1，STOP末次policy1；两refine后forced finish不再policy。
结构价格未校准CPU/energy，不能改名为完整物理成本；实际CPU/RSS/wall另记。R=Q−f∈[−1,1]，η=1，不是任意g_y/g_z driver。

## 3. 有限law与严格接受

F32 softmax逐字转Fraction并精确归一化；五动作各给1，余11按largest remainder、固定index tie，k正整数合16。
这是新dyadic class，不等于连续softmax或旧85参数类。所有五动作合法，最多两refine。
每context73叶/9policy/76head+decode；分母1024的count为rootSTOP64k、一refine后STOP2kl、两refinekl，和必须1024。
八context等权合584atom/N8192；这是完整解析模型law，不是8192个IID样本。
R最近Q32（ties-to-even）误差≤2^-33；原e51a06cf2e183f5648374ed8bf4cd5bbfbe1ca40全字节复用。
仅CE_new.lower−CE_old.upper>2^-32才提交，覆盖两端未量化误差；故gated提交严格改善同训练集的实际序列化有限目标。
原core的production_adopted/candidate_accepted=false、population_error_bound=None原样保留；外层decision只是实验局部参数提交。

## 4. Proposal与预冻结对照

初始化仅显式CPU Generator seed3126701，保存前后state原字；之后无数据/动作抽样RNG。
非policy权重0.02randn、bias0、EOS bias0.5，policy权重0、flow观察列21:37为0。全部初始权重原字保留。
四arm各固定4轮：joint_gated、joint_ungated、static_gated、factorized_gated。没有调seed/追加proposal/提前停止。
四arm初始实际8context interval_input SHA必须相同。static同输入但输出feedback置0，仍用历史动作/预算；不是无信息常量。
完整soft-policy/σ树上autograd：joint surrogate exp(f−Q_tilde)，text q_tilde=1/(1+tokenCE)，其它为连续归一化MSE。
factorized仅proposal换四个exp(f−q_tilde)均值，最终相同joint score。不能冒称实际argmax/量化目标的无偏或straight-through梯度。
全参数global-L2梯度clip，step1/8、scale=step/max(1,norm)，参数clip[−4,4]；static观察列保持0。
每proposal先保存完整checkpoint再评分；hold也保留。ungated总提交但保留strict gate正负结果。
16proposal+初值17份F32LE：827187×4×17=56248716B。梯度仅逐blockhash和norm/scale，不保存完整梯度数组。
训练全部结束后才对8evaluation packets评价各arm初/末态，结果不回馈更新、seed或arm选择。
固定有限自然配对任务上的pairwise比较，不是8 held-out participants推出总体近优；低秩decoder负结果也保留。

## 5. 同生成checkpoint的反馈放松

final evaluation每arm另算固定encoder/adapter/flow/heads的公开history自由policy放松；没有额外模型forward或训练。
叶尺度exp(−1−R_Q32)，用原core.exp_negative的192bit定向界；相同公共history下按实际conditional context/σ概率平均。
五动作T16(q)=(Σq+11minq)/16是每动作至少1/16的精确节点最小partition；单调端点传播保有效区间。
h0/mask相同共用首菜单；第一actual action+payload相同共用第二菜单，不看私有context ID。
L为放松partition下界，U为同checkpoint候选上界；原log级数给log(U/L)上界，再加2^-32转未量化CE regret。
此处只放松policy。未证明共享neural weights可表达节点最优，未覆盖外层generator优化/总体/自然语义。
额外4次oracle的exp/log work与28次enclose另记，不能写0新增数值求值。

## 6. 待实际准备的输入合同

BANK_MANIFEST.json schema=epic16-neural-media-bank-v1、candidate_manifest_git=da04…、model_parameters_changed=false、packets恰16个，严格按源码CANDIDATES顺序。
每packet必须video_id/participant_id/split/mask=[1,1,1,1]；inputs和targets各四项、embedding一项、encoder_rows四项。
文件项严格{name:安全相对路径,bytes:整数,sha256:小写hex}。embedding=12288B，四路unit768 F32LE。
每encoder_rows含modality/input_sha256/unit_f32_sha256/forward_record_sha256；worker核modality、输入SHA及实际unit向量行字的SHA、有限数和point norm²误差≤1e−4，forward_record_sha256只核hex形状。
worker不读取原forward记录字节或认证其digest；不能凭caller字段或hash非零宣称owner真实encoder forward。ROOT须外部核完整forward原件、producer来源和终态。
targets由冻结同一秒window产生：text原narration、image中点、audio1秒16k、video四固定时间帧/4fps。
原text16句入源校验；输入必须符合固定破损：奇数codepoint置下划线但空白保留；image中心16×16灰128；audio中8000样本0；video中两帧灰128。
所有文件普通regular、无symlink、逐文件cap，总derived bank≤8MiB；前后hash检查。此非恶意并发下的原子文件系统快照。
目标/ID/split/raw video path不进入actor。干净target与损坏输入的派生意义、真实PTS和源覆盖仍属ROOT外部准备门。
输入manifest及所有原件尚未生成；当前不能填写假的bank SHA或安排无数据首跑。

## 7. 固定工作与另行资源准入

224 context树=32训练初值+128proposal训练+32evaluation初值+32evaluation末态；2016policy、17024head/byte decode、16352叶评分。
28 enclose×584atom/N8192，4固定generator oracle；16 surrogate graphs含其连续forward/backward，另计，不能将17024称全部神经调用上界。
没有完整轨迹采样。固定初始化RNG与外部encoder producer随机性分别记账。
建议新Linux CPU1、Torch2.14.1+cpu、num_threads=interop_threads=1、CPU480/481秒、whole600秒、1GiB cgroup/观察RSS；ROOT须另行实际准入。
worker合作式remaining≤576秒，不能保证硬超时/OOM或全阶段资源；父监督须保留失败并清理，不重放。
输出新cap96MiB：单checkpoint3308748B、tree128KiB、payload32KiB、final verification和manifest各256KiB并预留合512KiB。
17checkpoint约53.64MiB；224tree最多28MiB；128 representative payload≤4MiB；其余也受总cap，不保证未执行前必fit。
不是放宽旧2MiB/8MiB门。输入bank/source单列；OS/parent需要容纳单checkpoint而非沿旧小文件FSIZE。
保存全部proposal、count/fee/exactscore/hash树、strict原input/interval、commit/hold、输入/源前后identity与观察cost。
不保存16份gradient arrays或17024份prefix全部媒体；仅每final eval packet按最大count/固定序选一个terminal的四payload，共128件，不按quality挑。
哈希/聚合score不能独立重建或重评分遗漏prefix原bytes。后续接收器必须明示，不能冒称完整逐路径原件回收。
普通异常尝试保存完成前缀与小报告；OS强杀/磁盘/最后发布失败不保证最终JSON。父监督保留原件、日志和真实退出，不重试。
ROOT外层累计wall/CPU和实际清理需独立receipt；worker的reported_process_peak_rss不是模型独占内存。

## 8. 审查/实际门与非主张

源码只进行文本/hash/闭包检查，没有候选AST/import/codec/梯度/区间调用。性能、输出fit、训练改善仍未知。
独审重点：target不泄漏、真实bytes反馈、surrogate与actual law区分、整数count、原core复用、oracle公共history合并、participant隔离与proposal留存。
首次实际门须source+真实bank完整冻结后按单次固定schedule运行，任意失败保留，不扩预算或搜索参数。
独立收件器可以重核checkpoint身份及commit/hold状态链、完整整数树/原区间、已保存代表媒体和来源；仅gradient hash不能独立重算全梯度或参数更新，缺失prefix不能从hash补造。
不以cosine/unitnorm/shape称生成成果；不称全foundation训练、自然总体改善、一般NDU全局最优、部署通过或owner授权。


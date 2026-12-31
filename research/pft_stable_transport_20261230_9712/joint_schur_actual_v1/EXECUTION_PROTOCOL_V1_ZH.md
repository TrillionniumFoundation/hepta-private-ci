# 44 原约束加 32 个已曝光保持点：唯一精确 Schur 增量协议

## 状态与固定对象

本包仅准备源码；未 import、AST、运行资格、解码实际数据或求解。执行由根线程全文审阅后，按独立新任务一次准入。不得触碰历史 UNKNOWN、自动重试或隐式放宽门。

固定 d=128、k=3，编辑行 [0,2502,4797]。旧 K 顺序为保护32后教师12，旧目标 B=P K+[0,Dᵀ]，D保持原36个冻结 F64 hex代表的精确dyadic。旧最优绝对行 X*、Gram G和dual来自已接收的固定 witness。旧存储 Y不满足此严格等式，不能当可行预算。

新增 F来自同一父模型已经曝光失败的32条隐藏特征；新增目标 T=P F，精确保持父分数。这强于1/5000盒，但不是 fresh holdout或泛化测量。只输出精确有理候选：无F32 cast、权重安装、native margin、argmax、EOS或概率验收。

## 原件与字段

完整 AFFINE_RESULTS_ARCHIVE.zip只打开一次：2765970 B，SHA256 efad138bcaa85e86a703eaec5d858499de1b45a1a421741af83ee2e5f248f6aa。先验证完整SHA，再解析ZIP；同fd的dev/ino/size/mtime/ctime前后一致，不二次读归档。

固定17成员、ZIP_STORED、无加密/注释、regular元数据。只读取/解析三份JSON：ARTIFACT_MANIFEST.json；prepared/AFFINE_INPUT_V1.json，86463 B、1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316；actual/AFFINE_WITNESS.private.json，2562091 B、d58660df9544790958aafae744da78c4a8e205c7f91305646e53491696b1a51f。归档内代码不执行，旧summary/trace/NPZ不再次读取。

capsule42008原字节只base64解码一次：77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。六段raw/shape/dtype、生产NPZ/NPY、行SHA与call-ID绑定。新增 parent_new32_hidden：offset25624、16384 B、F32[32,128]、24f1ffcdce6daf99d3c94b57573291faffe6754e0b139f2f74e17e0838ed85a9、历史父call1..32。父行22528/1536，Y24064/1536，IDs25600/24。

合计只解码10496个有限F32、3个I64、36个冻结dyadic。F32位解码到2^-149整数单位，不先做浮点减法；±0数值同0，原SHA与负零词数仍保留。复现原canonical problem的 K/P/B/Y/dual:none、context与lineage；Y仅用于原问题身份，不决定新增目标或最优值。

G沿用已审原witness，不重新计算KᵀK。本次直接复核原dual→X*的384坐标stationarity、132原等式、原能量和dual G=q。原rank44来源与本次六次G消元结果分开记录。

## 算法与复用边界

另外读取、逐字节绑定三个已发布依赖 affine_contract.py、affine_linear.py、affine_actual_spec.py。不导入affine_lift.py，不调用旧audit_affine_lift。原solve_gram源不改：单次矩阵≤44、RHS≤6、每Work≤1500000、规范Fraction≤32768bit原样保留。

1. 四个物理坐标块 [0,32)、[32,64)、[64,96)、[96,128) 计算 E=KᵀF、Γ=FᵀF。先在2^-298单位累加精确整数，再转Fraction；PK/PF同样，无第三方矩阵库。
2. 同一G固定六批RHS数 [6,6,6,6,6,2] 调用原solve_gram求GA=E。每批独立trace，全部RHS残差由原函数检验。没有提高一次RHS cap或取用未暴露内部消元状态。
3. S=Γ−EᵀA，R=−qA。S只计算上三角后对称填充：G对称且GA=E全部精确验证，故EᵀA对称。PSD来自固定Gram几何，不能把对角非负门称完整PSD检验。
4. 第七次且最后一次原solve_gram，对32×32 S与3RHS求LS=R。秩与相容性由精确消元决定，不预报。
5. 相容：M=LAᵀ，共同dual为[ell_old−M,L]；U=(ell_old−M)Kᵀ+LFᵀ，X=P+U。输出并检查全部228条绝对等式；核Uold与V=U−Uold正交、附加半能量 ||V||²/2=tr(RLᵀ)/2、总能量分解及完整joint primal=dual。可行性加共同dual stationarity给此固定合同的唯一最小范数绝对候选。
6. 不相容：仅接受原solver已检的左零向量/非零RHS配对。再构造76维b=[−Aa;a]，直接检128条[K,F]b=0及[B,T]b非零。输出物理矛盾、实际rank，candidate/energy为null。若直接检验、bit/work/资源门失败，只记failed，不得写已证明不相容；不自动放宽到盒、换目标或再求候选。

物理块均在一个进程串行，不声称多节点速度或真实网络成本。共同L、M用于分块恢复；不能每owner独立Schur后相加。本实现不会额外计算或发布未受限大逆矩阵。

## 执行与费用合同

唯一命令形状：

    PYTHON -I -B -S run_schur_extension.py FIXED_ARCHIVE NEW_OUTPUT_DIR SELF_SHA256

Linux Python≥3.11，实际完整版本/flags记录；解释器、外层任务与正常执行入口由root另外冻结。源码不安装、不联网、不启动子进程。正常Colab优先；若只能采用root批准的新有限入口，不能冒称其成本与先前Colab同环境可比。

强制RLIMIT_CPU450/460秒、AS512MiB、FSIZE24MiB、NOFILE32、CORE0、单affinity、nice≥15、进程内alarm480秒。完整终态和wait4费用由外层观察；无终态/硬杀/输出失败保留partial/unknown，不改key或自动续跑。

七次solve attempt：相容时7次正常返回；不相容时6次正常返回和1次已检矛盾分支分列。新增跨批全局Work admission cap3000000只是更严格合计门；每原Work1500000不变。subclass只在start/finish累加计数，算术/solver规则不变。

raw输入规范分数2048bit；继承原输出按已观察5906bit另行导入，不能称其重新通过raw-input2048门。新派生Fraction返回≤32768bit，内部临时整数/约分不等于登记操作，不声称同样32768bit上限。source级合计Work上界2716015，详见另文；这不是执行速度承诺。

整数专用账本：276992乘法、284772加法，运算前准入、返回值≤565bit。此账本不计bit decode、shift、hash、JSON、整数解析或Python内部指令；它们的时间仍在完整进程费用内。相容与不相容均保留已尝试/返回/验证数量。

正常显式读：4源码各before/after共8次，加归档1次，共9次；显式返回字节总cap3500000。不是OS物理I/O或所有stdlib载入字节。JSON3、ZIP1、选成员3；NPZ/model/checkpoint/F32cast均0。普通异常保留phase、partial计数和受限错误码；不可取得结果时依外层终态，不伪造成功或零成本。

## 输出与接收

输出目录create-only，四件限额：INTENT.json32768B；SCHUR_WITNESS.private.json25165824B；SCHUR_TRACE.json1048576B；SCHUR_SUMMARY.json131072B。合计26378240B，另stdout/stderr各65536B外层收集预算，均低于32MiB。无压缩率假设，此目录不复制原件/源码。trace保留全部相容或不相容阶段；超过任何限额只能失败，不扩大。

Fraction用规范hex分子/正分母；G/E/Γ用公共2^-298分母的整数hex；A只保留规范有理矩阵摘要和六批求解残差记录。私有witness含完整精确候选/228残差；公开发布由root单独审定，不默认发布权重明细。

流式JSON有界写出，write返回字节即计；close失败不计完成。部分文件不能当完整结果。内部compute_cutoff包含main进入至计算、源码后读与计算期FD清理；排除解释器启动及随后最终JSON/flush/exit。完整进程CPU/wall/RSS必须外层实测，外层服务或观察器本身成本不可冒充已含。

接收须：外层明确exit0、summary非failed、四件完整、source before/after一致、固定计数/身份门通过。只有数学结果完成还不够。completed_incompatible是有效负结果，不是新候选成功。最终stdout同样必须完整flush并正常退出。

## 版本与准备事实

初审snapshot tree 6c82529eb93ab67472aea41bd987f2626aaea776保留不动。最终脚本相对该snapshot仅添加Linux平台门与实际Python/runtime flags记录，无数学/输入/资源数值/solver改动；精确差异随包保存。三个依赖均原SHA。准备阶段只有文本编写/读取/哈希和未引用Git对象；没有执行研究代码，未观察该新76列问题的rank、相容性、能量、候选或性能。任何实际数字须来自root后续独立的一次运行。

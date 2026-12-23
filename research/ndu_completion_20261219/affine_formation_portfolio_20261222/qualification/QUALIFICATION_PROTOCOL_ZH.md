# 876比较资格合同（SOURCE ONLY）

本候选只写源/AST，不导入模型或运行资格。核心固定发布fb838f61ced98b6208fa288a861430870efbc369，上游原字节固定发布1c174bd77d0bb266cb355ef9c4b0503b4e31398c；项目为research/ndu_completion_20261219/affine_formation_portfolio_20261222。早期五上游拷贝各多一个最终newline，已在任何候选import/科学前恢复，旧清单在source_review_v1保留，当前绑定用V2。

## 固定数值范围

三个输入/u0、131参数、所有容差与双步长严格沿用已发布source/QUALIFICATION_PLAN_ZH.md。根actor只读取6维feature，不直接读u0；本资格不扩展该受限策略类。

每例131参数+5输入+u0，共137坐标；3例×2步长×137=822比较。每cell另取boundary单位方向、active正质量向量自身的L2归一化方向、refractory正质量向量自身的L2归一化方向，共9方向；3例×2步长×9=54比较，总876。质量方向保留原正支撑且不额外要求归一化质量不变；上游允许有限正测度。各端点仍调用原state域检查，失败停止，不换方向。方向数组全部保存。

所有主例先完成解析reverse并保存，随后才做中心差分；每对端点在finally精确恢复当前参数、输入或整个初态tuple。参数/输入恢复按原dtype/shape/bytes，u0按binary64 bytes。完整记录plus/minus值、h、analytic、FD、误差门、端点work和恢复事实。

差分门abs3e-6+rel3e-4×max(abs两侧)；旧beta0退化面对照abs2e-10+rel2e-8。不能用结果调整门槛。关闭形成后formation梯度/费用/nu逐项等于0；u0额外导数不要求为零。旧、新退化面使用独立ClosedLoop实例与原始旧DynamicPortfolio源码。

独立结构重建使用标量求和和一阶Bellman continuation，核时钟、committed吸收、释放mask、形成行/phi/转移、物理反馈、费用与内外收益。所有内部J、固定外部G及扣同费用外部回报均保留，包括负结果；无Full胜Frozen通过门。所有131参数在差分中覆盖，费用和共享状态链通过完整目标的差分核对，不调用替代oracle。

完成时预计forward_attempts=forward_completed=1761，reverse_attempts=reverse_completed=9，body_steps=5283；结构3例、退化面对照3例。876是差分比较数，不冒称全部其他require数量。初始化、scalar solve及population solve分别记录真实计数。无optimizer/训练更新，有限差分扰动不称训练。

## 身份与导入

SOURCE_FREEZE.json 必须与qualify.py同目录。schema为hepta.ndu.affine-formation.qualification-freeze.v1，包含core五文件、qualification五文件、upstream五文件的精确相对路径及bytes/SHA256，以及runtime对象。core含三模块、原计划、SOURCE_BINDINGS；qualification含四Python和本协议。upstream相对路径去掉原bindings的upstream/前缀，必须同一五项bytes/SHA。

runtime.python必须有实际path/bytes/SHA256/version三整数；runtime.packages严格numpy、scipy、mpmath，每项实际version和entry(path/bytes/SHA256)。目前尚未生成该环境freeze，不虚填版本或路径。该门固定解释器与三包入口/版本锚点，不声称完整发行包或ABI闭包已经验证。

在任何科学模块import前，核源码freeze SHA、真实出版收据SHA、精确源文件集合/普通文件、上游绑定、解释器/包入口与版本；拒绝额外源文件及symlink，-I -B、非optimize、外部空pycache，OPENBLAS_NUM_THREADS/OMP_NUM_THREADS/MKL_NUM_THREADS均1。之后才能安装明确目录到sys.path并导入；逐个确认所有预期模块__file__与固定路径一致。

消费收据schema为hepta.ndu.affine-formation.publication.v1，commit=observed_commit=命令publication、source_freeze_sha256匹配、all_content_equal/all_git_blob_equal为true、actual_ref_exit_code为0；收据必须来自真实发布/回读及外部SHA绑定，不能用预期值伪造。发布之前本候选不能运行。

## 输出与失败

输出目录必须全新且不与core/upstream/qualification相交。JSONL逐记录flush/fsync，任何日志错误锁存并使任务失败。trace、原/末参数、全部解析梯度、初态方向保存为无pickle的NPZ与完整树描述JSON，包含HCSN离散state、equilibrium和step数值；每个FD端点的目标与work保留在JSONL。

内部600秒从main入口计算，覆盖身份与科学imports、初始化、全部资格；每次forward/reverse前后及每对扰动检查时限，不宣称能抢占任意原生阻塞调用。超时/首失败保留已写记录、真实异常、最终能取得的参数与身份，不重跑。开始主脚本以前的失败由外层真实日志/退出记录，不能捏造内部RESULT。

末次身份核对覆盖同一冻结源及runtime锚点，日志最终emit和close均纳入passed；RESULT和完整MANIFEST随后create-only保存。main时间不含进程启动/顶层stdlib import，不作推理latency。内部passed不代替外层Popen.wait、Owner ECHILD和H真实终态；外层协议另批固定。程序没有采样器、训练器、Torch或科学子进程。

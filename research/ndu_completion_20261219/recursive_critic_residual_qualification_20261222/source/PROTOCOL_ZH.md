# 递归 critic 残差八例有限资格协议

状态：SOURCE ONLY。本目录源码未导入、八例未构造、没有数值资格或模型执行。仅 AST 与字节身份可先核；root 审阅、发布、实际回读及冻结后才执行一次。

## 固定对象与独立性

绑定 reviewed_v2 理论 SHA4c0a978e91346cdf4116be6bc551be4ce012f09611245b7867d7f9f4f7ef42db，原 aac2 稿与独审原件保留。新稿仅补非负原输入权重及 F 联合邻域 C²，两处不改变八例。

固定 scalar 参数、θ0=0、M=1。finite_residual.py 的 bounded_node 按 R3/R6/R7 传播真实有理残差、a/b/c/H 和叶界；它不调用独立参照。直接参照先构造完整目标的有理多项式，再对系数求导；C3 另核有理根、端点及正分母，并微分一维定义方程，不能把浮点 sqrt/FD 当符号依据。

C1 物理权重错误、C2 漏 b、C3/C5 漏交叉项、C6 漏数值评价误差、C7 非唯一分支全部保存。C4 残差异号不被抵消以缩界；C8 使用本次 C2 的梯度误差界，分别报告实际增益与保守下界。数学比较只用 Fraction，无 float、exp/log、模型、RNG、优化器或旧资格调用。C6 不验证某个实际浮点评价器已获得给定误差预算。

PLAN 精确声明 8 cases、108 named checks、116 JSONL records；逐例 13/13/21/17/14/15/5/10。源码期只按 AST 字符串清点，不运行案例。实际工作应为 7 bounded_node、9 polynomial_reference、1 implicit_reference、2 implicit_gate 调用，以及 0 model/RNG/optimizer；不以计划数代替实际计数。

## 来源与运行时闭合

source 目录严格只有 5 源和 SOURCE_FREEZE.json；无附加 .py、lock、symlink 或目录。freeze 由 root 以实际字节生成：schema=hepta.recursive-critic-residual.source-freeze.v1，sources 是按文件名索引的 bytes/sha256；references 是 SOURCE_BINDINGS 中三名字索引的绝对 path/resolved_path/bytes/sha256；runtime 是完整获准 stdlib/动态库入口文件列表，python 是真实解释器的同类身份。

freeze 的 references 字节身份还须等于 SOURCE_BINDINGS；不因迁移改变理论正文。source/runtime/reference/python 的固定清单首末逐字核，当前已加载所有有 __file__ 模块都须落在冻结 source/runtime/python 解析路径集合。允许初始化期间从同一冻结运行时加入模块；不错误要求实际已加载模块集合首末不变。

外部 publication receipt 的完整 SHA 由 argv 固定；消费 source_freeze_sha256、all_source_readbacks_equal=true、git_ref_exit_code=0、git_ref_matches_commit=true。这是 root 从真实固定 ref、全文/Blob 回读和真实 CLI 产生的消费收据，不由科学脚本伪造。源码内不操作 Git 或网络。

## 一次执行与失败边界

建议使用已核 CPython 3.14.4，-I -S -B -X pycache_prefix=<本任务新空目录>，禁止 -O。新 source/output/cache 均为独立 owned 路径，输出不得包含源码或位于源码内。

qualify.py 参数：--output、--freeze-sha256、--publication、--publication-sha256。运行前 root 填真实冻结/发布身份；本候选不制造占位 freeze 或授权收据。内部 main 首入口 SIGALRM 60 s，末返回前及 stdout 后重验；外部实际 H 90 s / 512 MiB / CPU100 / nice10，唯一新 key。脚本没有科学子进程，真实退出与双 EOF 须由 H 收据补齐。

freeze/参数/输出创建/初始记录或科学导入前的失败可能尚无 FIRST_FAILURE；末 RESULT/MANIFEST 写盘或超时也可能只留下部分产物。这些须保留真实外层失败，不能用内部 passed=true 替代实际 OS 0。首个已记录的 failed check 保存为 FIRST_FAILURE，但固定后续案例仍继续；意外异常停止并保留已有记录。记录 write/flush/fsync/close 错误锁存，不能被错误地判成功；输出原件不覆盖。

成功须 8/108/116、所有 named checks 通过、实际 work 与 PLAN 相同、来源首末一致、无 I/O/其它错误，且外部真实 H0。records.jsonl 含全部实际值、预期、残差/导数包络/反项和 case 账本。RESULT 保存错误与有限范围；MANIFEST 覆盖全部已写 payload。timing_before_result_and_manifest 只到 RESULT/manifest 写入前，真实总窗口另由外层记录，互相重叠不能相加。

## 解释限制

此资格只检查声明八个有限有理实例、标量范数和当前递推实现。它不证明高维 critic/整网络曲率、统计覆盖、原大模型 driver 的实际定义域、共享策略可表示性、训练/泛化收益、完整费用账本或生产部署已经闭合；不能把一般聚合器替换成 CE，也不能把 q+ counts 视为光滑程序。

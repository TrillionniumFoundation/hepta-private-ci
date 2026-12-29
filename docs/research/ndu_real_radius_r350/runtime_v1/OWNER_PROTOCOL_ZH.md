# R350：固定真实半径、完整区间 NN 与已保存控制的唯一运行 owner

状态为 SOURCE_ONLY_UNEXECUTED。这不是旧 equal-radius 的重跑：16 个方向、64 个旧控制和五个旧根中心仅作原件输入；新对象是共同实数半径上的完整 80 维参数与对应实数 NN。旧 V1 失败、V2 正负结果和部署 binary64 结论全部保留，不能以本次真实半径值域回写它们。

## 固定输入与数值入口

私有输入恰两件：新 r350-source.json 和原字 R350_SAVED_INPUTS.original.tar.gz。后者 3,499,785 B / e9bb0fa29f30a173b837eaf84f7900a5a4af939f76a9ecb83cbb54e5375b81bb，含 163 原件加独立索引，共 164 安全常规成员。163 原件为 20,943,307 B；把 24,900 B 索引计入后为 20,968,207 B。这两个数字不能混用。

所有成员先以完整 allowlist、类型、路径、大小和 SHA 接纳，然后才可开始计算。gzip 完整读到 EOF，检查 CRC；tar 不允许重复、链接、稀疏、PAX 或隐藏非零尾部。成员保为只读 bytes 内存对象，不执行保存的源文件，也不把旧文件解包覆盖到旧运行目录。输入物理文件使用同 fd 的前后九项 metadata，最终再完整读取同路径并比 hash 与 metadata；内存中每个成员也作前后整字核对。没有把 metadata 相同单独当作内容相同。

菜单严格继承 MENU：seed 34101 后 34102；每 seed 依次 joint 的 r0..r3、omitted_denominator 的 r0..r3；每 proposal 固定 public_0..public_3，前二 train、后二 eval。id/split 仅用于原件配对，NN 只吃原 3 个 observation words。所有名义半径都在新运行前已声明，不按本次收益挑选。

固定成功调用数：16 次 radial 构造，64 次完整区间 NN，64 次已保存控制求值，320 个原根中心的 residual 包围。NN 共 4,224 次显式权重乘积、896 次 bias 加法、384 个 tanh 节点、512 个 sigmoid 节点；区间端点和指数级数的真实工作另进入原 Work。16 是径向归一化的整数开方次数，不是所有核心 sqrt 的总次数。原 solver、AFW、SLSQP、搜索根、Torch、采样、训练、backward、FD 全为零。

32 个 context 比较与 16 个 split 比较使用新最优值包围：可行旧 q 的新值作下界，新 full support gap 作上界。joint−omitted 由有符号区间减法给出；两个 context 的 split 均值保留精确 2^161 分母。严格正、严格负、精确相等、未判定均完整保存。没有“必须正收益”接受门，也不自动采用参数。本次没有新实数初始点的 8 次 NN；旧 64 个 initial gains 不得被改称新真实半径基线证明。

## 同一账户及两个事前固定 Work 块

每 seed 只有一个原始 enclosure.arithmetic.Work 实例，类型必须保持原类；原四核与十件 R350 科学源逐字不改。新 budget.py 在该实例 hit 入口外包守卫，保留原 bound hit；每次实际调用原 hit 前核共享绝对 deadline、该 seed 2,000,000 次上限和总 4,000,000 次上限。原 4,096 bit 门仍由原函数执行。外守卫拒绝明确不记为已执行 parent hit。

第一 seed 的 8×4 全部结果、比较及块记录成功保存后，才能标正常完成并建立第二 Work。任何数值、输入、I/O、deadline、bit 或操作帽失败都毒化全菜单；不能跳项、续键、换 Work 继续同一 seed 或降精度。实例数最多二，不是触帽后的续算策略。

显式 hit/series 的整数参数计数并非 Python 每一条 bigint 指令、哈希、JSON、字节复制和 I/O 的计量。后者由独立逻辑读取、写入、文件、CPU、内存和墙钟帽覆盖。失败异常保留原首因；输出或 close 的后继异常单列，不替换首因。原核失败时尚未返回的局部 root_records 无法由包装凭空补存，当前 case 的库 receipt、已完成节点和 Work 报告照实保留。

## 生命周期与真实时间边界

复用正常 CPU600 私有输入 launcher。正常云 runner 已建立受限的单 child 并 runpy 执行 LAUNCH.py；新包不启动第二个科学进程，不创建新 session/process group，不 kill、重试或安装依赖。

LAUNCH 开始时取统一 STARTED。科学绝对截止为 STARTED+480s，含私有源码部署、输入读取及接纳；两个 Work 用同一截止，不刷新。结果和归档截止为 STARTED+580s；进程 alarm 为 STARTED+590s；CPU soft/hard=550/560s；正常外层 wall=600s、地址空间≤1GiB、单文件≤4MiB。准备/归档不是额外赠送一轮科学时间。若硬限制中止，不能保证最后 JSON 已成功落盘；此前已完成文件和宿主原双流保留。

源码部署先 create-only、0400、fsync、同字回读，再调用 owner。完整部署件在科学前后核 hash 和真实 metadata；私有 source JSON 与旧数据 tar 都再作前后全字节检查。内存保存的源引用不能替代这些实际观察。

## 输出、回收与失败

所有新结果 create-only。每个成功 case 保存完整 NN receipt 和 saved-control receipt；每个径向构造、最终 ray 消费状态、每 seed 比较/账户、总比较、最终 RESULT 均保存。任何中途异常先登记原异常对象，再尝试保存 FAILED_PREFIX；失败的 I/O 已写前缀、close 与 fsync 状态保留在 evidence。已完成 science 与后续归档失败分别报告。

唯一显式声明产物为 R350_EVIDENCE.tar.gz，压缩字节上限 4MiB−1；不分片、不在超帽后剔除负结果。档案只含完整新部署源、SOURCE_FREEZE、协议、新结果、原输入索引与 before/after pin。3.5MiB 旧输入 tar 本身不重复塞入新档案；其完整原件另由固定输入档案保留。压缩后完整读回 gzip、逐成员 allowlist/pin 与原 index 对照，不只信压缩器的成功返回。archive 检查及清理结果在宿主 stdout，档案内 RESULT 明确其快照早于归档。

Root 才能绑定真实 account、runtime manifest、request id、staging 与 H 调用。模板不得猜这些值。正常 plan 只显式 --artifact R350_EVIDENCE.tar.gz；两个 attestation 保留文件由 planner 自动添加。execute 只给真实 plan 的 request-id。所有源与数据尚未导入执行；普通 ref 与唯一科学派发都归 Root。

## 元数据回归

PURE_METADATA_FAULTS.py 是独立待运行维护程序，固定七项：正常二 seed 顺序、未完成 seed 拒绝、parent 首错保持、单块帽预拒绝、总帽预拒绝、共同截止拒绝、主错与 close 错分存。它只执行从已 pin owner 源 AST 提取的 WorkBlocks/SavedInputs 类并注入纯元数据 stub；不导入 enclosure/radial 数值模块、不调用 NN/P160/root。作者仅作 AST 解析，Root 审完才单独运行。R349 已有十项故障资格只适用于逐字复用的旧组件，不能当作新 driver 已测试。

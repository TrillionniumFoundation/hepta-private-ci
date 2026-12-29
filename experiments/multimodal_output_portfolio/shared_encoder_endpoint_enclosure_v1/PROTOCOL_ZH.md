# 固定保存端点的单次区间审计入口

状态 SOURCE_ONLY。本包没有执行新 H、区间运算、模型调用、求解、训练、FD 或旧入口。普通 Git ref 由 Root 维护。

## 唯一执行范围

新 ROG 目录 `/home/qian-qi/ndu-shared-endpoint-enclosure-282018-v1`，稳定 key 同目录 basename。原目录只读。精确读取101个原 output文件（40 solves、40 partials、10参数manifest、10参数binary和RESULT，12235798 B）及PUBLIC_INPUT（5492 B）。334-row原collection index部署为本次绑定资料；未选的中间训练/FD文件不冒称本次读取范围。不扫描原目录。

命令使用真实已资格解释器 `/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python`，参数 `-I -B -S -c <OWNER.py 原字>`。解析目标与/proc/self/exe须为原/usr/bin/python3.12，并核其实际原身份。父 interval runner 的Python3.14与本次3.12分开。没有子进程，不导入torch、numpy、multitarget_control、joint_training；只加载冻结私有source和标准库。

四个 interval core 与父0e6e54逐字相同，排除旧constants.py、M0–M3及辅助入口。40点最多200个保存根中心重新包围，返回800个q、160个z、160个alpha偏导区间；另外固定1160个保存观察membership、80个context和40个split比较。这是本次预声明的新区间后处理，不能称为0数值工作；当前源码阶段尚未执行。

成功不要求增益为正、不要求保存F64偏导落入严格区间、不要求Gamma上界达到原浮点1e-8观察门。拒绝/重叠均保存，不改精度、样本、根中心、law、价格、菜单或更新规则。

## Same-forward绑定

MENU固定40case的seed、阶段、arm、split、context、call_id、checkpoint、solve、partial、输出名。RESULT、完整原index、每单件bytes/SHA/九字段metadata共同绑定；PUBLIC_INPUT只继承实际保存过的六字段metadata，新读才记录九字段，不伪造历史字段。

新binding复制原alpha_binding字段清单与canonical规则，但不导入/运行原函数。完整snapshot/profile/hash、root triples、原RESULT行和两个原文件pins一起相接；forward label单独不承担来源认证。PUBLIC_INPUT使用D0..D3/L0..L3而Profile使用D1..D4/L1..L4，固定位置0..7一一对应，绝不重排law。根顺序late_0..3、outer。

两个共同initial的80个words逐字对到四臂step0参数；8个final逐字对到保存末参数和最后一步实际parameters_after。原final manifest的arm实际带-final后缀，与实验对象的裸arm区分。网络不重跑；保存状态不是实数网络输出误差包围。

q非负/四预算用整数P160网格精确检查，不修复微小不可行。数学目标明确是保存dyadic q/z/alpha与精确w/20。旧probability_f64、值、正确/错误partial和负排名单独留存，不把rounded执行重定义为实数同一对象。

## 原预算与计量

Root完成新入口源码、输入、预算和原始输出保留核验后才派冻结REQUEST；不增加用户确认层。H600s、CPU100%、1GiB、nice15。统一时钟从OWNER开始：科学/普通输入absolute480s，runner收尾absolute570s，bootstrap receipt absolute590s，外层600s。I/O系统调用不承诺硬实时可中断。

原Work的2,000,000 checkpoint在40点和比较之间全局共用；P160、4096bit、exp32、log1p64不变，不每点重置。只计显式interval/series/比较checkpoint及其整数操作数，非全部Python/bigint指令。

runner读<=256MiB，普通单件<=2MiB，runtime单件<=16MiB/每snapshot<=64MiB；单输出<=8MiB、总输出<=32MiB。bootstrap部署总写<=2MiB，final receipt独立<=1MiB，完整读回<=64MiB。stdin<=1MiB。两遍原输入约24.5MiB；实际各类用量分别报告，不能冒作全机器成本保证。

## Runtime来源

RUNTIME_ALLOWLIST237项来自Root已接受的full20 RESULT（1401529 B / e272ba28632f0663660db88ec6db3a3f271df292316b02176615688124afebcf）的实际preflight/parent-runtime/standard-runtime文件表。它仅提供同ROG解释器和标准文件身份，不借用full20的law、数值输入、mu、interval oracle。

实际读取集合限当前加载标准模块/缓存、当前maps真实文件及解释器/venv cfg/loader/libc/libm；每件须在固定表内且原身份匹配。私有source由freeze独立校验，未知来源及旧模型/第三方模块拒绝。不查个人目录或凭据。前后保完整modules、maps原文和文件身份；maps地址/堆布局可变，不冒称maps相等。成功要求实际文件列表及身份前后相等，不把此范围扩大为所有未来import闭包。

## 首错与持久前缀

每case读两原件并接合后，先create-only持久写attempt，再调用一次core；意图不是返回。函数返回/异常后写独立case结果。原evaluate_saved中途异常时局部root_records没有返回，不能声称保留了其中间根；attempt、输入pin、global Work及此前已完成case仍留存。

首错停止后继数值调用；只继续有界source/input/runtime回读和失败产物保存。close/fsync/目录同步不覆盖首错，cleanup原错独立保留。无自动retry、换key、fallback或缩小菜单。强制终止或写盘失败不能保证最后receipt存在，原H/完整日志与已落盘前缀是事实边界。

完整成功89个runner产物：40attempt、40case result，另SOURCE_BEFORE、INPUT_BINDING、RUNTIME_BEFORE、GAIN_COMPARISONS、INPUT_AFTER、RUNTIME_AFTER、SOURCE_AFTER、IO_AUDIT、RESULT各1。失败可缺件；所有缺失名和unattempted case必须列出。COLLECTION_PLAN包含准确完整名单。

RESULT/IO_AUDIT快照排除自身尚未发生的写入；case JSON也不含后来赋给它的自身result_file字段。独立BOOTSTRAP结束后逐件原字节读回，并持有实际bytes/SHA/九字段；它自身pin由原stdout返回，无自引用假pin。

## 结果解释

固定state_order=[shared-initial,joint,z_path_only,alpha_path_only,omitted_denominator]；全部十个pair按old在前/new在后。80context与40split比较同时输出保存策略差和带两端support gap的最优值差。

严格整数门L_new>U_old仅证明保存策略提高；L_new>U_old+Gamma_old_upper才证明两个fixed-state优化目标提高。端点缺失/菜单未完成时不追加比较算术，全部120项写未计算；完成前缀不删除。

step0之外各臂theta不同，终点排名不是同点方向对照。原两seed wrong高于joint的观察不改变。本程序不更新参数，也不把合成报告头目标提高外推为真实生成质量、模型校准或共同theta全局最优。

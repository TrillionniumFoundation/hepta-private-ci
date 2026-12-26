# 固定 Z3 wheel 的独立部署候选

本包只含源码和前瞻计划，尚未下载、创建venv、安装、导入Z3/Hepta或执行SMT。
它不是对旧metadata失败的静默重试；旧c2bf1203源、原job和失败原件继续保留。

## 固定来源

基础解释器为已观察的 /usr/bin/python3.14，CPython3.14.4；
根提供的实际SHA256为
52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。
入口要求 -I -S -B，执行前重新核字节及平台；结束再核系统Python字节未变。

只允许根在官方PyPI4.15.4.0页核定的单一HTTPS wheel：
z3_solver-4.15.4.0-py3-none-manylinux_2_17_x86_64.manylinux2014_x86_64.whl，
SHA256为7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e。
完整URL写在PLAN和脚本常量；不接受redirect、索引搜索、替代wheel或隐式升级。

下载先存INTENT/headers，随后完整写循环和fsync。只读最多32MiB；
需要在达到cap前观察到EOF。精确达到cap也保守拒绝，避免读取溢出字节；
该边界不是声称固定wheel已测得某个长度。没有下载重试。
完整wheel SHA不符时绝不交给pip，已得坏/部分字节保留。

## 新命名空间与离线安装

固定新输出是
/home/qian-qi/work/ndu-hia-z3-deployment-29c21622-20261225-v1/first_deployment_v1。
实际启动前由根创建获准的任务父目录并物化已发布source。
output必须不存在且无符号链接重定向；存在时拒绝，不换名继续。

先检查至少1GiB空闲空间，再核标准库venv/ensurepip实际路径和SHA。
缺少这些组件时失败，不下载get-pip、不调用系统包管理器或安装任何替代引导器。
基础Python二进制SHA不等于完整标准库身份；标准库/ensurepip和OS仍是明确的引导信任基。
所有创建出的pip/venv原字另由完整前缀清单和archive保存，不宣称仅凭一个Python SHA可重建全部环境。

固定的三次顶层 subprocess 启动如下。venv/ensurepip 可内部派生进程；其消耗计入真实host墙钟/资源，不冒称整棵OS进程树只有3个进程：

1. 基础Python -I -S -B -m venv --copies NEW_VENV。
   标准库ensurepip在新venv内用自带wheel引导pip，不升级系统pip。
2. NEW_VENV/bin/python -I -B -m pip --isolated --disable-pip-version-check install
   --no-index --no-deps --no-cache-dir --no-compile --only-binary=:all: --require-hashes
   -r OWNED_REQUIREMENTS_LOCK。锁文件只列已保留wheel的绝对路径和固定SHA。
3. 新venv的metadata-only probe读取包版本、完整package文件身份及pip版本；
   不import Z3/Hepta，不调用solver或native。metadata原stdout先保存，再解析和验收。

--copies后要求bin/python是单链接regular file，SHA与基础Python相同；
pyvenv.cfg必须显式include-system-site-packages=false。新venv的sys.prefix也必须
等于固定新前缀，且与sys.base_prefix不同。包的所有文件必须解析到新前缀内部。
wheel展开声明总量和实际解压读取均不得超过256MiB；路径穿越、重复、symlink成员拒绝。
安装后完整venv本身也需不超过256MiB。正常venv内部lib64链接可以保留，
snapshot/archive明确记录其目标字节，不跟随到外部目录。

## 任务身份、时间与原件

原字复用metadata r2的runtime_job_identity.py。
只保留HEPTA_RUNTIME_JOB_ID；所有其他HEPTA_*仍在读其值前拒绝。
不unset、不env_clear、不改owner/profile/auth；子进程继承原环境，只将TMPDIR
指向本任务新目录并设置原有的字节码抑制。没有从job ID推导任何执行授权。

正常h必须按PLAN的稳定key启动一次，300秒外层真实进程限额、
100%CPU、1GiB MemoryMax、nice15。脚本270秒是后续工作入场/子进程wait的deadline accounting，
不声称Python能硬中断父I/O、调度或zip写入。下载socket每次最多10秒；
阻塞读取可使协作deadline晚观察，真正300秒上限来自正常h。
根必须读实际host请求/终态，不用ADMISSION里的requested值替代控制面事实。
脚本同时记录实际getrlimit，不把systemd MemoryMax冒称RLIMIT_AS。

每个子进程前存INTENT；实际stdout/stderr连续落入独立文件，返回/异常后分别
尝试fsync、close、字身份和RETURNED。只有上述原件保全后才验证returncode和后续JSON。
发生异常会先终止本次自身process group；不操作其他作业、服务或共享runtime。
最终身份、FAILURE、EXECUTION、FILE_MANIFEST、archive、receipt分别尝试，
任何finalization错误令整体passed为false。RESULT中的work_completed仅指安装工作，
不能替代最终receipt、真实exit0或完整archive。

archive保持全部已有regular-file字节和symlink目标，不省略文件求通过。
raw接纳384MiB、ZIP_STORED完整包385MiB；既有轮子、源快照、日志、安装前缀均在原件中。
这些是归档接纳门，不是对每个内部pip临时文件写入峰值的证明。
1GiB空闲检查也不是共享磁盘未来容量保证；若空间/硬杀/收尾失败，
留下原目录及已得前缀，不删除、不补造丢失返回、不换output自动重试。
pip自行管理的瞬时内部临时文件不被冒称为全程捕获。

## 交付边界

成功只能说明这一独立安装及metadata检查通过，不说明Z3函数已加载或求解器可用，
也不授权HIA qualification。后续必须由根直接读回actual status/archive，
再另行冻结并执行HIA环境锁capture，取得新venv Python、Z3绑定和真实加载库身份。
精确Hepta@efc259 checkout仍是另一项未闭合依赖。

本准备没有新发现的checkout/venv路径，不继续泛扫。
基础Python和PyPI固定字节的来源均明确标为根已核定；本agent没有重复下载验证。
原数学/1152 native矩阵、SafeCore overlay、proof profile和既有实验结果均未改。

# HIA 元数据 r2 交接：只保留官方 job 身份

## 结论

新候选含27个源文件（26成员加manifest），SOURCE_MANIFEST SHA256：
55535f4f1e96978857ab48f4ba37fe5c5da54e9214b84b013ddbc5c1e6c1f188。
原数学/编译/证明/原生源码未改；原1152 finite native、35正义务和3负证明均仍是尚未执行的计划。
此修订仅使正常运行器强制注入的任务关联身份可被保留，并将当前作业身份贯穿父子入口与收尾。
所有其他HEPTA_*仍在读其值之前拒绝。没有unset/env_clear/profile/liveowner/auth修改。

## 修改与保持

7个原成员有变：DESIGN_ZH.md、PROTOCOL.json、REPRODUCE.md、admission.py、capture_environment.py、execute_once.py、run_qualification.py。
新增5个成员：MAPPING_QUALIFICATION_PLAN.json、METADATA_REVISION.json、RUNTIME_JOB_ID_ZH.md、qualify_runtime_job_mapping.py、runtime_job_identity.py。
14个原成员逐字一致，其中两个SafeCore overlay、原HIA/整数参考/矩阵、
artifact/native/mutation/probe辅助、retention及旧MINIMAL.patch均原字。
原run_qualification的expected_counts整块逐字保持；PROTOCOL全部科学资源、数字、
proof timeout、旧矩阵、authority字段逐字段一致。新16例纯mapping单独列计划，尚未执行。

完整差异为METADATA_ONLY_R2.patch，51429 B、
SHA256 2ceed7fcb73f5995c43d0260f9d025649257bb7aa21eb3bc1df08d3721c5cad3；
已用JavaScript逐文件从diff操作序列重建旧/新文本相等，未运行Python或被审代码。

## 为什么不是放宽HIA选择器

固定runtime@4e0225的两个实际launcher都会覆盖HEPTA_RUNTIME_JOB_ID为原job身份。
其格式由u128时间、u32 PID、AtomicU64序号生成。新helper只允许该一个名字、只读取该值。
HEPTA_RUNTIME_ENGINE_SCRATCH和任何未知HEPTA_*仍拒绝，哪怕值为空。
普通环境变量值不由helper读取。公开job字串只作关联，不是身份认证或执行授权。

capture的before/after是历史metadata作业；qualification outer和child绑定后来同一个current作业。
两次独立作业本来可以不同ID，锁的历史capture ID不能错误作为后续current ID。
当前outer before→Popen env→child入口→child科学结束→child finally→outer finally均有相等检查。
实际host exit、全部原件和新发布锁仍须根直接核验，不能凭passed JSON或同字ID授权native。

## 已观察的资源事实

旧首metadata job 1a2b0463290-d253-2b7e0实际exit1，830/0 B streams完整持久，旧失败不重命名。
names-only原job只观察到HEPTA_RUNTIME_JOB_ID，未读值。
默认/usr/bin/python3的正常-I -B metadata job 1a2b058452e-d253-2ba4d实际exit0，
resolved /usr/bin/python3.14，版本3.14.4，site_disabled=0；
importlib.metadata没有发现z3-solver distribution，Z3/Hepta均未import。
这足以说明默认解释器尚不满足固定Z3依赖，不能推断整个host没有其他venv。

两次项目根有界搜索因10000条目限制结束，不作不存在证明。
同获准根的一次单层、无链接跟随目录读取正常完成；只用于定位，不递归、不读文件内容。
从其中实际观察到的一个isolated目录做窄文件名搜索，完整16条目无所选文件。
没有被policy拒绝后换更宽入口；旧SSH view发生传输拒绝，保留错误。
未找到可验收efc259 checkout或固定Z3 Python，故完整环境锁仍为null。
不再重复默认Python检查，不安装、不拓宽扫描。独立checkout/venv部署由根另行固定授权。

## 保全及下一步

旧c2bf1203源、packet e9180260、原失败和现r2保持分离。新package用独立子目录，
不覆盖旧stage291源码，也不能沿用旧environment.v1锁。
旧wrapper硬编码22源文件；新包为27，下一次metadata staging必须绑定实际新packet/manifest、
单独新目录及新正常job，不可静默复用旧output。该工程装配不是旧科学重跑。

本交接没有执行16 mapping、metadata capture r2、SMT、link、native、旧posterior或模型。
没有做Python AST/compile，保持SOURCE_ONLY；根可先静态核验后发布，再另行授权mapping和metadata。
正常job身份的finally检查不能对抗硬杀、进程外恶意状态替换或磁盘故障；失败只保留已得前缀。
所有固定科学规模和cap保持。实际有效环境锁、精确base树闭包及唯一首资格仍未闭合。

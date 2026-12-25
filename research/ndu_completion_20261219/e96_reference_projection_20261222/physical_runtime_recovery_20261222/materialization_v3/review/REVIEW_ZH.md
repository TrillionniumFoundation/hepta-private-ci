# C3 install-only 后继独立静态审阅

## 结论和实际范围

完整候选与本轮读取的依赖中未发现确定阻断。C3 用固定 pip 内既有 LinuxDistribution 配置避免此次 lsb/uname/oslevel 命令来源，并保留原网络、子进程和 Python 可见写域限制；它是一次新的 install-only 后继，不将 C2 H1 改称成功。
源码根：/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/materialization_review_v3。
SOURCE_MANIFEST.json 1213 B / 52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208。
本包 10 件 86120 B 全文读取；8 份 C2 父源/元数据 45455 B 沿用先前已核全文并再次读回；固定 pip 提取的 5 源及 MF 共 79725 B、C2 已闭合 6 元数据共 47224 B 也完整读取。共 30 件 258524 B 首末全文、SHA、bytes、version 相同，身份逐件见 READ_IDENTITIES.json。
本审阅 0 candidate import/AST、0 ZIP 解压、0 pip/安装、0 H、0模型/AD/LP、0 Git。没有读取活动输出或控制侧件；没有把未来 C3/D 实际成功写入报告。

## 一、最小差分与原失败绑定

从精确 C2 全文逐 hunk 应用 REVISION_03.patch（34532 B / a6443cb72b7bde921d242b8c72f1e68526e07765618435db5c4e42357ab3bf5c），六文件逐字重建相等。两 Python 为 14 hunks、63 增 / 42 删；其余变化是新请求、AUTH、来源与协议。
recovery_record_check.py 7748 B / c5c85ddcd435efc505f11856f21010297df4be8e47e03987d9eeb5e9444815eb 与 C2 完全相同，保留原脚本 RECORD 的 matches 检查。Files、inventory 和 record loader 主体相同；audit 主体仅许可临时目录字面值从旧 tmp 改为本次 tmp_install_v3。
C3 已删除创建 venv 的可执行分支。唯一 install 请求使用原 C2 新 venv 的 python、原 -I -S -B、独立 install_v3/tmp_install_v3/INSTALL_V3_AUTHORIZATION 与 v3 key；不删除旧目录，不重复原 key。
直接读到 C2 创建 RESULT 19012 B / cbed49fe…、MF 216 B / fc8cd167…、VENV_FILES 548 B / df9b69c3…；创建结果 passed=true、first_error=null，固定 archive/source 对应。
直接读到原失败 RESULT 24669 B / 58f1c148…、MF 218 B / 6432d64f…、requirements 2561 B / 7de0bd2c…；失败仍 passed=false、pip_return_code=2，primary 为 actual_pip_exit_zero，mutation_guard 保存 socket.bind 与 open 拒绝。Root 已报告完整 stderr 的 distro→lsb_release→DEVNULL 路径；本轮没有再读取该 stderr 或查询 H。
prior_failed_install 固定该 H1 的 job/digest/8 个终态字段、两个实际 metadata pin，再将 requirements 与原 MF 相接；不把未发生安装解释成已完成材料化。实际 C2 创建 H0、失败 H1 与 archive H 的 join 均在已读数据中相等。

## 二、避开命令探测的源码依据

固定 pip wheel 为 1468224 B / 2b5bcfb34fdd1ec0c864cb9029e69831cf95a02570382ca56b62bef08c1cbf1d；Root 提取清单为 1089 B / 2f7e6632824b789dc45d9b9b76d2fc2f157b3c8be17f6e004e454bd99e1fa7f9。
完整读取 distro.py、distro_init.py、session.py、index_command.py、glibc.py，并将其 pins 与候选 SOURCE_BINDINGS 和提取 MF 对上。本轮没有重新读取/解压完整 wheel；实际 installer 仍沿原 admission 初末全 SHA 认证该轮包。
session.user_agent 在 Linux 调用 distro.name/version/codename；package __init__ 从 distro 子模块导出同一函数对象，三函数体在调用时读取该子模块的全局 _distro。index_command 的 session 构造并不因 --no-index 自动消失。
LinuxDistribution.__init__ 设置目录、文件路径及三个 include 属性，不执行相应三个命令。_lsb_release_info、_uname_info、_oslevel_info 都在 subprocess.check_output 前检查 include=False 并直接返回空来源。
C3 先从已认证 wheel 的准确 ZIP 模块路径导入两个模块，核 __file__、同一类与三函数对象，再用 include_lsb=False/include_uname=False/include_oslevel=False 创建实例，绑定到同一 module._distro；原 pip runpy 入口随后执行。pip 后再次核实例与三开关没有改变。
该配置不改 wheel 源、resolver、安装代码或权限，不伪造发行版字符串；原 os-release/distro-release 文件来源仍在。glibc 源使用 os.confstr 或 ctypes.CDLL(None)，没有在这个路径新增外部命令。
session 另有可选 rustc 探测，其异常由原 pip 捕获。它仍会受到原 subprocess 审计拒绝，拒绝事件保留；本修订没有声称所有可选探测都不存在，也没有给它开许可。网络探测同理。
若剩余未知探测触发未被合法处理的错误，或触发任何被抑制的文件修改拒绝，原错误门仍使新阶段非零；本源码审阅不保证实际 pip 一定完成。

## 三、原空环境和离线安装门

admit_venv 不仅信任 C2 的“空”描述：运行时须 sys.prefix/exec_prefix 精确等原新 VENV、SITE 实际为空，完整 installed_files 和自然 metadata 必须与 C2 创建的 files/created_venv 全等；任何已安装、额外文件或身份变化直接拒绝。
它明确接受原 C2 CREATION_SOURCE_PIN，而当前 own manifest 是 C3；source、AUTH、原 archive 与创建来源各自绑定，没有把原创建伪称由 C3 执行。
原 12 个 archives、11 个安装包的精确版本/filename/SHA/完整初末读保持；pip wheel 只用作安装器。原 CLI 仍 no-index、no-deps、require-hashes、only-binary、no-cache/no-compile/no-input，包全部是固定本地 file URI。
PIP_* 仅删除继承变量并保存变量名，不发布其值；PIP_CONFIG_FILE=/dev/null 保持原只读配置用法，TMPDIR/tempfile.tempdir 指向新目录。新 runpy 前后 argv/path 恢复，固定 pip 来源再次核对，NumPy/Torch 模块不能已被导入。
完整 wheel RECORD、scripts 原记录、shebang 改写对应、installed RECORD、唯一 distribution/base 并集和最终自然库存门沿用 C2；这不等于 D 的数值资格或运行库 epoch。
Python audit 可见的写域仅为同一 new VENV、本次 output、tmp_install_v3。/dev/null O_RDWR 不放行；旧输出/临时目录及源码不进入新写域。网络 connect/bind/getaddrinfo、子进程/exec 等仍拒绝。
audit 属于明确的 Python 可见边界，不宣称原生 OS 隔离证明；这一限制与原 C2 相同，并未在报告中扩大。

## 四、费用、失败和最终终态

新单次合同为 H540 s、work510 s/final530 s、1 GiB/CPU100。历史 C2 创建和失败费用保留，未抵扣或转移到新预算；没有更换原失败 key 重放。
自身验证读取仍预预约 4 GiB/131072 calls/65536 opens；bootstrap 两次读取/98306 B 另列。新增失败三件的首末读取进入同一 Files 账，不把 pip 内部 IO 冒充这个显式计数器。
完整 recovery root 的 4 GiB/65536 项包含旧 fragments、archives 和失败目录；安装前 2×ZIP 声明展开量 + 当前 root bytes +128 MiB 门保持。每次输出仍 64 MiB/16 项/单件32 MiB。
first_error、cleanup、close 错误保存方式不变；原 inputs/source/archives 末次 full SHA、venv 自然 metadata、expected output pins、root/output 最终库存、stdout flush 后 deadline 保持。成功 RESULT 是过程记录，最终 H0/完整持久终态/双EOF 才能闭合。
本审阅核了固定源与原闭合 metadata，未实际检查当前空 SITE/venv 或调用安装。该状态由唯一新请求中的 admission 复核；若不满足则应失败保留，不能清理后重放。
新 AUTH 的 source SHA/真实 publication receipt 仍由 Root 正常发布与全字节回读后补齐；模板 source SHA 为 null、authorization_is_actual=false，不是可派发授权。

## 五、后继边界

D v1 不会自动覆盖此新来源和 install_v3。后继须另行绑定 C3 source/IO、原 C2 创建事实、新实际六输出及完整 H，再核原 703/14 来源和有限数值资格。
本包不更改纯内点见证、96 字、512 输入、r/eta/epsilon、原八步与五门；未得出实际 pixel/MAC 改善或模型已恢复。Root 继续独占发布、H、安装和模型调度。

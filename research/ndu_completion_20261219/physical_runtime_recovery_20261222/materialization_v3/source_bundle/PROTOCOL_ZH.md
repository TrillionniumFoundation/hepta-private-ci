# C3：原 C2 空 venv 上的独立离线安装修复
## 实际依据与本次边界
C2 创建 H 1a2aa170d84-d253-20a73 已实际 0；完整 VENV_FILES/RESULT/MF 保留。随后 install H 1a2aa192a61-d253-20ab3 实际 1，pip_return_code=2，记录 socket.bind 与 open 两项拒绝；它没有被改称成功。C3 在新 install_v3 输出、tmp_install_v3 临时目录和新 INSTALL_V3_AUTHORIZATION/key 下执行一次，不重新创建 venv，不删除旧 install_v1/tmp 或修改 C2 源。
本次读取原失败 RESULT/MF/requirements 全文，并与 C2 创建的 H/三个文件、同 archive H 相接。实际完整 base SHA 与自然元数据仍必须恰等 C2 创建结果、SITE 仍须为空；任何已安装/变更/未知状态均拒绝，不以先前“未安装”描述替代此门。
## 固定 pip 源中的具体原因与最小修改
Root 只读提取原 pip25.1.1 wheel 的5源码，MF 1089 B / 2f7e6632…。本代理另从同一完整 SHA/version 的 ZIP 小范围读取并只解码 session/distro 两文件及 distro_init，原 CRC32/长度通过，与 Root 全文逐字相同；未导入 pip 或运行安装器。
session.user_agent 会调用 vendored distro.name/version/codename；这三个导出函数读取 distro.py 的同一模块全局 _distro。LinuxDistribution 的 include_lsb/include_uname/include_oslevel 默认启用相应命令来源，三个属性实现都在命令启动前检查该开关；False 分别返回空 dict/空字符串。index_command 即使 --no-index 仍可构造 PipSession，因此仅 no-index 不能消除平台探测。
C3 在原已全 SHA 验证的 pip wheel 加入 sys.path 后、原 runpy 调用前，导入这两个准确 ZIP 来源模块，核 __file__、类和三导出函数身份，设置 LinuxDistribution(include_lsb=False, include_uname=False, include_oslevel=False) 为该进程 _distro 实例。安装后再核实例与三开关不变。无 wheel 源修改、无伪造发行版文本、无替换 pip resolver/安装代码。
os-release、distro-release 等原文件元数据来源保留。glibc 实现是 os.confstr/ctypes；未新增外部命令许可。user_agent 其余可选探测仍受原审计限制；被捕获的网络/子进程拒绝保留事件。任何文件修改拒绝即使被安装器抑制也会使阶段失败。
## 安装与 RECORD 合同保持
仍仅原12个完整 archives：原 NumPy/Torch/九依赖与只作为工具的 pip wheel。原 eleven-package CLI、无联网/子进程、无依赖解析/源码构建/缓存/bytecode、所有本地 URL 与原 SHA 均不变。
Python 可见写域仍仅同新 venv、本次新输出及本次新临时目录；不放行 /dev/null、不扩大目录权限。PIP_CONFIG_FILE=/dev/null 仅沿原只读配置用途，不能写。旧源码、失败输出与旧临时目录不在本次许可写域。
recovery_record_check.py 与 C2 7748 B 原件逐字相同，含 scripts 原 RECORD 验证；原完整 base、所有 installed 文件、唯一 distribution、所有 wheel RECORD 和 installed RECORD、原 shebang 转换关系、完整末次库存与输出 pin 门保持。
## 新请求的明确预算与终态
本次为独立 install-only H540s/work510s/final530s、1GiB/CPU100。不是原失败 H 的重试或剩余额度；历史实际成本另列。自有验证读取仍预预约 4GiB/131072 read/65536 open，bootstrap 另2读/98306B；本次增加的失败三文件首末核在此同一账内。
完整 recovery root 仍4GiB/65536项，包含旧 partial/ranges/archives/失败目录。预先 2×ZIP声明展开量+当前root字节+128MiB≤4GiB，元数据64MiB/16项/单件32MiB不变。pip 内部 I/O 不假称逐次登记；同进程真实时间/RAM、完整安装字节与前后库存边界不变。
普通 need/IO、原算术/文件错误、close 和末次 identity 都保留 first_error/cleanup。成功须最终 manifest 与已写预期 pins 相同、库存/截止/stdout 后截止通过并返回0；Root 另核真实 H0/完整持久/终态/双EOF。失败或 UNKNOWN 停链，不清理后重放。
## 后继 D 和端点
本包无 NumPy/Torch 数值导入、模型/AD/LP、安装实际或未来成功声明。D 须以独立源版本绑定 C3 源与 install_v3 的实际六原件、C2 创建事实；已冻 D v1 不覆盖改写。703来源映射、14关键文件、新自然stat、九有限数值例与真实H仍由后继完成。
纯内点字值源/实际与模型运行库 epoch 分开，r/eta/epsilon、同512行、96坐标和原八步首过五门不改。Root 唯一 H/安装/模型/Git 调度者。

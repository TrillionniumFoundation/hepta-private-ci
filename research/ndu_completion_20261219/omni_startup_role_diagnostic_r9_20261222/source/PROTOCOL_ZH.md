# 精确 startup-role 元数据候选合同
状态：SOURCE ONLY；原 R8 及此前所有失败、源与结果保持不变。没有新 allocation、候选导入或采集执行。

## 1. 唯一目的与资源
在原账号的一张 T4 STANDARD、原 research-3600s-128m-v1 官方 profile 上，计划一个新的元数据任务。
这不是重交 R8 imports-only 任务；只有本候选，无旧依赖安装、whole-wheel 流、Torch/NumPy、ABI、模型、checkpoint、forward 或训练。
provider 硬上限 60 秒；候选从首次执行起共用 35 秒 monotonic 合作检查；同 PID exec 为 /usr/bin/python3 -I -B -X pycache_prefix=<本任务新空目录>。
exec 前后的时间共享；Python 启动与原有 sitecustomize 的副作用不被候选完整计量，不能写成整个进程总网络/系统调用为零。
不创建后台/子进程；官方 provider 仍负责进程组生命周期。正常或失败后仅原身份 status/fetch/release，不以新 key 重试。
暂定稳定任务键 ndu-omni-startup-roles-282018167c22-v1；真正 plan、allocation、submit UUID 只能来自后续官方成功响应。

## 2. 精确读取范围
先要求 CPython 3.13.18 与 R8 同解释器 SHA，仍采用全局 site 启用的 -I/-B 启动；不加 -S、不删已加载模块。
只观察 site、sitecustomize 的脚本入口 module metadata，在后续 stdlib imports 前复制字段；不显式 import、exec、compile 它们。
目标角色的有限节点是 /usr/lib/python3.13/sitecustomize.py 和 /etc/python3.13/sitecustomize.py。
解释器的有限节点是 /usr/bin/python3 和 /usr/bin/python3.13；系统说明只含 /etc/os-release 与 /usr/lib/os-release；另读固定 /usr/lib/python3.13/site.py。
逐层以 dir_fd + O_DIRECTORY/O_NOFOLLOW 打开父目录，拒绝父链接；root owner 且父/普通文件不可 group/other 写；符号链接权限位不作普通文件权限要求。
只对声明的有限节点追踪链接，保存原 readlink 字符串；越界/循环/特殊文件/多硬链接/变化立即保留失败。最终普通文件 O_NOFOLLOW，逐字节读并核 fstat 与路径首末身份；读完普通目标后，再核所经每个链接的 lstat/readlink/父链仍同。
sitecustomize 64 KiB、site.py 128 KiB、os-release 16 KiB、解释器 16 MiB；实际全部读取总额不超过 24 MiB。
只读 /var/lib/dpkg/status（8 MiB cap），保留四个包的原 paragraph：libpython3.13-minimal、libpython3.13-stdlib、python3.13-minimal、python3.13。
只尝试以上四名 × 无架构后缀或 :amd64 × list/md5sums/conffiles 共 24 个确切 info 路径，每件 ≤1 MiB；保存其 hash/身份与精确目标相关行，不扫描 dpkg/info、不执行包管理器。
只有初始 lstat 的 FileNotFound 才可记录 optional info 文件 missing；打开后、读取中或末次 stat 消失均失败，不能被 missing 吞掉。这不等于无任何 owner。MD5 字段仅保留原系统包记录，不用它替代受信 SHA 或官方签名/来源校验。

## 3. 输出与失败
计划仅 startup_roles.json 与 startup_summary.json 两个结果，单 JSON ≤2 MiB，远小于原 128 MiB 单件 /8 MiB artifact 总额。
roles 保存已完成观察和中途节点；任何采集异常/超时/写入异常使进程非零。官方真实 OS exit、完整 stdout/stderr 和 artifact fetch 各自保留。
collection_complete 只表示规定元数据采集完成，不代表原依赖闭包/实际目标 provenance 通过。
所有结果恒为 provenance_verified=false、production_admission=false；不放行原 /etc，不复用本次观察为 R7 未保存原因。
normal release 的返回是独立控制证据，不被 observation 成功字段替代。
新 provider 与 R8 属不同运行时样本，不能倒推其文件就是 R8 当时的同一 inode/字节。

## 4. 后继门
根全文审源码、固定身份并发布后，才可据真实 resource select/request 审核执行该唯一任务。
采回后先将实际 package name/version、链接、源内容与对应官方包/源码逐字节比较；若仍无来源，则明确未知，不自动新增目录 allowlist。
即使来源一致，后续修复仍只允许该精确 startup 角色并绑定完整链/文件字节/加载元数据；完整 wheel/RECORD、原模块/映射和首末身份门继续保留。
当前不提出已知目标 hash，不执行任何模型资格。

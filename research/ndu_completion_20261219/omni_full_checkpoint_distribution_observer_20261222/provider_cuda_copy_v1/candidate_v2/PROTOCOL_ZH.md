# 固定 provider CUDA 文件：官方成员完整字节等同准入

## 原因与证据范围

父科学来源为 2946ab228c5cf3357a45c5f5b0670540214eecdf；a34 原任务真实 failed/1，原 325 件全部保留。首错是 imports.maps 第 2073 行的 /usr/local/cuda-13.0/targets/x86_64-linux/lib/libcudart.so.13.0.96 不属于原 SYSTEM_ROOTS。旧五个共享匿名区域已通过。这里不回填 provider 文件的历史 SHA/uid/mode/ELF：这些没有保存。

根代理随后同账号正常 inventory 观察 runtimes=[]；原 release exit2/FIXED_RUNTIME_NOT_FOUND 保持，不能据零当前 assignment 宣称旧 unassign 成功。此修订不恢复旧 runtime、不提交任务、不重放模型。

## 唯一可准入对象

只考虑上述完整、规范的 provider 文件名，不增加 /usr/local、CUDA 目录或其他系统根。它必须是 root-owned、普通单链接、group/world 不可写文件；从 / 起逐组件用 O_DIRECTORY/O_NOFOLLOW 打开并核 root-owned、非 group/world 写目录。最后文件先 no-follow stat，再 O_NOFOLLOW/O_NONBLOCK 打开、比对 fstat；任何 symlink、hardlink、特殊文件、路径或版本差异都拒绝。

官方参照固定 nvidia-cuda-runtime==13.0.96 的唯一已登记成员 nvidia/cu13/lib/libcudart.so.13：704288 B，SHA256 96c42e418cec19054186b9429c321603cc190bf26a18104e19408117a2a817b0。
官方 whole wheel 为 2243632 B，SHA256 7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548；99 行 RECORD 的 SHA256 34c7a65651597fd8a376b049b69bb26db399a9ea443a7a142ccd34f5a10f79c4。
同一运行的原 OfficialWheels.cache、distributions 和 known 必须已经通过原 whole-wheel/RECORD 路径，且 name/version/base/URL/完整 SHA/RECORD 身份及单一 member 逐项相同。本 helper 不下载、不额外请求、不调用 distribution 安装或补录。

对现有官方安装参照及 provider 文件，各以同一打开 fd 循环到真实 EOF，累计恰为 704288 B、逐次 deadline、单次 read≤64 KiB、最多 1024 read。完整 SHA 均必须等于固定值，另外显式比较两个完整 byte string 相等。记录读取前后 dev/inode/mode/uid/gid/nlink/size/mtime/ctime；最终 recheck 所有父目录与路径，忽略正常读取导致的 atime。所有 fd 的关闭都尝试完成；关闭失败拒绝，原首错保留并附次生关闭错误。

ELF 只做纯字节读取：ELF64 little-endian、ET_DYN、EM_X86_64、正常 header/program/section 范围、有 executable PT_LOAD、无 writable+executable PT_LOAD；不 dlopen、ldd、执行初始化器或做 ABI probe。

## maps 与收尾接线

只在原 maps 分支为这个精确文件提供全部保存 region，最多 64 条。每行的地址、权限、offset、dev/inode 采用有界 ASCII 格式；权限只可为 r-xp/r--p/rw-p/---p，至少一个 executable region，所有 backing dev/inode 必须等于刚核文件。原 deleted 拒绝、设备分支和共享匿名验证不变；不存在一个广义非标准路径放行函数。

这个身份被登记为 official_byte_equivalent_provider_files，单列于 provider_system 和原 distribution owner：它证明固定磁盘文件与官方成员的完整字节等同，不声称 provider 包由 pip 安装，不将 path 伪造为 RECORD 原 member。
每次 maps 观察及最终 close 重新核完整文件和先前结果。参考成员仍由原 known close 再核。若 file/parent/region 或官方记录改变，原异常路径拒绝；imports.maps.rejection 保留具体 provider 观察阶段、已取得的 stat/hash。不能把未知 hash 追加白名单。

这是加载后的采样磁盘来源核验，不证明进程的私有可写页、动态链接器在核验前做过的操作、设备内存、ABI 或模型正确。原三次 rapidfuzz native 与全库加载事实不改写为零 native。

## 不改变的合同

原 SYSTEM_ROOTS、distribution/preimport、Torch 虚拟模块、Google/jieba 来源、设备/匿名 maps、HTTP 允许集合、全部 deadline、wire/request 限额、128 MiB 文件/32 MiB诊断限额及输入30件保持。新增两份最多704288 B的临时 bytes 与有界哈希/ELF检查全部计入原阶段时间；不足即真实失败。没有新文件下载、模型 forward、checkpoint 或自动 retry。

未改 worker/launcher/model/loader/采样器。未来完整 capsule 必须增加 helper 的真实源码角色，并重新冻结、发布、核 payload；父版本 54 roles/46 capsule 仅作为父事实，新版本计数须实际重构后确认，不能照抄。
当前只提供来源候选与静态装配。未来 provider 文件是否满足这些精确门仍未知；没有任何模型/ABI 成功结论。

## 后续有限资格

先冻结资格与官方完整 wheel 输入，根发布授权后才可执行纯离线资格；不执行当前候选、不新增云。正例必须用固定官方归档原 member 的真实 bytes，不靠替换预期 SHA；合成 filesystem/stat/maps 只验证拒绝与关闭接线，不能声称现场文件匹配。具体边界列于 QUALIFICATION_PLAN_ZH.md。

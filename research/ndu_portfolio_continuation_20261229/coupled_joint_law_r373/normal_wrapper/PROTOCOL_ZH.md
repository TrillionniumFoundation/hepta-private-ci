# Coupling 普通 CPU wrapper v1（SOURCE_ONLY）

唯一上传入口 source/COUPLING_CPU60_WRAPPER.py：149846 B，SHA256 07a38b1dc1bd7b7d93e0901cb0901b180019187273dd09d0ec21561de2561ccb，456 行。child 独立源 7529 B/45dac5bb43c08252687ec6df94c3530526d944a6e486323ec82ac7f082b8c089，189 行，原字嵌入入口。入口总量低于262144 B；无外部输入、无网络、无隐藏可执行数据通道。

父包82db6b3d0ad5adb1070a61e0e4a0d8ebdeb47842完整109145 B原字嵌入。全部11文件、SOURCE_ONLY历史字段及科学菜单不改。Root独占普通plan/execute/collect/release，本包不含未来批准或实际provider状态。

## 工作与资源

work=Path.cwd()；create-only独占COUPLING_RUN_v1，source/result/control为兄弟目录。唯一child使用当前Python的-I -S -B，核原freeze和成员后显式插入已核source路径，runpy执行原QUALIFY_COUPLINGS.py --output。新目录无历史pyc，无自动重试。

child只降低继承限额：CPU50/55秒、AS256MiB、FSIZE4MiB、FD64；继承限额不足即拒绝，不提高hard或soft。affinity取实际允许的一CPU，nice至少15，alarm60秒，保存前值/实际回读。parent的pipe收取和wait共用Popen前起65秒deadline，清理wait额外最多5秒。65秒不是整个wrapper生命周期硬帽，外层普通provider须覆盖归档/收尾。没有cgroup，不声称aggregate内存、CPU quota或整个进程组quiescent。

Popen尝试后未取得句柄时明确launch_outcome_unknown，不能再派一次。所有异常共用poll/必要killpg/wait及逐管道关闭；只作用自己返回的child/session。poll不证明整个组停止；外层真实provider收口另验。

## 四产物与完整性

固定普通artifact为COUPLING_PUBLIC.zip、COUPLING_OWNER.json、COUPLING_CHILD.stdout、COUPLING_CHILD.stderr。ZIP正常24成员：23原件加索引，保父完整包/11源/owner与child源/首末源身份/child资源与控制/原START和RESULT/双流。每件完整读回，ZIP逐成员CRC和整字读回；索引不循环给自身hash。独立OWNER写在ZIP后，仍列为普通artifact。

科学RESULT≤2MiB，ZIP≤4MiB；所有普通文件≤4MiB，原件展开≤12MiB。child四件保留2MiB+3×64KiB，final OWNER独立保留1MiB。parent成功写入按返回字节累计，普通写不能侵入两个reserve；总新文件预算12MiB。固定最坏各件帽之和8819397 B（详见RESOURCE_BUDGET.json），不是实际耗用。provider自身自动attestation/外层流不计入本wrapper新文件预算。

每条child流正常262144 B，加且仅加第一个溢出字节；触帽失败、保存前缀、不谎称EOF。原科学stdout自身65536B门保留。parent最终stdout≤65536B，写入返回长度也检查。OWNER的PASS仅是最终stdout之前的文件状态；外层必须同时接合最终stdout的OWNER/三其他产物pins、exit0、双EOF。最终write/close/stdout失败不能凭早期磁盘PASS接受。

读源采用同fd前后身份、regular/大小、leaf O_NOFOLLOW；祖先安全依赖本次owned staging，不声称恶意并发换链安全。新写均create-only/fsync/显式close。新owner保留primary对象，次错和cleanup独立记录；str失败仅附格式化类型。原科学failure()原字未改，不能声称修复它全部潜在格式化路径。缺件/超限/未reap保持失败，尽量封存可读原件，不造缺失正文。

## 验收与本轮范围

parent仅检查保存输出，不再算NDU：230唯一检查全true；9对、38risk、21bound-sqrt各started=completed；0 bracket expansion；bisection总≤38×512；完整19record按9pair/1compression/8negative/1discontinuity顺序；原START、RESULT、最后stdout和source首末/freeze相接；model/native/training均0。资源、旗标、PID=session=group、退出值另核。

本轮只运行身份/AST脚本，0候选import/科学/NN/native/训练/编译/H/provider/ref。第一次本地Add File物化多一个末尾换行，52项中37项拒绝，失败原件保留。新exact目录逐件核差异确为一字节、恢复预定源字节后52/52通过；从未导入候选，父包未改。原失败与最终静态记录都随包。静态通过不等于正常provider或科学实际资格。

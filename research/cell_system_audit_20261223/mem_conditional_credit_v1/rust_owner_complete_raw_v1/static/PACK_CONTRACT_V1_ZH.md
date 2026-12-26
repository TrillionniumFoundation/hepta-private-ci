# Owner 最终原件收档合同 V1

状态：静态候选；本目录不授权运行。根代理完整审阅后，按唯一新 key 派发一次只读收档。禁止候选导入、Cargo、测试、native、Reader、模型、正式数据读取及 Git ref 写入。

## 1. 已有事实与范围

资格基线为 39d15a87b7b075578e1f837be9cbe26edb4d3055 / 52a4c1e1ffc10b2ad22efabcde5d3fc1589cb5d6。原 full 首次编译 exit 101、Nextest 未启动，confirmed_tests 保留 null；第一次 source apply 因实际0600不符原0644假设 exit 1，mutation_attempted=false。V2 apply 后的新 V5 full 实际403/403、0skip，17个新测试包含在403内，UUID 1d0ead7b-fa73-402b-a2b2-195f81cf0099。

测试后手动修改仅 materials 的非Unix测试夹具，再由 scoped fix 删除 state.rs 的未用 Decoder 导入，最后 fmt。非Unix修改不能称格式变化，Linux403不覆盖其 cfg。POST_FIX→FINAL 已逐72个残留差异、213个尾逗号和2个宏上下文静审；保留原诊断和两份审阅，不扩大归一化，不将静态结论称重新编译或后测。

根代理报告最终26文件已发布为 daf747f89c32a3937db88c599522ef5842b191f0 / 971caa665985ffe346616a2023078ec9b2b28494。收档器不查询Git或改refs，不把该出版身份覆盖原测试基线。Final source index逐个核26 overlay与11 inherited A的真实留存SHA及Git blob。

## 2. 唯一允许的读取

PACK_INPUTS_V1.json列出16个精确原件目录、5个本收档静态文件和13个精确h作业。目录只限旧/新源码冻结、既存准备/观察/apply/fix/fmt/格式审阅；不遍历活动worktree、共享target、其他jobs或正式study。源文件只从已保留的TESTED/POST_FIX/FINAL快照读取。

13作业逐一核request/exit/witness的固定SHA、job/nonce/digest、原exit、时间与完整stdout/stderr。启动记录与原日志一并封存；coordination lock文件不读。失败101/1不改成0，不把重复digest当同一job。准备阶段不在这13个ID中的h控制不作独立重建声称，其已有保留metadata仍收录。

完整parent frontier只是原JSONL字节，不是18485个parent源码文件字节包。所有原JSON含ns直接按bytes入包，不经JS解析重写。

## 3. 资源和算法

精确解释器 /usr/bin/python3.14，7477160B，SHA52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。固定 -I -S -B -X pycache_prefix=/dev/null；脚本核真实flags与prefix，不导入其他本项目模块。self/input SHA由argv绑定。

拟h限额600s、1GiB、CPU100%、nice15、无网络，内部原单调时钟540s。所有读取逐块1MiB、单原件≤32MiB、原件总字节≤512MiB、最多4096成员/2048目录/深度24；上限是拒绝条件，不预填实际规模。目录迭代与元数据列表有显式条目上限。

新输出目录必须不存在；所有文件create-only且fsync文件及直接父目录。只接受无symlink祖先、regular且nlink=1的输入。每个输入保留dev/inode/mode/uid/gid/size/mtime_ns/ctime_ns，读取前后均核，SHA与Git blob逐块算。记录观察前后全部选定名字与字节身份；这是顺序静态观察，不是攻击性文件系统或掉电原子快照证明。

gzip tar上限64MiB；整个新输出上限192MiB。tar流式写，每成员清理writer.members；读取使用Python3.14 stream=True，逐成员重开真实原件逐字节比较并核SHA/大小/模式/顺序，保留manifest。原件重新完整扫描并核前后集合、stat、SHA相同后才给PASS。

archive按480000B拆分，分片逐字节回读并核重组总SHA，提供每片SHA和Git blob，不在收档器中上传。原件清单/逐member清单/前后身份/13job摘要/最终37源索引/排除范围及分片清单均可读。包内四个新控制文件与原件分开标记；归档自身和最终收档回执不能自包含。

## 4. 失败与终态

任何上限、原件身份、日志完整性、源范围或逐member比对失败立即停止，保留partial、失败类型/栈和实际输出目录元数据。不删除、不重试、不恢复旧源。若外部kill使失败回执未写，仍保留h原终态与partial，不能追认完整收档。

内部PASS仍需根代理读取原h权威exit0、完整日志和PACK_RESULT后接收。最终回执fsync/print/exit尾部另记，不称自计量闭合。收档新h的runtime只能在终态后另收；本包不预填其future hash。

旧科学active/CPU/RSS/IO缺测仍null，20277ms只是原full监督进程实时时跨度；嵌套测量不相加。本收档没有新增科学执行，不能赋予未执行native21、Windows分支或后fmt源码新的资格。

## 5. 执行与交付

脚本 /home/alex/work/cell-fcf2-mem-credit-owner-complete-packer-static-20261224-v1/pack_owner_v1.py；输入、计划与STATIC_FREEZE同目录。输出 /home/alex/work/cell-fcf2-mem-credit-owner-complete-delivery-20261224-v1。原方案 EVIDENCE_PACKAGE_PLAN_V5.json 未改，其future null保留；本输入另绑定全部实际结果。根代理唯一审阅、派发及出版。

# v3 固定入口交付

45运行payload与1份freeze已停写；32件原v2文本及blob不变，10旧目标显式修订，3新增payload为两Rust候选和memory overlay。
完整46件装配图指向全新v3/source_v1；Root可复用既有create-only逐字物化器，不新增owner。
NORMAL_REF_REUSE给出32个已找到的普通ref路径；两大Rust整源直接复用已审候选blob，Root在正常代码路径按120行literal差分发表后回读。
余新runtime来源和支持patch只由Root发表；此索引不把孤立blob称已正常分支发表。

## 精确变更
原7Python的逐字差分保留；finish、原borrow/runtime/profile函数、原ownercommand（除命令帽7到8）经文本比较一致。
新输入只接已闭合v2失败、两个memory源码overlay及新独立路径；原缓存、lock、默认features、工具/owner门保持。
每次磁盘sample现在四根全计，原8GiB aggregate/6GiB new/8GiB free和600/540/580秒未增。
proc候选正是已交BatchA 7265B/f23807e8…，没有在本整合中重写；独立六例fixture另在3c9bcaee…清单。

## 待Root动作
先完成独立源码审阅与普通ref字节回读；是否先执行六例fixture由Root排定。
按MATERIALIZATION_MAP物化46件，随后把当前freeze填入BUILD_AUTH.template的null字段，写新transport。
REQUESTS只有最后actual-auth SHA尚待Root填；所有历史H、result、manifest已有确定值。
唯一build请求的实际17项和8命令均未运行，失败/unknown不能由旧8例、旧finish5例或权限fixture代替。

## 明确边界
全UID cwd可读从未证明旧根无写者；新增unknown只改变诊断覆盖范围，相关unit/cgroup和已见旧cwd仍拒绝。
固定内容只读、各文件SHA及稳定身份、旧树/缓存首末和新独立根才是复制内容门。
没有物理模型、AD、HIA全函数、physical MAC、decoder完成或全policy law的新增通过声明。
所有创建只限不可变Git blob，均完整回读；无H/hostwrite/ref/安装/import/AST/Cargo。

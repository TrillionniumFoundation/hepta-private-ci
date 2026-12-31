# current448 desktop 独立正常门后继

SOURCE_ONLY。固定 448fe039f928f3c9b73accf0b7e037ba10d7cd70 / root tree d8e0c13fe5623a1a44d4e431abdac04f30c77096，24950物理blob、815363250B；16合同与原锁419881B/70491b899f28f76e53dc901c1263e1a028d5e2decebae9268ce5ff0650d67a23不变。

新独占 root：/data/ndu-current448-stdio-backend-282018-desktop-v1。repo、target、source、evidence 全在该 root，由 create-only 入口创建；任何已存在 root 都拒绝。/data父目录必须当前UID拥有、非group/world writable、真实目录；exec/rw和16GiB余量每阶段实际再核。资源1 build job / CPU100 / MemoryMax4GiB不变。只读实际为/data可用229915521024B、MemAvailable33413402624B；这不是持续资源保留。

唯一 PREPARE key：ndu-current448-stdio-backend-282018-desktop-v1-prepare。使用 /usr/bin/python3 -I -B -c 原source + cfgSHA；完整request在H_REQUEST.PREPARE.json，未派发。准备仅正常 git init→official origin https://github.com/TrillionniumFoundation/hepta-private-ci.git 的固定448 depth=1 HTTP/1.1 fetch→detach checkout→fsck→全物理OID/type/mode/size/manifest验证；不使用 sparse、filter、alternates，不从旧dirty工作树复制，不读取导出凭据。旧b336及任何旧 target 不触碰。

原五门：just test -p codex-app-server-transport (7200) → just test -p codex-backend-client (7200) → just fix -p codex-app-server-transport (3600) → just fix -p codex-backend-client (3600) → just fmt (900)。原flags、profile、retry、lock、sandbox均不变；前门失败不得继续。各门前后仍由完整source/directory/contract身份、真实H0/full/durable/双EOF和archive原件接合。FIX/FMT后不自动重测。

6个owner模块完整交付，其中5个文件31行最小变化：两个launcher root-parent/basename；OWNER与binder host；host admission三工具版本/Node与PATH/nextest help；PREPARE额外只读just --summary。evidence_io完全原字。完整before/final/patch俱在；未改任何Rust生产源。新版本必要是ROG当前盘不足，不覆盖ROG v1历史unknown/fence或v2 H1磁盘拒绝；旧156/fca API与b336 capacity仍独立。

PREPARE1800/body1650/capture1790，before/after600/body480/capture590；单命令log cap8MiB、96成员/64MiB请求、单件16MiB、archive32MiB及roundtrip原合同不变。新正常门仍direct H，元数据不会偷走门的7200等窗口。H原start与发出的request必须核完整env/resource/digest；binder内env_keys不是环境值的独立证明。原status nonce只私有保留，普通Git只留非私有投影/原pin。

当前只有文本/来源/pin/request静态接合；Python AST未执行，Rust编译与测试0。需Root全文审后才推进唯一新PREPARE。出现新unknown只能观察原identity，不换key追绿。本包不宣称解决源码认证、依赖下载、原生资产或测试失败，失败将原件保留。

## 根复核补充

根节点已完成原模块、配置、完整 stdin、六源码与原五门接合。其随后正常 host_health 实读为 ssh_failed；该观察不能当作已成功派发 PREPARE。
恢复正常 authenticated/reachable 连通后才使用冻结的新 PREPARE 身份；任何 unknown 都只观察原身份，不重放追绿。

# Worker v12：当前根精确绑定、保留v11失败与原40项

## 1. 状态和唯一变化

本包是 source-only 后继。作者没有启动 H、Cargo、AST/import、模型或宿主写入，也没有改 Git ref。Root 唯一物化、授权、派发和收尾。v12 的 H、编译结果和案例结果均为空。

原40项为 profile6、borrow4、runtime4、memory3、audio23，总10个原 Owner 命令。本轮全部重新运行，不能把任何历史 PASS 计入。encoder completion 的8项及薄 caller4项明确不在本树；不得拉取最新研究 HEAD 扩大范围。

原 v9 H 1a2ad708b9a-d253-26c75 是 exit1：六 profile PASS，worker compile返回101，其余34未运行，四项 cache/disk关闭失败。全部13原件4319214 B在准入与关闭各完整读一次，pin及当时metadata保留。后来的成功隔离不能改写 v9。

## 2. 实际隔离证据与本次元数据

隔离 r2 的真实 H 1a2adadcc24-d253-27436 / ef7dfcd9ad402ca29e46e563e63110da0bf4426acab643b896707cf40466be0f 已 exit0、complete/durable/terminal_confirmed、双EOF。完整原结果发布在7f3002bc4ed32df707782f8e9a9bea9319727ce0。

RESULT38830 B / c45c03ad09c8c71d658bc9f64b448e3ad44f21d67e03db8b173a389a601dedf2，MANIFEST273 B / 381f951c88582e60a1369ae788174161ee7c92771ede996c22b414c4c9456f64，JOURNAL34616 B / 94e8e6e307acf754bd4a8171ac85621f446574198788050a72b4f77b4fb86a2d。

新 helper 消费原 RESULT/MF/JOURNAL/AUTH/freeze/两源码，共7件、每遍104806 B；两遍完整身份与metadata相同。核30项真实步骤及62个按序、已fsync记录，Root原AUTH范围、原来源首末和全部六名 after pin。它不重新执行隔离。

A/B/C三个已知任务cache的两名分别属于新inode33818481/58636582/40782825，每组nlink2且三组相异；各payload30241817 B、SHA e99fa02d528f1a44d1e371af92cd63c149ead8952a7146ab6bd539c6e8cf2dab。旧inode57965134的17→11链接变化是原修复事实，未知11个名字未被访问或修改。旧payload未写。

本轮入口保存六名当前metadata及xattr再比较实际修复后的精确记录；第一次失败也保留已观察的全部六名。内容仍由原1278 owned、原2268输入、warm2268输入及固定10对完整SHA/nlink门核验，不能用metadata代替内容。

WorkerDisk在本次第一次完整扫描建立当前 retained metadata 基线，之后所有样本必须相等。旧 v9/v6 失败的 digest、净变动和不能定位的路径仍是历史字段；不得把当前基线写回旧RESULT，也不声称隔离本身已经建立本轮基线。

## 3. 固定路径与树

新source/transport/output仅在 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v12。checkout、Cargo home、target仍为v6的原canonical路径；零整树复制、零新cache复制、零GET。

原commit仍是3681dd297fe6b30b1bd27ca13b20e4d78c5ab655，原.cargo/codex-rs选择、全部既有overlay及Cargo.lock保持。warm_state读取旧完整10460/110331776 B表，结合v9真实已安装的docs/modules/MODULES.json，组成实际当前10461/110391893 B表，然后完整核整树。

MODULES原60117 B / be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5，原Git blob e4a5965a06b0af917130bd929158e714684a91bc。此文件和父目录已经存在，本轮仅读，不再create，不把它当新资源安装。

唯一新native源码变化是codex-rs/hepta-infer-worker-host/tests/generation_execution/observed_path_tests.rs。在唯一的GenerationOwnerTraceGapV1 as Gap导入之后插入use pretty_assertions::assert_eq;，严格+34 B：
- 旧6776 B / e2ea5a4f9d9de3b6414240b12478db81bc8f73ff75cbff2d4efdbaa1e29a8fa2；
- 新6810 B / e59078f53ce239d8d9ad4ea12f1fbca636ce3584c3c94ac2685bd9a07fdfea87；
- 固定新blob10b599e67c64c214c29041564e020f4e038c1759，已发表生产提交81e3828dcd4a014c18c9643e9c709fd139defed9。

写入顺序：全部修复准入及原cache首遍 → 全10461当前树核 → 原宏文件和新源码完整字节/唯一literal核 → 新output保存原6776 B备份并读回 → 同一目标父目录exclusive临时文件 → 原mode/uid/gid/nlink1、原目标stamp核 → 单次replace → 父目录fsync → 新完整pin/metadata → 全10461/110391927 B整树核 → 新PATCHED_TREE_MANIFEST保存读回。

rename可能改变ctime，因此新文件按真实rename后stamp固定，最后必须逐项相等；不把临时文件的旧ctime硬套到新名字。前置stat不是原子CAS；仍保留外部未知writer范围。失败保留备份、临时/目标状态、已完成写入与第一异常，不自动回滚或第二次派发。若replace已发生而随后门失败，也不能重复本run。

原 PROFILE_OVERLAY/WRAPPER_BINDINGS的旧6776 pin保留为历史冷复制关系；本轮不调用copy_parent。当前完整10461表由compile_resources显式更新为6810，不能把新字节说成旧字节相同。原 generation_execution 根及所有测试名称不变。

## 4. Cargo、缓存关闭与进程范围

主调用图没有worker_cache_reuse.prepare或copy_parent；原prepare函数本身使用xb字节复制而非os.link，但未调用不能作为Cargo内部行为的证明。

实际Cargo仍使用原--locked --offline、原default features、同一CARGO_HOME/target和工具链。offline不证明不会新增本地hardlink，也不证明所有已有object的完整来源。因此修复before nlink2不推出after nlink2；所有原full SHA/当前metadata/固定pair/nlink2关闭门必须真实再过。

关闭阶段先再次保存六名观察，再走原三套cache全内容门。如果Cargo新增未知别名，nlink或metadata门仍失败、不扩大白名单；保留真实已完成compile/test和原receipt，最终passed=false。本包不预判是否会再出现这种变化，也不猜35个宏错误以外的编译结果。

原两次有限/proc观察纳入新增v9和修复H，共10个固定unit/root；PID4096、entry8192、每次10 s以及字节帽不变。cwd权限拒绝仍为unknown/coverage incomplete；不读env/cmdline、不kill，不将这些观察称为全机无writer证明。

## 5. 顺序、关闭和运行库

BUILD_AUTH仅由Root填本source_freeze_sha256；v9失败与实际repair的所有字段均已固定，不预填任何v12成功。只有完整准入返回后才进入宏写入及编译。

原 historical_compiler 和实际诊断六原件仍由未改compiler_epoch消费，原97行profile reader、44叶差重建、HOST_RUNTIME_EPOCH的v8消费schema保持；仅new_root和历史v9状态更新。本次before/after返回的完整对象先保存，再比较全部metadata/bytes/SHA/alias。任何变化继续拒绝。

原Owner的生命周期、进程组/wait/ECHILD、双EOF、expected-nonzero规则、receipt字节等同与JSON finish完全不改。原十命令/40案例块逐字相同，memory/audio消费同一次真实lib-test，integration和rlib各自验身份。

无论主段是否失败，已开始的来源、实际v9/repair证据、原树/新树、runtime、cache、warm受保护证据、AUTH、已执行artifact与disk关闭均按原close_check记录；首错和cleanup错误分列。新输出继续完整写入/读回/最终manifest核，不能用只看stdout替代。

## 6. 有限费用与输出

| 量 | 上限 |
| --- | ---: |
| H / work / final秒 | 1800 / 1680 / 1760 |
| 两Cargo共享秒 | 1500 |
| 内存 / CPU | 4 GiB / 200% |
| Python读取 / 调用 | 8 GiB / 200000 |
| Python写入 | 1 GiB |
| 累计JSON metadata / 总输出 / 文件 | 8 MiB / 1 GiB / 256 |
| bootstrap返回字节 / 读取 | 4 MiB / 64 |
| 全根总量 / 活动v6+v12 / 事前free | 20 GiB / 12 GiB / 12 GiB |
| 完整扫描尝试 / 每根目录 / entries | 600 / 30000 / 100000 |

磁盘现在完整覆盖原assets、v1–v5、v7–v11、一个修复证据根、活动v6及新v12，共14根。仅增加真实纳入计量的域，数值帽不增；扫描仍非原子配额。Root在本H期间不要向已固定repair或retained证据根写入新归档。

运行payload62+freeze1=63，bootstrap另读原7723 B Owner，总64；外部固定新增v11两原件为60项，source+freeze+external共123。只物化新63文件和新AUTH，不复制旧树或缓存。小文件原1 MiB、bootstrap4 MiB限制保持。

原 helper 的v9完整原件两遍8638428 B，r2七件两遍209612 B，原合计8848040 B；v11曾新增v10/观察四件与r3七件，两轮791064 B，原总计9639104 B；读EOF调用同原reader计入，失败部分不抹除。六名当前metadata/xattr观察不另做30 MB payload重复读取，原cache gate仍完整读。

新宏写入为6776 B备份+6810 B临时文件；同目录replace不产生第三份内容副本。新整树扫描110391927 B、完整树manifest及其读回/最终inventory都计原IO。MODULES本轮写入0。源码/readback/完整日志/动态profile均继续原总帽，不因局部预计小而免账。

按v9真实2,428,670 B结果结构，把三套未完成after记录替换成其完整before形状，只是静态大小估计，得到4,494,071 B；新树manifest按原compact格式预计1,782,434 B，合计6,276,505 B。该数只是父v10的历史结构估计，不含本轮新增证据；这不是v12结果，也不是覆盖未来命令receipt/错误字符串的完整上界。剩余字段仍由原8 MiB累计预留门决定；超帽必须失败，不能丢记录伪成成功。

## 7. 可报告结论

成功必须同时具备真实exit0完整终态、40精确当前PASS、10闭合receipt、完整10461树及严格runtime/source/cache/repair/retained首末、原总帽内完整新输出。任一未闭合都只能保留部分事实。

本包不会改变NDU训练、LP、物理endpoint、共享网络/decoder执行的结论。原40即使通过，也只是这里固定的worker/Rust/文件协议资格。

## 沿用 v11 已核 v10 / r3 完整实际来源

v10 原 H 1a2add19e00-d253-27838 / a4bd694375c7979e1b7fa7c7479592ba77c04923fae08fd127b246eec52c3914 为 exit1、0commands/0cases；原121来源首末相同。第六rules pack准入失败，warm与宏未开始；原RESULT252508 B/9da44320571710efb9bbda99f28a5383c9d3a40877cc0bab37a46ccaf0e75e91与MF119 B/0e7099a2f5d7d0770ea37572d694fc2fa4d094cb9c8fdcb6c20363b15d6f9921全部固定。

完整60名字观察H 1a2add65f7e-d253-278b6及唯一primary完整SHA记录按原字节首末读取。27对metadata原来已合格；只三对rules pack的六个名字共享nlink17。这是原观察，不能拿它代替本轮三套cache全内容/链接检查。

r3 H 1a2adec04af-d253-27b47 / fae9a065696ca5871a1e61e19608dff1588a26e7cd2b302ac538533f5e281eee 已整数0、完整/持久/terminal与427/0双EOF。结果37547 B/5af196c77fd9ac57a819fd5d3a6499c84bd8ed9bc610a5b3060ea1c27c01cf83，日志35300 B/a712eb90c6be2d781308ae3941aacab64e5e311d038903978da932272a21c03e，MF273 B/570ef593a8a079a01c27f942b6f7a91ea9243e215a63f33176f0b506e9cea39e。

AUTH内source_publication是6fb484173dd9c149f4b3ee0ac120551622605b51；AUTH本身发布于b0067dfdea3b2b49fb2368a8ab37467aaa8215a3；实际结果发布于fc08f47f50ba53a861d96fb34e7895c53059ad01，三个身份不混用。

rules payload41746216 B/e984cecea946c99e347e59f5d105bdf6d9ba1de23e67e97560fdc427ca676558。新三inode34019637/58636583/40783680每2链接；旧57965159由17降11、payload不变，未知11别名未动。

新rules_repair消费完整7原件、30步/62日志和10 producer输入首末，先保存六名当前metadata/xattr再比较；r2与r3独立两轮。它不复制或修复任何cache，也不证明外部writer不存在。v11曾新增的两精确历史unit是v10和r3，/proc原unknown-cwd语义及所有帽不变。

原native测试文件6776 B尚待唯一+34字节修复。v12所有40项仍须本次通过；原缓存修复H0不计为worker资格。完整成功前，thin4/encoder8/真实音频模型仍不在本合同。

## v12仅修正当前root接线，原失败完整保留
v11实际H 1a2ae1653c2-d253-28017退出1，0commands/0cases；原RESULT1232451B/SHA08579b7f8a1993da4d0ce187bdcc245106522402b4c8088d1fda70a525a7aa50及MF120B/8bfc95e23680cc7ab9f15fc70d58a9c969e926ef18ad8b9a00b480453428d83c固定、完整读取并分别首末核验。只在新RESULT保存每轮至多8192B的紧凑事实与两文件完整pin/metadata，不嵌入原RESULT正文。
确定原错误为HOST_RUNTIME_EPOCH.json.new_root仍指v10，而v11的RUN_ROOT指v11。compiler_epoch第一门因此拒绝；六份epoch证据/当前97项profile snapshot/warm/macro均未由本程序开始。该事实不证明任何外部进程没有改变文件。
新HOST_RUNTIME_EPOCH是明确的新payload，仅new_root改为v12；旧诊断六件、44差异、97项完整内容/metadata、原historical actual_parent及消费者compiler_epoch全部保持。入口额外核SOURCE、RUN_ROOT、OUTPUT与freeze root/source_root/output_root相同，并核authority.current_paths的四字段；任何旧v10/v11当前root均拒绝。请求cwd/argv、map目标和该epoch root另以固定源逐字段静审，不以原字复用代替语义检查。
增加v11到retained磁盘域及精确unit/cwd观察域。完整磁盘13→14根（assets1、retained11、活动v6+v12），不增加20/12GiB或任何原资源帽；原历史group_absent=false及cwd unknown保持。r2/r3不重做，已知两组六名与全cache原门不改变。
v11两原件两轮显式读取新增2465142B；全局source_identities两轮亦新增2465142B，合计新增4930284B和8个完整文件EOF预约，仍计入原8GiB/200000读门。物化仍62payload+freeze=63文件，bootstrap64读/4MiB；外源58→60，总身份121→123。原Owner/40项/10命令、default features、Cargo.lock、warm v6树/cache/target均不改，thin4/encoder8仍不加入。

# P v10 显式元数据读集：完整静态枚举

**结论：445 个去重完整路径、5,728,332 B，低于原 8 MiB（8,388,608 B）输入门，余量 2,660,276 B。** ROOT 补收 prefix_00 后全部长度已定针；P 尚未执行，环境、解码、输出、时间、内存及 E64 准入仍分别 pending。

## 固定对象与方法

P=d803671691b91416f0c6ee7f7b22a0aa0fc53502；graph=b52f6bf55ac10d7b5944a970f6bfd664b8da8a53；closure=b5fe6f8ecaa0d33b985f7dfc033e1532f48b6af9；shim=64353e2e765ed8eadfe9422e7b4d08ff9e0f9542。
实际 receipt=63f7aedc1e90eff749b01a33ddcb898a7965483b；最终收件索引=88c760f06d287db2a0ce97046ed73f8342f501c7；已交实际元数据独审包=18c1176051f1a1dd1884a5288defd5983a855ac3。

静读完整固定 P/graph 与实际 metadata/history/parent definitions，按实际 verify_payload=None 支路手列读取点，再连接已收完整 receipt/evidence/object 的路径、字节与身份。自有 JS 仅作文本、整数、集合及原字哈希；没有 P/graph AST、import、候选执行、H 调用、媒体重哈希或 tree/ref 写入。事件表按类别排列，不假称实际运行时间序列。

## 互斥分组

| 分组 | 去重路径数 | 完整字节 |
| --- | ---: | ---: |
| assembly 的 receipt＋68 evidence 原件 | 69 | 972,935 |
| P source 根：closure、五科学源、candidate、lock、normal status | 9 | 122,804 |
| 原 plan、prefix receipt/十记录、metadata definition、旧 GET receipt | 14 | 290,819 |
| 22 个 producer/failed-parent 根下实际需要的元数据 | 353 | 4,341,774 |
| 合计 | 445 | 5,728,332 |

P source 根为 /home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v10/source。
同字节在不同完整路径仍分别计数；重复读同一完整路径不再增加 unique 字节。原件来源与每个读点全部列入 P_METADATA_READSET_STATIC.json。

原唯一未知 /home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-extents-20261218-v1/verify_01/prefix_00.json 已由 ROOT 正常收齐：746 B，SHA b02b836ca9ff6265f22564a16175051808c847abcf0afb6b74654bb1c7fb0ca6，Git44d244029245642ba6f96b22e18741a4c2bb917f；原 H 回执 fa494b361824c4e36832bd7361e393f95ae65358。version=2050:56816616:746:1797620804156241130:1797620804187441028。
我独立 Git 读取二者，原 text/EOF/bytes/SHA/Git 相符，并以保留完整大整数 token 的解析核等 prefix receipt 对应行。没有从 JSON 重序列化或 ASM 残差伪造原身份。
补收前的保守上界 5,743,970 B 和原清单84362398f29a846f18892ba31700a74915779258、检查024b4d693d7e30530b7fd08390f11c40514bd399保留为历史，不当最终精确值。

## selected part 与失败父记录的不同支路

P 配置 READ_PART_RECORDS=False。708 份选中 part_records 独立正文（1,245,416 B）不读；其完整行仍从 producer receipt 核对。parent_originals 的失败历史支路另外读取39份旧 part_records 正文，74个调用点，和前述708份路径不相交，不能一起省略。

copy_original 中103个 source/producer/helper/plan/prefix 副本读取点在 P 跳过，但八个 source.original.py 又从实际使用的 history/parent definitions 入口读取。因此真正排除95路径、5,629,340 B。六个 MiB recovery 的重复 parents/history 副本另排除103路径、1,313,697 B；真正父原件和绑定原字符串仍依原门读取。

ASM 图相对 P 共同图排除量为95＋708＋103＝906路径、8,188,453 B。成功选中的173份 canonical record 正文全部纳入；旧失败、未知历史及其成本不填零。

## 与 ASM 实际 meter 交叉核对

手列 ASM graph 分支的去重集合恰为1,271路径，全部精确长度合12,586,717 B；两者均与实际 receipt 对应字段一致。
P 与 ASM graph 共有365路径。P另需69个 assembly文件、九个 source根文件、plan、旧GET receipt，共80路径、1,330,068 B。
独立差账：12,586,717−8,188,453＋1,330,068＝5,728,332 B。

联合表共1,351路径及1,915个分组读取事件，仅为审阅清单，不是额外运行。补收前相同ASM已知总数的746B残差只作一致性线索；最终使用正常原件独立定针。

## 重复读取

metadata_read 按完整 canonical path 去重判断容量；每次调用仍累加调用次数和完整读取字节。成功路径在末尾recheck前有548次调用。
assembly_metadata 与全局 METADATA 是同一字典，因此末尾先重读全部445路径，再额外读receipt/candidate/lock三次及五科学源：548＋445＋8＝1,001次。
完整重复读取合14,218,044 B。这个数超过8MiB不违反unique容量门；它必须继续进入真实I/O/时间/资源观察，不能被去重抹去。

## 限制和数据验证

445路径的字节身份来自已保存原件或完整receipt中的原引用；清单明确来源，未冒领将全部1,351个引用文件独立下载一次。当前文件存在/版本不变及非symlink等仍须实际P读取核准，历史stat不构成租约。
shim、解释器/包/系统读取属于源码显式排除的scope，不由本8MiB计算覆盖。16视频总1,956,384,776 B，P前后两次完整散列预期读3,912,769,552 B，解码还会增加读取；本审查未读这些媒体。
固定source closure、normal-H来源前提、环境ABI/runtime lock、152文件/4MiB输出、600秒与内存预算、P/E及NDU结果均未由本容量结论代替。

最终自有数据检查2,784项通过，另保留最初未知prefix时的六个枚举器断言并标历史阶段。完整69业务原字已重新核UTF-8 bytes/SHA/Git；prefix00新增正常H原文亦核等。没有新科学运行或provider重派。

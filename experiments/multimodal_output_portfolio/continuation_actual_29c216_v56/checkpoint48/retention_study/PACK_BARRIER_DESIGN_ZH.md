# 保持 logical-write 屏障的 packing 后继：有限设计与证明边界

状态：独立 source/logic 设计，尚无 pack 实现、运行、吞吐测量或性能结论。原 bfd325 DS、217ade、89d4、571b 及现有 actual 均不改。原件来源和观察结论见 STATIC_AUDIT_ZH.md；本文件不把任何未 fsync 的写入标成 durable。

## 1. 选择的最小变化

采用**单个逻辑 `_write` 仍同步完成**的 append-only physical pack。logical name、raw bytes、SHA、CAS 压缩字节、entry/comparison、phase/sequence、graph alias 和 ACK 字段不变。变化只是一个逻辑文件落在 pack 的哪一段。一个 pack 只创建一次目录项，之后 append 仍每次 fsync 文件；这能减少 directory fsync 和文件创建次数，但没有证明当前任务因此加速。

新 profile 必须显式选择新 Store/physical facade 和对应独立 reader。不得全局 monkeypatch 原 `gh_io.write_file`，也不得偷偷替换原 loader 的完整源 pin。原父依赖保留原字，新存储模块、接口差异、source-before/after、normal、root review 和新 key 一并封装。

现阶段不选跨 capture group commit。原 single-worker 路径同步调用 `_write`：下一次写通常要等上次返回。只加一个“凑满64条”后台队列会死锁或退化为每条刷新；如果提前返回 provisional pin，则改变原 prefix 与 ACK 语义。

## 2. 候选格式和有限空间

下述是待实现的固定格式，不是已有产物：每 pack 最大128MiB，最多1024个（其中至少2个预留给异常关闭，正常顺序填装不得占用）。创建时 O_EXCL/O_NOFOLLOW/0600、同 owner、单链接，写64B header，fsync文件再fsync父目录，之后才允许任何 logical 写。所有目录与设备必须来自新 source-bound layout。

header 固定64B：magic8、version4、ordinal4、run-identity32、cap8、保留字段8；保留字段必须为0。frame 固定前缀86B：magic4、global-ordinal8、UTF8-name-length2、body-length8、body-SHA32、previous-frame-SHA32；再写最多512B的原逻辑名、原正文、32B完整 frame SHA。因此每逻辑成员额外至多630B。SHA 用作完整字节身份/误损检查；不增加或宣称新的对抗认证协议。

名字唯一、UTF8按字节限长、深度仍受原明示门约束。global ordinal 连续、name无重复、body长度严格、prev-frame链正确；不能让同一逻辑名覆盖、重试退款或映射到重叠 range。大于 pack 可用长度的单个逻辑文件仍走原式独立 loose 文件路径，受原单文件帽；不会拆开、改变或重新压缩其内容。

不用持久化900000行的第二份 JSON mapping：frame 带完整 logical name/pin，独立 scanner 可重建 mapping。最终 pack manifest 只列有限 pack/loose 的物理 pin/token、完整已核 prefix/尾部状态和 logical INDEX pin；原 logical INDEX/CAS 列表保留。进程内 mapping 额外内存仍需新实现给出上界，不能据此设计就声称6GiB足够。

对正常 next-fit 装箱，设可用容量 C=128MiB−64，各 frame 长度≤C；每相邻已关闭/下一 pack 的最终装入量之和>C，否则不需要滚动。因此非空 pack 数至多 floor(2S/C)+1（取更保守 ceiling 也可），S 是 pack 内所有 frame 的总长度。S≤48GiB+900000×630；这个上界不足800个正常 pack，低于1022，给两个异常 pack 留了余量。最大 loose 数也低于512，因为每个 loose 的原正文都超过 C−630，而原逻辑 evidence 正文总帽48GiB。正式实现必须在每次 reserve 时分别执行这些硬帽；不能只在成功结尾计算它们。

在原 logical body≤50GiB（48GiB evidence+2GiB run metadata）、≤900000 packed/loose evidence、≤256 metadata 的条件下，一条保守的成功物理 ZIP 上界是：

\[
50\,GiB+900000\cdot630+1024\cdot64
 +(1024+512+256)\cdot1172+98
 =54,256,257,058\;B<51\,GiB.
\]

余量504,575,966B。这里1172/98沿原 force-ZIP64/STORED 有限头部包络；pack 不依赖压缩节省空间。最多1792个物理成员，和原最多900256个 logical 成员明确分开。

这个式子是**条件性格式上界**，不是新全链容量准入。新增物理 manifest、失败控制文件必须计入已有2GiB/256元数据预留或另外扣明示预算；若放在包外而没有计入，上式不能使用。异常部分 frame 的预分配必须计入每次不可退款 reservation；不能反复失败产生多份未计数 pack。4KiB块舍入、inode、安装、保存 reader、frontier、新 source、日志、已有占用与同时存在的两片归档仍须在后继资源表全部重算。原 physical expanded≤50GiB 门必须改成经审定的新物理帽，同时继续独立保留原 logical≤50GiB 门；不能以旧字段冒充新含义。

## 3. `_write` 的返回规则

每次操作依次是：

1. 原 logical writer 先执行原唯一名称、file/bytes/final-reserve 门并不可退款；physical sink 再对 header/frame/loose/尾部控制记录做自己的不可退款 reserve。
2. 固定本次 pack、offset、frame ordinal，完整写入 frame 的全部字节。没有 pad、hole、overwrite 或后台未声明的第三份原件。
3. fsync 当前 pack fd。目录已经在首次创建时同步；append 没有新增目录项。文件大小和正文属于这次文件同步的范围。
4. 通过同一固定 fd/range 完整读取实际 frame 和原正文，核 length/SHA/EOF范围、原字及稳定身份。不能直接比较仍在内存的待写 buffer 来代替读回。
5. 原逻辑 `_write` 才可登记 committed 并返回原 logical pin。CAS 后续的解压EOF/原 raw 比较、entry后的原图比较与 comparison保存依旧照常执行。

单pack同一时刻仅一个 writer。读取一个已完成 range 时，只允许精确记录的后续 append 使全文件size/mtime增长；dev/inode/type/owner/nlink不变，旧 range 的完整字节仍重核。关闭后的 pack 要求 full token 稳定，不能把“活跃可追加”规则扩到关闭输入或旧归档。

原 capture ACK 仍在 entry 已耐久、原比较完成、comparison已耐久之后返回。重复 candidate 先比较持久旧 graph 的原分支保持，不改为先新建entry。原 `dense_tuple_original_words_compared_before_ACK`、alias 和 source/owner/W/type字段全部原式保留。

## 4. 失败、崩溃与完整 prefix

只要 reserve、write、fsync、readback 任一步失败，就不返回该次成功 pin/ACK，且不得退款。当前 pack 立即 quarantine，不 truncate、不补写覆盖其破损尾部；全部已观察字节作为失败原件保留。关闭只能使用独立预留的新 pack/loose 控制文件，写完整错误、planned/actual长度、最后已成功 barrier的进程内记录、所有先前 logical pin 和物理 prefix pin。

注意：**磁盘上恰有完整 frame 或 commit标记，不等于已证明 fsync 返回过。** crash 后不能仅从内容看起来完整就重新发 ACK或把未完成调用升格成功。本设计不自动恢复/续跑崩溃任务。正常返回的保证来自已审代码次序和实际完成记录；强制终止时只保留已证明/已返回的前缀，未知尾部明确 unknown。最终成功manifest必须在所有 pack/loose完整核验、关闭以及logical INDEX完成后 create-only/fsync，再允许整体成功receipt。

如果 fsync 自身失败，系统不能保证新尾部耐久。本稿不以紧接着的一次普通读回补造耐久证明，也不以 saved reader 看到字节即改判原失败。原 hard deadline 到时只保证此前完成的屏障，不保证还能完整写出failure ZIP。新的 close 路径和峰值必须覆盖这种失败，不能仅测成功路径。

## 5. 真正的 ABI 改动范围

| 源/函数 | 不能改变的内容 | 必须新增的具名实现 |
|---|---|---|
| ds_retention.Store._write/blob/emit_part | 原逻辑字节、压缩参数、非退款、committed时点 | PackSink.publish；logical与physical两本账 |
| hl_retention.RetainedView.raw/load_part/graph | 原 compressed/raw SHA、EOF、原类型graph | 新显式继承/适配的logical range读取；禁止改全局io |
| ds_retention.Store.readback_all | 全entry/stencil/dense/materialize/INDEX核验 | 所有直接物理路径读改走同一受限logical facade |
| ds_segmented_close与归档生成 | 同35GiB/16GiB物理分段、whole SHA/CRC/EOF | 只归档physical packs/loose/meta，logical manifest另列 |
| dsr_archive.SegmentedArchive | 固定两片完整读取、EOCD、物理成员CRC | PhysicalArchive＋独立PackLogicalArchive；各自infos/hashes |
| dsr_retained.Retained | 原CAS/entry/ACK/alias/typed语义 | 只接已完整扫描准入的logical raw/json/info接口 |
| dsr_pipeline/dsr_storage | 全RESULT/source/normal/typed ACK和资源联接 | receipt physical count与logical count分开；不再直接令二者相等 |

尤其旧 `dsr_archive` 要求展开≤50GiB且每个 physical ZIP member直接就是一个原逻辑文件；旧 `dsr_storage.accounting` 要 reserved==committed==这些member的总和。新pack若只在raw(name)加一个range lookup而不改这两门，必有语义/ABI错误。不得删除原门；应由新profile同时证明 physical完整关闭和原logical完整关闭，并把旧门值映射到明确的logical列表。

## 6. fsync 成本与 group commit 的适用性

将成功原逻辑写分为 Fp（pack）和 Fl（loose），P为新pack数，D'为新目录，K为新增单独同步的控制文件。若关闭不再chmod/改header，也不重复写seal，则候选fsync计数为：

\[
C_{pack}=F_p+2F_l+2P+2D'+2K.
\]

原式是2(Fp+Fl)+2D。因此主要可省 Fp 次每文件的目录同步，代价是header创建、frame hash/range parse和新增控制。数据本身的每次file fsync仍在；完整压缩/解压/原图比较仍在。既有12141观察不是Fp/N/P测量，因此没有实际节省百分比或时间倍数。

真正可以共享fsync的情形是多个**已经独立同时等待**的 `_write`：单writer顺序 append全部，在同一fsync返回后，对各自range完整读回，每个调用随后才返回。这样仍满足各调用“返回先于未来使用、返回时已同步”。但原DS单worker顺序依赖没有证明存在这样的并行请求；等待凑批必须有明确deadline且允许singletonflush。为制造批次而先返回/提前ACK、不保存失败中间CAS，都会改变原合同。

先做严格per-write pack能隔离“目录项/文件数”效应。若未来要组批，必须另版证明并发owner/sequence/预算/失败prefix，而不是把新批处理叫作旧逐调用耐久不变。

## 7. 最小后继与有限实验合同

下一实际可审版本应先是独立 byte-only 原型，不 import DS模型/reader、不调用 HIA/native/codec：输入是固定已登记 logical-name/body/调用次序/注入故障表；原gh_io完整最小依赖和新PackSink分别写同一份不可变 transcript。不得拿两次fresh科学run因新owner/profile产生的不同字节假称全字同一。

建议固定16个模拟capture形状、每个≤32个CAS、单正文≤2MiB、全部固定正文≤8MiB；最多549个逻辑写（含4 stencil和1INDEX）。这些是byte fixture，不制造真实科学ACK。在专用小容量测试格式下覆盖滚动/空尾/大loose，不改变未来生产128MiB字面量。四类失败点至少覆盖：写frame中途、完整frame但fsync前、fsync失败、完成屏障后comparison失败。各失败fixture/前缀预先限在1MiB以内；异常都保存全部已写prefix，不强行把不可模拟的电源损坏等同于Python异常注入。注入方法及其与原baseline的差异必须在原型源码中独立列出，不能把instrumented异常路径称作真实设备断电测试。

每一路完整逻辑名称/字节/顺序/返回pin/可返回ACK条件必须相等；比较文件与目录fsync**实际调用计数**、完整raw读回、CPU/wall分项。成功与失败分别报告；性能结果只属于该固定byte transcript和当次设备，不声称DS整体加速。

有限资源建议：一个CPU、CPU30/45、AS256MiB、work90+close30=120绝对秒、normal150；全部原型物理占用≤128MiB。两路成功原字≤16MiB，4类×2路失败prefix≤8MiB，frame/源/控制与所有日志另预留8MiB，原始输出≤32MiB；如再封完整一次ZIP，给40MiB，连同独立8MiB输入仍≤80MiB，余量留异常关闭。不得重复创建额外整档。新数据量门和原gh_io完整依赖尚须在实现时固定；此处没有可派发normal、没有原型源码、没有预填root flags或actual。

若小原型确实省去目录同步且完整prefix关系通过，才准备新科学存储profile及其独立reader、全链资源/源资格。当前正在运行的DS不受任何修改、暂停、kill或重跑。


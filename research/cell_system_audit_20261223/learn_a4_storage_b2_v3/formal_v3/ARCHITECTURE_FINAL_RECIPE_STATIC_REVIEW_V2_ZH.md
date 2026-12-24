# B2 V3 最终配方、生成器及 curator binder：独立静态审阅 V2

## 结论

**GO_STATIC_WITH_LIMITS，未发现阻断本次固定输入连接的静态错误。** 本结论不授权正式研究。根代理仍须单独写入真实 curator GO，核实际 binder 输出与最终 inputs SHA，再写 study GO，使用冻结的一次性请求。

继承20文件核心消费者审阅 V1（ARCHITECTURE_CONTRACT_STATIC_REVIEW_V1_ZH.md，7811 B，cbdef1a3c9471450b4359eda725964e9b697540ffc087b254d9636dd59c1022a），本轮完整读取生成器、binder、原/新 recipe、原/新 GO 模板与 plan、资产及历史增量。两 host 的原始 BEGIN/RESULT/TERMINAL/OBSERVED/GO 和保留的 h 终态也已读取。另核固定 Python 路径构造和实际 A2 的 Rust owned/issuer 源。

本轮0候选 import、0资格/正式study、0Reader/native、0Git ref修改。只有已有原件读取、JSON比较和报告写入；不把88文件清单称作88文件全文重审，也没有读取正式数据载荷。

## 1. 最终身份与差分

| 文件 | 字节 | SHA256 |
|---|---:|---|
| FORMAL_INPUT_RECIPE_B2_V3.json | 9815 | dc66c2bd514b743bea0ac02bb99f0c1c6bca67b7562d3da844c17b049ab68924 |
| HISTORICAL_COST_INVENTORY_B2_V3.json | 6809 | c7410ade876d81d6c61d5354e37395fc036a1f87cd1953a096cb1a1b3d9e955b |
| FORMAL_PLAN_B2_V3.json | 5342 | 850593ed68be49ea391bde03277d8ec79514ee087389cf8fe9ca89207d60468d |
| freeze_recipe_v3.py | 12321 | be1016b7995835e8fb78d0950b18d68a7ab9dd69748088ab7c4ed84b9d1d76fa |
| bind_root_curator_v3.py | 6217 | 0b68c4cd7a2448f930e771f2d30eb800b5480c30e468eb353d18f3cb93a8e9eb |

preview→final 的 config 只替换 historical_cost_inventory 的 path/bytes/SHA；外围状态变更、移除已完成的预冻结历史替换说明，并加入实际 metadata scope。curator_catalog_request.go 仍是 null，其他 config 全相等。

生成器只导入标准库，检查固定原件、实际两stage身份及88源前后hash。它没有科学调用，也没有执行curator或study。逐文件以xb/create-only和fsync写出，异常留FAILURE；这不构成整个多文件事务，部分文件存在不能替代最终冻结回执及权威终态。实际生成输出已读取并做字段比较，本审未运行生成器。

## 2. 原租约、科学条件与资产

新study目录为 /home/qian-qi/hepta-cell-fcf2-learn-a4-b2-study-20261223-v3，transport为 /home/qian-qi/a4b2v3，study_id为 fcf2-har-b2-v3-20261223。新唯一请求key为 cell-fcf2-a4-b2-v3-fixed-har-study-20261223。入口、inputs、study GO及cwd均指新根；旧目录只保留为历史/已资格依赖。

实读旧B1 inputs及旧B2 recipe后核实，租约两端整数始终为1798079398968与1798338598968 ms，差259200000 ms，即原72小时，没有重新授予72小时。GO模板仍禁止续期。

12项复制的origin与destination bytes/SHA全同，总73,742,541 B；16个role pin与config角色投影完全一致。目标记录仍明确是未来materialization计划。固定A2 source636b7b3f…及ELF616fe5a9…、两个HIA库、编码器、normalizer、父资格及原failure身份都保留。当前6 CLI/17 Reader容量资格与父30 CLI/133 Reader分别处理，不混称。

56单元原顺序、每单元2代/112原终态、1200秒active/单元、512MiB retained、2GiB process tree、1024训练Reader/代、seeds/阈值/两库、共享normalizer及E释放条件均未改。外层67260秒、1 CPU、nice15与原线程环境也未改。source manifest c9f9a920…仍是88成员；已审六模块消费者改动没有在本次recipe冻结中再改。

## 3. 两stage实际原件连接

两host十份 BEGIN/RESULT/TERMINAL/OBSERVED/GO 都从原路径读取，与62234 B的 IDENTITY_METADATA_ORIGINALS_V3.json 中 raw_utf8 逐字相等，size/SHA相符；另读两份保留h终态，job/nonce/exit0、无cancel/timeout/retry、complete/durable均一致。

| 阶段 | 原job | 原名册 | 本机已观测区间 |
|---|---|---:|---:|
| ROG profile3 | 1a2a684ce2c-d253-1881f | 3 | 59,725,890 ns |
| Pocket capacity5 | 1a2a6852cd9-d253-18828 | 5 | 74,098,763 ns |

R/T/O均PASS、顺序与固定plan一致，合计12个顶层调用引用；source_before/source_after相同，newReader/native均0。每边BEGIN、RESULT及末端记录保留本机原60秒deadline和CLOCK_MONOTONIC/boot/timens域，observed均在本机原截止内。

合计133,824,653 ns仅相加两段各自已测时长，没有跨host相减时钟。scope保留120秒累计内部reservation与180秒外部reservation；完整job、首probe之前解释器启动、最后instrumentation写出和physical-write bytes仍未知，不填0。这里核实际回执连接，不重新执行case或把元数据PASS扩成正式训练成功。

## 4. 历史失败不被抹去

prior_study_failure仍是B1原9550d9b4…pin。旧B2 job1a2a65d7544-d253-183b0权威exit1与2072 B失败范围原件已读：共享profile构造时停止，已知science1483332405 ns、metadata4647705 ns，origin至末次观测1487980110 ns；Reader/native0、learner E未释放。原件同时承认独立curator曾读V1/V2/E身份标签，不能称整个任务从未开E。

final history相对base仅追加真实metadata scope并替换原待终态状态，原B1/B2失败与历史引用保留；raw_to_result_complete仍false，历史总active及physical bytes仍null。资产表的NOT_EXECUTED at_asset_freeze只描述原冻结时点，后续PASS由新history原件说明，不改旧记录。

配方冻结回执里的15,794,326 ns仅为其自身回执写前的工程观察区间，不是全历史成本；不能把它用于补齐尚未测量部分。

## 5. Unix socket静态长度

invocations.py固定格式为 a2.a{arm-index}.s{seed-index}.g{generation}.{stage-code}.{slot-code}.{ordinal:03d}。既定域arm0..6、seed0..7、generation0..2均一位，stage/slot码最多两字符，ordinal≤255，operation允许格式上界21个ASCII字节。

新root为20字节，目录最多20+1+21=42字节，满足原目录长度≤72门。实际owned.rs限制1..64窗口，issuer.rs追加 /issuer-{index:03}.sock，index0..63，因此完整socket至多58字节。例如：

/home/qian-qi/a4b2v3/a2.a6.s7.g2.nu.sn.255/issuer-063.sock

这是源码允许格式上界，不声明该最大ordinal必在正式日程出现；未试绑socket或新增case。Rust owned/issuer从保留V9目录读取，但实际字节5b0c6b50…/c9741ddb…与当前容量A2 source636b同名条目逐hash相同。原guard未放宽，两新增根字符没有越界。

## 6. GO模板与binder

新study模板相对旧模板，所有source/accounting/storage、资产/历史、capacity目标路径及metadata/旧B2引用更新完整；没有遗留旧study或旧execution-inputs输出路径。旧host observation和依赖路径只是历史证据。模板仍TEMPLATE_REQUIRES_ROOT_WRITE，不是GO。

bind_root_curator_v3.py已全文读：固定recipe/plan/template/assets/history及88源；要求原租约此刻有效、两新输出不存在；实际curator GO必须从固定新路径读取，并校验传入SHA、schema、GO、source、curator-result、output、60秒、独立curator角色与0model/training。deepcopy后只把config.curator_catalog_request.go从null改为该pin，再还原该字段，要求整个config == original；list次序也在此比较内。

binder只给既定plan唯一inputs-SHA占位符换成实际值，并生成仍是TEMPLATE的ready文件。它不调用curator或study，source88前后再核；所有输出create-only。此审阅是binder源静审，未把其尚未执行的输出说成实测。根级真正study GO仍须绑定实际inputs及plan，不能复用模板当许可。

E隔离沿已审消费者：独立curator身份出口不是learner的E训练许可；learner需全56/112关闭、实际chain释放后才能E读。这里是应用合同与调用路径约束，不声称同账号任意代码不可绕过的OS隔离。

## 7. 执行前边界及审阅异常

根级实际写GO/dispatch前仍须核新目录不存在、原租约未过期、磁盘及原cgroup资源可用。plan中旧host/discovery是历史观察，不能替代freshness。实际绑定输出必须与此recipe唯一字段差分吻合；本报告不放宽源、预算或任何既定条件。

一次只读批请求误用了OBSERVED_CALLS.json，两host均返回INVALID_ARGUMENT且无部分内容；随后从固定metadata_runtime.py确认正式名称OBSERVED.json再读成功，记录另存。没有任何资格被重跑。

没有发现需要修改候选源码的确定阻断；保留的工作是根级实际授权与执行时验证，不是额外科学门槛。本片不能证明正式56单位效果、一般学习收益、生产部署或RSI。

# B37–B54 团队审计的最小正式接收清单

## 为什么此前只写候选

正式数字停在固定 1,793 / DD25 快照 1,795，依据是 ROOT 最后明确完成的 B36 正式回执，以及随后“未收到 ROOT 接受前不升级正式计数”的任务指令。没有发现仓库 AGENTS、技能或原项目协议要求 ROOT 重新逐字审阅全部团队源，也没有要求必须运行某个命名 receiver 才能确认团队审计。各批 FORMAL_PREDECESSOR 只是保存当时的已接受基线，不是新增工作门。

ROOT 已明确同意采用团队逐文件语义审阅、完整分段 ledger、原始字节身份与集合复核正式接收。本文只整理既有不可变对象；没有重新读审 900 个源码、没有重跑任何原 metadata receiver、没有执行项目/测试/科学/H、没有改 ref。所有新清单仅保存在 Git 对象，未宣称本地文件已经落盘。

## 1. 最小固定端点

ENDPOINT_PINS.json 保存完整 bytes/SHA256/Git 身份，关键对象如下：

| 用途 | 不可变 Git 身份 |
|---|---|
| 固定源码 commit / tree | `9b849ab60cb26677831b3fcac409317093e9585e` / `87bc796d1993c52fb13ebd1a45edd7b0cc446af2` |
| 固定全树 12,636 个文件目录 | `dd2065c4d76fe919e0f649046336ae1fd76b380a` |
| ROOT 已接受 B36 回执 | `ae801034864bc22fbda509ac240188d6e87338ab` |
| 原固定 1,793 路径覆盖 | `1a1f8f7c2d8dc8a9265536c6e6d5fa2db6c824f7` |
| 原 DD25 1,795 路径覆盖 | `31edc2796fcf30e8be8b74c820db8a22ce22f18d` |
| B54 类别勘误后的累计固定覆盖 | `3662a4dbd33fcb23be239020cffc942cff34192c` |
| B54 原 DEL；追加分类勘误 DEL | `3af2b6b829231673e797970de72703a06eb6e4ee`；`41c2a28230b3400e20746cd3f9a3009361ed7e7d` |
| DD25 四叶变更证明 | `290d327d44097f7da1f6ca7942a703872cadd311` |
| B54 累计 DD25 兼容映射 | `6d389f0bb98da3ca1c01e8674f14e5fb1ee59a17` |

BATCH_PINMAP.json 从全部 18 份正常完整获取的 DEL 提取 notes、完整 ledger、source manifest、range plan、拒绝/丢失历史、报告和恢复快照身份。SOURCE_BINDINGS_900.json 原样提取每批 50 个源的 path/blob/bytes/SHA256/lines，并记录对应 DEL。源字节本次没有重新获取或执行；既有 source pins 不因清单生成获得新阅读信用。

## 2. 每批语义凭据与分段凭据

| 批次 | 最终 author DEL | 逐文件 notes | 完整 range ledger |
|---|---|---|---|
| B37 | `4072f1a5c3a8b43bf5a25dc6b28dc44b8b8fc877` | `5b9a416379710fef738c8ad9afb133189b9816ed` | `444cab95998eda6e3cf446e187dbfef4cf618f6a` |
| B38 | `f687cf46a59801d03e9317ef0b7f9b29e4060025` | `90886de4afbf47a7ecfab24091696a1cee7c3ad1` | `9172bd7db1c7779dbd8ecd2664ce8f746b26e8df` |
| B39 | `6da77683c5975d4e902621056d79cc78a43454ef` | `3939bf66455de7f042b57f441833e568110b8faa` | `87bd233fadf2ea26305cb374f0bf101669273922` |
| B40 | `53796628ad687c93a412fffc9925310a805784b6` | `548a40d1894a4ab31f6b8b7e6f22814172b0811f` | `96ea665dd87311f3bbc27a1a82df200baa1d308a` |
| B41 | `7f8e5383d972623de9f31e39ecf975433401fcde` | `6d9007802ecc51185e67b8abb6a3fbce0b46ec0e` | `45ac023ab3b6178b6de279226b410716a90cb4e3` |
| B42 | `60b2e0e6cdda16cb1bf98cb4ba216c51c0abc844` | `00b5d4c68b941f55e8c896e25888d8da97e1541c` | `4681065bbcb1b7e4bb46dc9d8984ba211fdde3d6` |
| B43 | `b9535ac4d66814288dfcf138dfd23f5736dfce7d` | `7fcd4641e06b8e64ae6f06f3a5e09fd6c1dd76c2` | `195b17c3c8ca779a5e297ac1c83f811941bbac1d` |
| B44 | `db48feb866ceb1c035a4ee7f6cab17c8187b5bd6` | `2e6ddccc4a0c59052faeb1966b7e5dcf66000d52` | `848d0e33ed03f54d3dae67ea8643d4c77f988cbb` |
| B45 | `d1fe8adf050b12212aefda9e74f7393c357ee089` | `ef84c2ca5b1c1bc0e98fbb24f776b7c531faf7a2` | `3666aad5b571bd912c2d1a5663754b432b3da04c` |
| B46 | `f3aa3487c3c73b08975d6232d5242a49cc798ee1` | `4dd40a4bcfd9bc0d5361e4506d20677641520a0b` | `372180b839ca8f5f3eebb40440df2070aef5d146` |
| B47 | `05279ec4e409820cb688691abf8afd9b8f3ea865` | `0e56d0c4e3787eea770f8e7d14278e0b21fa954f` | `13873ba973009dfc842544bd37c478c8f6717af9` |
| B48 | `d7d2791b7aeaa0b1fece5c02504175c04835f2db` | `12591e8c787c19402f033664afc435bc9b6b731f` | `545ce0e08ed64eb12b667ae0d255ee43276d6087` |
| B49 | `a7a96cefc7e526b2e787333ae3df046108ea2400` | `f76eda4adef94ea6f97316c78ca9babeabdf797a` | `73800ab2cff5a433704f9dd1d63d56c5d66ec92d` |
| B50 | `2a9669e40cb3eb26e146542ce903f3ef81b180d8` | `0dc2bc69c3af84394e873f9583c6e7a33904f5e4` | `0c241d95afb6036b53b56d8aa5b066cef83afea2` |
| B51 | `25109f47d1f07997b0793a1590dde1f7754bb0b5` | `cb1e4bb24742dc43e68f4e9025cd447694dd6321` | `88a8f544d8a28b44a898d461316a53d11996bced` |
| B52 | `d70f5609b9dad70add70ab6c0b18cd0541f10979` | `efb769bbe0f0aead320a58c485e843f3a7784755` | `0bb70447c7e2b39ff3e7638b6e71eb78db2413a5` |
| B53 | `900852865b4f7dd0f23ad0df69f634cef395f1bd` | `edef9e3ab46f24d94700b0fc128551445e09caaf` | `d0f96312fc2d21e87baa385f1d47da25ebe3de1a` |
| B54 | `3af2b6b829231673e797970de72703a06eb6e4ee` | `f7a12ff6245a509b2193d8a7cc67d148175165d7` | `e9a1151eeb3136d2a7fbce82caad8e73d960a857` |

以上只按实际文件名选择 `COMPLETE_READ_LEDGER.json`。REJECTED、CONTEXT、GOAL_CHAIN 或 SOURCE_FETCH ledger 分别保留在 pinmap，不能混入新增 50 文件。各批不同历史 schema 的 declared complete/rejected 数值按原文保存，不机械合并成统一“重读次数”。

B40 的 canonical 89 段含原已保留的 33 段与新 epoch 的 56 段；丢失且未冻结的旧显示不给信用。B54 的 reused learning.py 原截断与两段补读均不给新唯一路径信用。这些边界已经在原件中明确，接收时无需为了保持旧段号重造事件。

## 3. ROOT 尚需确认的最小关系

1. 以已接受 B36 fixed coverage 为基线，核累计对象中的原 1,793 路径全部保留同一 blob 与 bytes。不能用 path 名相同替代 byte identity。
2. 将 18 个 DEL 的 raw-source 数组及 notes/ledger 对应集合合并，核每批确有 50 个完整源、批间不重复、与原 1,793 不重叠，得到恰好 900 个新增路径；与累计对象的新部分逐 path/blob/bytes 相等。
3. 将累计 2,693 个 path/blob/bytes 与固定 tree87bc 的完整 catalog 对齐。这是固定 9b849 的团队覆盖，不是当前 main 的自动覆盖。
4. 对已经由 ROOT 完成身份或分段复核的对象直接复用原记录；只对未完成项目核 notes 的完整语义声明、range 对应原字节、从首行到 EOF 连续且无重叠、截断记录为零信用、替换记录真实且完整。Source fetch 成功本身不构成语义阅读；原 SOURCE_READ_NOTES 与真实完整可见 ledger 才承载该声明。无需重新要求 ROOT 逐字做同一语义审阅，也无需重跑已经通过的 metadata 程序。
5. 按 B54 追加勘误接受“路径并集明确、86 项原类别待核”的状态。四个 SQL 的 semantic implementation 角色不能冒充原 classifier，已经撤回类别扣减；分类未定不否定这些源确实阅读全文。
6. ROOT 在自己的新接收记录中区分责任：团队完成逐源语义审阅；ROOT 完成上述来源、段范围与集合复核。接受 2,693 个固定路径后只更新审计范围，不据此更新实验成功、项目测试、产品修复或 UNKNOWN 终态。

这六项是接受既有成果的有限关系，不是要求创建新的大规模执行包。ROOT 可直接记录既有检查的引用与本次补齐项；本文不附另一个待执行 verifier，也不报告新的“检查通过次数”。

## 4. DD25 增量为什么为 898

B36 固定覆盖为 1,793，DD25 已接受覆盖为 1,795。后来新增固定源 900 个中，旧 `prompt_delivery_tests.rs` 与旧 `prompt_pipeline_tests.rs` 两个 blob 在 B40 被完整读取；对应 DD25 新版本早已包含在其原正式 1,795 中。

因此不能计算为 1,795+900。按已有四叶证明排除四个旧 prompt blob，保留四个已接受的新版本后，DD25 新 same-blob 增量是 898，累计也是 2,693。端点对象给出了两条旧/新精确身份；完整 mapping 在 DD25_TRANSFER 内。

ROOT 最新已另行观察 main 的短身份 600768 及相对固定树的 18 文件变更。本清单不猜完整 SHA，不把 9b849 或 DD25 的旧 blob 自动迁移到它。当前 main 由 ROOT 按新的实际 tree 做独立差异映射。

## 5. ROOT 接收状态只引用已知观察

ROOT_OBSERVATIONS_REFERENCED.json 只引用实际已提供的事实：B36 正式回执；ROOT 已完整取得 B54 全部 39 payload 与读完 REPORT/GOAL；已报告的 R10 发布；R11 已建 tree 而该条消息时仍在发布前回读。不能由“进入研究分支”推出所有批次已经正式接受，也不重建未提供的旧 ROOT 原始 receipt。

这份清单将完整 immutable provenance 汇在一处，方便 ROOT 复用已完成工作。它本身不把 pending 字段改写成已接受，也不覆盖历史 DEL、失败或旧恢复记录。
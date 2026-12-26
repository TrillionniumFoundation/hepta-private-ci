# UJI data-only 固定薄接 v1

## 可派范围

本包仅做数据准入和碰撞审计。原 uji_pen_domain.py、12 例 test_uji_pen_domain.py、PEN 的 pen_pair_data.py、byte_inputs.py 全文原字复用；新增 uji_data_audit.py 和 run_uji_data.py，不改已冻结的生成器、HEADS、RISK、配对、旧科学门或原结果。作者未执行任何 Python、测试、转换器、模型、H 或宿主命令。

官方取得实际已正常发表：811d1a3b2fd58120f0cc0d962ed4097767a26c90。H 1a2b293cdff-d253-2fc2b 完整终态 H0；取得阶段只有两个 GET，converter/model/fit 均零。实际 ZIP 2,304,811 B、SHA256 0881b522911b99d9922820289441b50fd3d307f71cd7f9cc70e86872424a5f90，两个成员的完整身份已冻结到 INPUTS.json 和新核。该身份来自完整官方回应的观察；不称事先独立预期 ZIP 身份。Root 的取得接受只允许本次 data-only 准备，不是科学评价通过。

本次新 H 模板仍未批准、未派发。只运行原 12 例一次，然后原固定转换和新碰撞核；不产生新 Owner 子进程。原 H supervisor 是唯一进程 owner，调用形态与已经接受的官方取得、原 PEN data-only 阶段相同。IO 使用原 byte_inputs 的 canonical/nofollow/ordinary/nlink1、全 SHA/metadata、create-only、fsync 与完整读回机制。没有新调度器、子任务或下载入口。

## 数据与选择不变

原转换器完整验证 11,640 records、60 writers、每人两次 97 字符的相同字典；原 site/partition roster 不变。只从官方 tst 的 20 writers × 2 次 × 10 数字中取全部 400 行，以原固定排序形成 200 对。文字 O 不当数字 0；标签只在独立 LABELS.json 和诊断字段中，INFERENCE.json 仅为 200×2×16 个 0..100 原格式整数。

转换 profile 仍为 UJI2-PEN8-D80-YUP-DRAWN-ARC-V1：原始有序 XY/strokes，画下弧长采样、笔抬起距离不计，D80 nearest-even，Y 显式翻转，共同 bbox 最大边归一化；不称与历史 PEN 原始轨迹预处理逐字等价。

原准备已对选中的 400 行做过转换；碰撞核按 ordinal/session/source-line/payload SHA 完整接合并复用这些字节。它只对另外 11,240 条记录调用原 pen8；故每条 UJI record 至多一次实际转换，两个 grammar parse 的坐标次数分账。非选中记录仅在原 positive_bbox_extent 或 positive_drawn_arc 拒绝时保留 not_convertible 状态；它仍出现在完整 raw 审计中。选中 400 行若退化，原 prepare 仍整体失败，无替换、缩小或从其它 writer 补样。

## 三种碰撞域

1. 全部 11,640 条原始轨迹按完整 stroke 数、每 stroke 点数和 signed-int32 XY 比较。字符、writer、session 不进入相等键。字典键是完整字节；输出 SHA 只用于报告，不把 SHA 相等作为未验证的原字节相等。
2. 对所有可转换 UJI 行按完整 16 bytes 分组，既报告全部域，也保留 selected 标志。所有不可转换行保留明确状态。normalize 后碰撞不当成源数据同一性证明。
3. 重新读取已固定原 PEN ZIP 的 tra/tes 两个成员，用原 _rows 读取 7,494+3,498=10,992 行。完整坐标按 byte key 比较，保留原行号/label和已发表 DATA_RECEIPT 的 1,792 个选中身份。critic_fit 的前/后 512 digits 另外标为永久冻结 readout A/B。全 10,992 行均保留，未进入当前 pair 的补集也不称未曝光。

PEN_INVENTORY.json 保存完整原 PEN 比较索引；COLLISIONS.json 保存 UJI 每行状态、raw/normalized 重复组及与 PEN 的匹配引用。重复关系用 group 引用表达，不展开潜在二次笛卡尔积。任何碰撞都不删除、更换、重排或筛选已固定 200 对。PEN 的零重复断言仅核对已经接受的同一 ZIP 的历史事实；若不一致则失败，不悄悄合并。

原 converter 产生的 DATA_RECEIPT.json 原样保存，其中 original_PEN_payload_collisions 仍为 null；新报告通过 RESULT/MANIFEST 的精确 pin 单独绑定，不改旧接口含义。后续模型评价必须同时接受完整 collision evidence，不得只看原 receipt 的 data counts。

## IO 和收尾

读取六件固定现存输入：UJI ZIP/取得 RESULT、原 PEN ZIP/DATA_RESULT/DATA_RECEIPT/DATA_MANIFEST。全部先按确切 path、bytes、SHA 读完再创建输出目录；所有已读源、AUTH、输入在尾部完整复核。两个 ZIP 只打开固定四成员，保留 CRC、完整 EOF、完整 SHA；8 次 member read reservation，解压返回 7,874,231 B，最多请求 7,874,239 B。不写出未压缩成员，不读取两个原 .Z 文件，也不读取模型或训练权重。

在同一个 /usr/bin/python3.14 -I -S -B 进程记录实际 stdlib/Decimal loaded files 与 /proc/self/maps 首末全文件 SHA 和 metadata。固定 D80 算序由原源码/12例与实际 Decimal 库记录共同限定；这只是该新 data H 的观察和资格，不继承 ROG 其它模型、NumPy、Torch 或 ORT 的数值资格。未来不同环境仍需独立接受。

新 source_root 为 data_source_v1，output_root 为 data_run_v1，AUTH_data_v1.json 位于原 UJI 专属 root。所有输出 create-only 0600，目录 0700。writer 对每件 flush/fsync，再 fsync parent，再完整读回。MANIFEST 包含全部实际输出及 RESULT；它不包含自身。成功必须同时具备 Root 接受的 H0/完整终态/双 EOF、RESULT.passed=true、完整 MANIFEST 与原字读回。晚期写入或收尾失败不会重写已保存 RESULT。被 kill、deadline 或硬帽截断可能无法留下最终文件，不承诺自动恢复/重跑。

原 12 例保持 8 return/4 指定 reject。新增 data 核以完整实际身份和逐域计数作接合验收，未私自加模型资格或把这些检查称准确率。任何异常保存首错、已经完成输出和 collision records 的已处理前缀，后续 cleanup 单列。没有自动重派或样本替换。

## 资源帽与边界

拟 H300 / work240 / final280 秒、1 GiB、CPU100。它们是请求上限，不是已经观察的性能或“资源足够”结论。原仅 prepare 的 3 MiB 输出帽不足以覆盖此前未实现的全域碰撞/运行时证据，本包明确改为 aggregate 28 MiB；九文件单件帽合计 26,419,200 B。所有单件帽和写前预约在代码中执行，超帽实际失败，不扩大。

原 byte reader 收紧为普通全文件读 256 MiB / 4,096 次调用，写 28 MiB。两次运行时快照各至多 512 文件、64 MiB；proc 两次独立观察另最多请求 524,292 B。固定输入首末 8,374,838 B，输出完整读回加尾清单最多 50,675,712 B。source/AUTH及 bootstrap 另按明确小帽计数；普通 read calls 保守上界 2,317，小于 4,096。系统调用、实际磁盘/内存/墙钟仍由 H 与实际 book 记录，不能将应用逻辑账称完整物理费用。

两个 grammar pass 各至多 2,000,000 原坐标；所有转换合计至多 2,000,000 edge/sqrt、93,120 positions、186,240 quantized coordinates，原资格额外 12 sqrt/72 positions/144 coordinates 独立列账。没有模型、HEADS、risk、fit、exp、网络或 child Owner 调用。

旧 prior-cal risk actor 保持 parked，旧 QUALITY=false 与 16 规则负结果不动。theory 的 fixed48 comparison 是另一个新合同；本包不读取 HEADS、不开始那项评价，也不把来源不同/内部无碰撞等同统计独立或泛化成功。未来 HEADS/RISK/科学 H/收益全部为空。

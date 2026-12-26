# CLI6 v7：保留失败、完整缓存前件、独立新短目录

## 1. 本次改动与尚未发生的事

本包只迁移已经冻结的 CLI6 v6 入口。运行源集合仍为十件，加 SOURCE_FREEZE 共十一件。
没有执行 H、Cargo、Rust 测试、模型或 Python 候选，没有宿主写入或 Git ref 更新。
AUTH.approved=false；inventory、repair、publication_commit 与实际 CLI7 结果保持 null。
Root 决定实际全清单之后的修复范围，本包不假定只剩一个 pack，也不预定复制整个缓存。

原六个 exact 名称、两份三名 inventory、每组三个用例共享的 180 秒、原 Owner、
原单个产物与 CLI 全字节身份、原 2268 文件缓存及十对 alias 门都不变。
native_cli6.py 的唯一修改是短目录字面值 v1→v2；TEST_PLAN 唯一修改也是该字面值。
native35_install、native35_tests、native35_proc、owned_command 和两份源码 overlay 数据逐字复用。
入口首先拒绝非 cli6 stage；已存在的 unit29 编译代码分支不可由本入口执行。
Cargo_allowed=false、source_overlay_allowed=false 仍须 AUTH 精确匹配。

## 2. 已保存失败是前件，不是待改写的状态

固定 v6 H 1a2b00cf71e-d253-2b20f 已失败终态，request digest
80a00bd50fd8a10949b7e834e45b3a090e033bbbde227ceff37ddebc88fb1e58。
正常 Git 证据为 9b5004288985f81155f23b6a9c472babdf3a42fc。
RESULT、两个完整 compiler JSON、OUTPUT_MANIFEST 共 179241 B 作为四个新增普通只读输入，
首末都完整读取并比较 SHA 和九字段 metadata。它们不会被复制成“成功结果”。

准入严格要求原 first_error=single_new_cache_file、0 Owner、0 Cargo、0 测试；
第一缓存快照只完成三件 266708 B，末次快照不完整且为空；
原 cleanup error=new_cache_first_pass_complete 保留。两个 compiler 原文仍与当前固定 profile 相同。
旧 CLI5 失败和真正 unit29 成功的全部原准入也继续存在。
原失败没有保存失败 pack 的 lstat，后续 inode57965134/nlink14 只属于另一次现场观察。
本包既不倒填这个 metadata，也不推断谁改变了链接。

## 3. 修复前件合同

Root 在 AUTH.cache_recovery 中分别填写 inventory 与 repair 的 path、完整 bytes/SHA256、
关闭成功的 H identity（job_id/request_digest/exit0/complete/durable/terminal/双 EOF）。
再填写包含这两份实际证据的正常 publication_commit，并在独立全文复核后置
root_reviewed_success=true。未来修复 schema 尚未决定，所以入口不编造其字段解释。
这里使用的是明确的 Root 语义审阅声明、两个完整原件 pin 和原 H 终态；
它不取代任何机器端缓存准入条件。两份原件各最多 8 MiB，两个路径必须不同，
不得位于新 source/output、工作 tree/cache 或两个短目录内。它们首末完整回读。

inventory 必须是已冻结 hepta.native35.cache2268.inventory.v1 的完整 2268+10 结果：
原 v16 的 new_cache_checks[-1].files，2268/343508292 B，加十个固定 alias/77310790 B，
共2278个不同名字/420819082 B。逐行 original pin、actual pin、稳定 metadata、
末次 metadata 均核；不能遗漏或重复名字。清单自身的原缓存门可以 false，
因为它记录的是修复前现状；inventory_complete 不能被误称缓存已通过。

只有这些前件齐全后，CLI7 才进入与 v6 相同的当前完整 cache_snapshot。
原 nlink=1 / 固定两名 nlink=2 规则完全不改；修复后仍为14或其它非法值会再次失败，
不会开始任何 Owner 测试。收尾依旧再核整个缓存、tree、compiler、证据、源码和权限。
修复的原因、范围、临时副本和费用属于单独的实际修复记录，本 CLI 不实施修复。

## 4. 目录与磁盘账

新 source=/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/source_cli6_v7
新 authority=/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/transport_cli6_v7/AUTH.cli6.json
新 output=/home/qian-qi/.cache/ndu-native35-qualification-282018167c22-v1/cli6_v7
新 short=/home/qian-qi/.cache/n35c6-282018167c22-v2

新短路径仍42字节，原默认 agent socket101字节、authority socket78字节的推导不变。
output 与新 short 必须不存在，由一次 runner 创建；不清空重用旧目录。
旧 short=/home/qian-qi/.cache/n35c6-282018167c22-v1 已由 v6 创建，必须保留。
它以原 (dev,ino,mode,uid,gid)=(66306,47633450,16832,1000,1000) 绑定，
每次严格扫描要求 entries=0、file bytes=0、directories=1。新 epoch 首次记录九字段
metadata/hash，之后必须相同；没有把未来 mtime/ctime 冒作失败瞬间的值。

根数为 1 个原 assets +19 个 retained +3 个 active=23。
活动仍为原 warm v6、Native35 总根、新短 v2；v6 output 在 Native35 总根内部，
不重复加入独立根。旧短 v1 是新增 retained 根，原其余18个 retained 根逐字相同。
active12 GiB、aggregate20 GiB、free reserve2 GiB、600 full scans、4096 free samples、
原10秒全扫描与1秒空间采样节律都不变；每次全扫描多计一个严格空目录。
实时性、外部写者或预留独占仍没有被证明。三类 socket 例外仅适用于新短目录的
非严格运行中扫描，严格/进程之间/最终检查仍不允许任何遗留项。

## 5. 费用及失败尾部

原 H600/work540/final580 秒、8 GiB 内存、CPU200、8 GiB read/200000 calls、
1 GiB write/output、8 MiB JSON metadata 等帽全部保持。
十件 payload186833 B，连 freeze194849 B；bootstrap17次、已知原文加最大 AUTH
370911 B <2 MiB。新增四失败原件双读358482 B；未来两份 recovery 原件双读最多
33554432 B；合计新增普通读取上界33912914 B，仍进入原统一 read/call 账。
这不是声称其它原 tree/cache/artifact/compiler 读取免费或总运行必定在帽内。
原缓存的343508292 B只计 manifest primary；固定十 alias 77310790 B也由原 reader计费，
完整两名配对路径两遍总 payload841638164 B，原缓存算法未改。

正常八个 Owner 命令各五文件，共40；compiler2、RESULT1、manifest1，总44。
晚期 FINALIZATION_FAILED 是原有 best-effort 路径，受同一累计 metadata/write 上限；
若剩余帽不足不覆盖先前原件。任何未完成或首末不同都使实际结果失败。
原 first_error 优先留存，后续错误进入 cleanup/late 字段；没有自动重跑、回滚、
unlink、rmtree 或用清理残留来使测试通过。

## 6. 静态核验与实际待办

四目标共19 hunks、+149/−20，逐字正反重构成立；其中三 Python 为18 hunks、+148/−19。
六个复用 payload 原文相同，Owner 原文相同，全部测试名和分组除 TMPDIR 外相同。
这些是源码与 JSON 恒等核验，未执行候选或 AST/import。
Root 仍须核实际 inventory、确定并独立核实际 repair、发布源码、填 AUTH、材料化后
只启动新 CLI7 一次。Native26 必须另接真实成功 CLI7，当前没有这个成功结论。

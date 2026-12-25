# identity4 有界入口：独立静态审阅

## 结论与范围
限定范围内未发现确定源码阻断。本结论是源码审阅，不是四例实际通过。
原 Python10 的实际结果不替代本四例；当前未读取任何新 H 状态或执行候选。
全文首末读取16件、73351 B，相同Git对象内容及SHA全部一致。
其中包括12件新交付、总索引、原Python10完整入口、修订索引与生产单hunk差分。
完整逐件身份在 READ_IDENTITIES.json；候选总索引为 67c9a67f14f9e0db21160a4380ecd51224900db5。

实际动作仅不可变Git文本读取、SHA/文本差分/整数计数和本报告blob创建。
没有Python/import/AST、临时文件资格、模型、Owner、H、宿主写入或ref变更。

## 1. 唯一生产修复和四个真值
full_common.identity 改为每次 read(min(1MiB, before.size-count))，保留原后置count与metadata门。
对普通真实file.read，若此前count≤before.size，返回量≤本次remaining，故每轮count≤before.size≤cap；
count达到初始大小时下一次read(0)返回空，不额外读一个payload byte。
后置dev/ino/size/mtime和count门仍负责拒绝增长/缩短/身份变化；本修订不将四案例扩大为任意并发文件系统的完整形式化保证。

|案例|预期及独立核对|
|---|---|
|64 B、cap64、未变|返回64 B，SHA为真实A×64；每次请求≤64。|
|初次stat后追加1 B|wrapper先用原Path.open真实append/fsync，再真实rb打开；仅返回64 B，末次size65触发file_changed_during_identity。旧实现先读65 B并触发另一错误，故能区分缺口。|
|空文件、cap0|read(0)，返回0 B与空SHA；不要求正cap。|
|65 B、cap64|初次size门拒绝，wrapper没有任何payload read请求。|

wrapper所有数据来自真实文件；只观察read长度。finally恢复原Path.open。
TemporaryDirectory在入口指定的0700私有父目录内；四项不覆盖模型environment/verify或音频Owner生命周期。
完整full_common.py虽包含3.13模型环境函数，本入口没有调用它；本资格实际解释器合同独立固定为3.14。

## 2. 入口、身份与精确差分
run_identity_fields.py 相对已给完整Python10父入口为6 hunks、+25/−53，JS正反文本重构完全相同。
九个被声明的need/stamp/close/read_pin/load/BoundedText/bounded_output/put/module_origins结构均保持；案例记录类仅换精确类名。
生产identity差分1 hunk、+2/−1；从新全文逆向恢复旧7314 B/59a70fcd…并匹配原父入口锁定SHA，再正向复得候选。
该旧full_common是完整文本反构核SHA，未另从Git取原文件，未冒称独立读了原件。

入口自身由argv长度/SHA锁定；三SOURCES加入口共4件26379 B，与freeze、map、manifest及请求逐项相同。
只加载full_common后再加载test_identity_read_bound；IDENTITY_REVISION_MANIFEST是固定数据，未将其7项都声称已装配。
固定4个完整test ID、顺序、count和passed_cases均与CASE_PLAN相同。
原-I/-S/-B、解释器全SHA、首末文件stat（含uid/gid/nlink/ctime等）及模块路径范围门保留。
stdlib只是已载路径观察，full_stdlib_byte_profile_verified=false，未冒全库字节资格。

## 3. 计费与有限边界
每遍4个源码/数据小文件各2次read，7477160 B解释器9次read，合计17次；两遍34次、15007078返回字节、10次文件尝试。
原64 read/20MiB累计门在read前检查remaining，未给每个文件独立20MiB。
工作20s、末端27s、H30s、512MiB、CPU100保持；所有实际执行值仍为空。

固定正常案例写194 B；identity共返回128 B，增长例另读其65 B原件，共193 B显式fixture payload读。
这些是所读固定正常路径的手算界，不冒所有stdlib内部IO或失败路径的逐syscall测量。
正常输出TEST_OUTPUT/RESULT/OUTPUT_MANIFEST三件；上限65536/65536/8192 B。
晚期失败最多额外65536 B FINALIZATION_FAILED，四件合计上界204800 B。
生成输出用xb/fsync/完整回读，最终再核全部三件SHA和精确库存，stdout flush后仍有deadline门。

## 4. 首错与未运行状态
每项初始not_run，startTest后started；断言/普通异常保留失败字段，failfast停止后续。
没有返回完成的started项改incomplete；剩余not_run不会补通过。
首末源错误、工作/收尾deadline和cleanup均使passed=false；初始输出目录创建失败可以没有新RESULT，仍为真实非零。
已写RESULT为true后发生late输出/末次身份/时间错误，会另存失败记录并真实返回1，原文件不覆盖。
因此任何后继实际结论都需要整数退出值、完整终态/双EOF及全输出，不可只看中间RESULT。

## 未覆盖部分
没有执行这四例；没有重跑旧Python10、Rust/audio23、真实模型或联合v6。
没有认证宿主当前解释器/依赖确实存在，也没有把source-only预期当实际。
最终实际调度与原件闭合由Root负责。

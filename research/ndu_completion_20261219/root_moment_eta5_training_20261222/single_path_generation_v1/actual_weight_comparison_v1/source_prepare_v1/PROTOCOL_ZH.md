# 固定 40 文件字节物化器

## 唯一范围与父源

本包只把真实权重单路径对照的完整40份 UTF-8 文本 create-only 物化，不解析、import、compile 或执行其中的候选。stdlib 只解析准备 bundle 与完整原 map，逐项核名字、顺序、目的地、bytes、SHA 和 blob。原 comparison entry、6个参考与30路径、已实际16资格和 capture 都不运行。

父 fixed36 脚本 8487874043dd33bb8140e91b3dc4374537289a44（14670 B / d286640371747ee265a9b5d17d3085f0615603a97e121d400f6b926bb547be32）由 Root 报告已实际接受于 a3ad013b9185ac9d867b1de5245083d57cd95376；本作者未重放。新脚本 7326719045d502561a03ad0c0d1099d2b0d630bd（14862 B / bb39cc3dbd5be503a7b6abc5cfe86e115b3ce6f67bb8df916c413c93c1b26373）9 hunks、+20/−20，正反逐字重构相等。仅修改固定root/schema/map/bundle/pins/names/count/target字节，以及 read-open80→88、write-attempt39→43。原逐请求读写、首错/收尾、九字段stamp、O_EXCL/no-follow、file/directory fsync及失败write-only逻辑不变。

完整 map f451d3b2453d21a6b55f46a94fee5ef5ac1827d3（15985 B / 5a210e88248375145652031985f4178f2f24d9c641f5917f9be92bc530e5e306）原文嵌入 bundle。40份原候选共421739 B，最大64682 B<65536。每份与已冻索引 74f3a8c2c1d7cb02aec8e96b4f09efa98091aba5 同字，不修改科学源码或 source freeze。

## 固定两输入与输出

ROOT=/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1。Root 只正常建立 ROOT/source_prepare_actual_comparison_v1，写入 materialize_sources.py 与 SOURCE_BUNDLE.json（共484618 B）并全文读回。解释器另为 /usr/bin/python3.14，7477160 B /52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41，普通 O_RDONLY，不假设 O_NOATIME 能力。

TARGET=ROOT/actual_comparison_source_v1；OUTPUT=ROOT/source_prepare_actual_comparison_result_v1。这两目录由程序以 exist_ok=False 建立，不得预建。文件0600、目录请求0700，既存名、链接、源pin或stamp变动都拒绝。前后stat不是并发namespace的原子CAS；本包不声称任意并发写入安全。SOURCE_BUNDLE 是完整原文载体，不是候选执行许可。

## 正常与晚错预算

H60/work45/final55秒、128MiB/CPU100、32MiB读预约/256read calls、128write calls、2MiB总写、8目录fsync均保留。3输入（两准备文件+Python）首末6读，40目标立即/末次80读，2报告读回，共88；无短读时176calls，短读仍硬限256。完整读预约为 2×(14862+469756+7477160+421739)+1048576+256+88=17815954 B，每次1B为EOF/增长哨兵。短读/增长失败的实际请求仍计入硬帽，不许重开扩额。

正常写42次：40目标421739 B、RESULT≤1048576 B、MANIFEST≤256 B，总≤1470571 B。正常总写帽1572864 B，留512KiB给唯一失败尾部；第43次最多写524288 B，合计≤1994859 B<2097152，余102293 B。正常目录fsync4，晚错最多再2，仍受8帽。正常三类opens=88读+42写+4目录=134；独立硬帽合计88+43+8=139，不能把88称所有opens。

FINALIZATION_FAILED.json 仅写，不增加第89次read，明确未读回/未认证；Root随后须全文读取。正常RESULT/MF仍各完整读回。保存首次错误、final_errors、late_error、所有partial与已有正常报告；H1不改成功。55秒到期、JSON超512KiB、write calls耗尽或syscall失败可能阻止完整失败文件，不因预留字节承诺必能收尾，不延时、不回滚。

## 接受范围

Root需同时核H整数0、完整持久终态/双EOF、RESULT.passed、40首末字节与九字段metadata、3输入首末、完整库存、两正常报告及最后deadline；保存passed=true不覆盖晚期H1。成功仅为字节物化，不证明新真实权重B1/单路径字级等价，也不认证完整硬件费用。后续实际 comparison 仍须独立AUTH与请求。

本交付只有不可变blob创建/全文回读、字面diff与整数预算核算；实际H、物化结果均null。旧fixed36与其实际、旧零点/非零资格、真实模型、权重和capture不变。

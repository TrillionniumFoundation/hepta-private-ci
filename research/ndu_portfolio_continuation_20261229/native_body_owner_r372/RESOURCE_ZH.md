# V4 资源与完整保存预算

## 正常科学与时限

固定 8 body 候选加同次 baseline，9 native capture processes / 54 forward / 3168 ticks / 608 RNE additions / 54 exact law + P128 brackets / 0 backward。源内 shared science deadline180 s；单个 native child10 s；无 retry。外层仍采用已审 V3 的 wait540 s、cleanup wait20 s，正常 provider 全生命周期600 s；source admission、final serialization 和归档须在外层内结束，不能因收口加时重跑。

正常 private CPU600 合同必须重新绑定：AS16GiB、CPU soft550/hard560 s、FSIZE4MiB、affinity1、nice15、nofile64，cgroup_enforced=false。V4 的 science Python 只降低到 AS8GiB、CPU500/505、FSIZE≤4MiB；其每个 native capture 再把 soft FSIZE 降至≤128KiB。不是 aggregate memory/CPU quota，也不冒称旧 Torch 或 Rust 运行时重新资格。

## 输入与公开 entry

public entry142024 B <262144 B；其中 26 全部公开 source/proof 元件共115495 B，不把 source 藏在 private 传输。private container1377556 B <4MiB，1个声明文件 <16，total1377556 B <8MiB。container 内五原件每件≤1312880 B，解包总1376918 B。总 deployed31件1492413 B。native binary既有；编译次数0。

## 普通数据与 final 预留

科学层普通24MiB、独立final2MiB，全部单件≤4MiB；RESULT≤1536KiB、FINAL≤448KiB，可能的STDOUT_FAILURE≤64KiB。正常120件，失败命名集合最多121件。完整普通/终态26MiB不能靠压缩放宽。

归档使用ZIP_STORED，120/121短basename的 header overhead远小于2MiB，因此26MiB原文有28MiB槽空间；实际仍核整ZIP长度≤28MiB并逐件roundtrip。固定7槽×4MiB，含空尾槽。收件人按槽序核全七件长度/SHA、拼回whole ZIP长度/SHA，再逐member核，不只依靠archive中自报的索引。

正常向router明确声明11项：7槽、BODY_CHILD.stdout、BODY_CHILD.stderr、OWNER_RESULT.json、BUILD_PROVENANCE.json；再加两个自动attestation，共13项，与旧正常V3项数一致。最终OWNER_RESULT是独立正常artifact，不只stdout pin。

成功child日志每流acceptance≤256KiB；该值是事后接受门，不是物理写前上限。真实继承FSIZE把每个常规日志文件硬限为4MiB；失败前缀仍按独立artifact保留。owner最终receipt≤1MiB，BUILD8174B。最坏归档28MiB+失败双日志8MiB+receipt1MiB+BUILD8174B+两attestation各按4MiB保守计，少于46MiB，严格低于normal artifact96MiB。正常stdout/err总8MiB另由原normal资源合同控制；owner本身仅输出小型最终JSON或至多64KiB的失败fallback，不把日志artifact和provider双流混为一项。

内存归档可能同时持有若干26MiB副本；该有限形状远低于8GiB，但这里不提供对Python实现RSS的全域证明。物理临时文件会同时保存私有原container/deployed/科学数据/传输槽；不得把传输artifact预算当整个work目录的空间上界。任何磁盘/资源帽耗尽保持失败，不能删除其他任务或扩大帽重跑。

## 六个离线storage/contract测试（SOURCE_ONLY）

最多约40MiB人工临时文件，单进程、建议 wall120s/AS512MiB，0子进程/native/model/risk/provider。F1只产生三份part边界实例；总帽+1在写前拒绝；F2保26MiB+1的人工数据验证总帽。所有测试目录保留，失败也不清理来制造完整。它们不覆盖真实normal sandbox、CPU600 admission、final remote collection/release。

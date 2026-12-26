# fullchain v2：完整矩阵不变，记录格式独立修订

## 保留的首次失败

v1 使用 source manifest 73d484c7931ff51096b921386df739057891aee4d78ae22b4d1e875fe4854cd1、executor c55a00ae6f4e0fd1bc41370b9e3e0255ffa824a2827b23487d3e418c139c1163、原 packet 8d61cde4c105563d39897bcae45199c583d93ed0。其首次实际任务在 cooperative1200秒停止，不能记为矩阵通过。具体原文件/母档绑定见本版本 prior-execution 记录。

root已取得的过程计数：18完整动态树、8对FD、1完整VJP、5905次前向batched q_step；第19棵为部分返回，下一step在实际调用前拒绝。PROCESS wall1228.015563s，CPU user33.11706+sys11.030996s，logging_errors0/open_call_ids0。这些历史开销独立保留，v2不能冲销它们，也不是从第19棵恢复。

返回原件说明旧瓶颈是同步/元数据路径：已保存的某次 q_step 计算wall约0.000516s，而其capture约0.013807s，0新内容且pack仅8B仍有此开销；另一 composed_forward capture约0.011557s。这是两个已读原返回的范围，不是整个任务的性能分解或新计时试验。

## 本次唯一修订

1. Store/pack/reader/Fraction 采用独立共享 framed 格式。一个 RETURNS.frames 文件，typed原字内容+完整完成元数据+commit；一次完整fsync后读回当前帧并核hash才返回。内容复用每次重取实际bytes并哈希，不能用object id作为跨调用内容缓存。
2. q_step 原tick_request与call_intent合为同一先行事件，保留参数、完整state与input原字hash和父rollout身份。实际函数调用顺序与参数不变。
3. 完整return帧已携带实际returned meta，省去重复call_returned同步。requested/attempted/returned/failed/refused_before_call 五字段不变；新增独立 retained_by_role。返回后写帧失败仍已付计算，完整但未确认帧只能供失败审计。
4. Meter.finish 与 Store.close 分别尝试、分别记录。close不是第二次重复fsync；任何失败都使 overall outcome FAILED。
5. 新8组纯存储资格在科学矩阵前运行，记录实际费用；不借旧格式的6组成功来称新格式已资格。

所有39 dynamic+3 static、17参数方向+body/driver第二h、19FD、9身份拒绝、1完整VJP、h/tol、full400/critic/fixture和数值 qualifier 的原字保持。work仍1200，CPU1470/1500、AS3GiB、child1560、outer1800、operator1920；不增加资源上限、不降矩阵。每个新科学调用及全部失败前缀仍保全。

## 结果与兼容字段

qualify_fullchain.py本体沿用原 v1 schema；外层新profile明确标识 framed-retention.v2，且公开结果去掉含混的old_qualification_replays，改为old_input_head_composition_qualifications_replayed=0。新的 complete-matrix attempt 与先前失败 scope同时记录。旧内部事件名all_prefix_pack_records_sha_checked只是兼容标签，在v2指全部真实frame typed records，并不声称磁盘仍有每capture旧PACK文件。

reader逐原字验证所有已完成帧/record，正常读取遇partial/failed tail即拒绝；不得跳过失败尾补成成功。该格式的hash是普通原件完整性/provenance检查，不扩张成恶意代码或宿主攻击防护证明。0自然bank/target/codec/foundation/Rust/HIA。成功若发生也只是同一有限连续critic接口资格。

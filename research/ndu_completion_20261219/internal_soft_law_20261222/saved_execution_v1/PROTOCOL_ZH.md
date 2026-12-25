# 保存 law 的一次执行接线

## 状态与范围

最终 source_root 是 /home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_execution_source_v1；32件415019B。新输出 saved_law_run_v1 为 create-only。原19核心、43外层及conditional核心不改。仅一次新8例、一次3234保存行，两个预定组合共享同一rows。没有新模型、训练、反向、exp/log、RNG或LP。

Root现已完整接受原capture RESULT3892945B/fe19f19da5a90675a559c55d9267d3e16083b8523154d260920dc2eec189d184，H1a2ae0123f7-d253-27d8d为0/完整/持久/终态。其51批3234context、14输入/30源码首末、三策略18参数/3buffer、45276旧新F64字全部相等均由Root核过。本作者只读了完整MANIFEST/H_STATUS；不冒称自行全文读过大RESULT。冻结plan的authoring状态保留较早的pending历史，AUTH仍是待Root填写的模板；实际Root填写source_review/publication和capture_result_review_complete后才可派。

## 18份固定输入

输入29664351B：原train/cohort2份，原v4三策略P/C表6份，本次capture三个P表/三个law_snapshot6份，旧18资格与capture的RESULT/MF4份。所有路径及bytes/SHA固定，首末全文读回。

11份普通NPZ共80成员，沿rescore_arrays的C/F解释、显式dtype/endian/shape/length/CRC/finite门；2MiB/member、16MiB总解压、256成员帽不改。每份表8成员。三个快照走独立law_snapshot_decode，每份14成员，42成员、24MiB压缩原件、3MiB/member、60MiB总解压。

另3个capture C512和3个old_field_words不重复打开；其全12输出pin和原producer完整验证记录从RESULT/MF消费。当前数值由三个P表与快照取得，C按真实ID/context逐字投影；不能用summary代替原数组。完整捕获的2090561088 MAC/1034880 exp为历史费用，新请求保留而不重算。

## 顺序与资格

先核AUTH/source/input、原资格和capture源/参数/费用闭合。原Epoch在本H内预检，不预填外部预检成功；所有helper/新8例/NumPy/Torch/codec先加载并完成普通数据准备，再取before快照。8例逐项started→returned→complete，首错保存且余例not_run；5个直接正常例和3个含4次指定拒绝的例均须通过。旧18仅读实际收据。

然后分配一个原evaluation record，一次3×1078行。每行参考node与独立整数compiler各141次是已冻同一行交叉核验，不是第二轮。constant catalog与conditional回调接收同一活rows。原Epoch after、输入/source/AUTH首末稳定之后，才序列化LAW_RESULT/RESULT/MANIFEST并完整byte readback。后置JSON阶段不在数值快照窗口内，无新模型或law运算。

## 同μ、FEATURE与误差层

FEATURE仍是原request F32可见列64；核固定FEATURE/Q32全SHA、1590个visible word、512条完整P/C行和实际ID。ID/标签/未来输出不作gate。state0纯mean；state1 mean3527918890/full767048406 over2^32。先按每input的state混合，再fold同一Wε差分。P1078主目标与C512硬门分开。

normalized保存列和raw MAC独立；Q52 normalized为精确raw/18000，旧F64除法字不替换。误差层A旧表、S同capture、L保存mass精确乘积、P*规范化节点外包、Q52分别保留。P*增量低端=候选低−基线高，高端=候选高−基线低；相邻区间的向外和不当作精确因果分解。已验的固定Q32根不再次加1/2^32误差。

## 正常工作和硬帽

3234×10919=35312046个原registered rational wrapper；硬帽97020000。455994参考node、455994整数compiler、1843380权重/整数除法、1034880leaf path、5174400 grid projection、7033950保存word单列。另16170旧表F64转换；constant14向量/512ratio按固定源码界，conditional45向量/2560ratio/512分解行预约1276480，帽2000000。原node参考的Fraction内部操作与编译器整数操作不伪计为wrapper。8例是独立阶段，不以旧18耗时推定3234速度。

正常named read102次，硬帽192次/192MiB。输入、415019B源与AUTH最大64KiB含哨兵的两遍预约上界60289914B。原loaded-runtime另账：2048文件/4100opens/16384calls/2GiB、8×512分片及原reader1024/8192/2GiB门不变；不是声称整个新请求IO仅2GiB。输出readback单列32MiB+16，writer32MiB含64KiB晚错保留。

H900/work720/final840秒、2GiB/CPU200为有限新合同，未知是否足够，绝不把18例资格当吞吐测量。原行结果约148764个Fraction引用；压缩输入、最大18.7MiB快照解码、Python整数和数值库/JSON缓冲都受H内存帽。没有实测RSS声明。LAW_RESULT预计约10–15MiB，原16MiB拒绝门权威；外RESULT6MiB、MF/late64KiB。完整3234行不逐行序列化，完整顶点/比值/误差与费用保存。

8例失败不进入行计算；数值失败保存attempted/completed/active_row/first_error及conditional部分账。未返回的constant函数内部细步不声称完成。身份/收尾/读回失败令passed=false；原首错保留，晚错尝试FINALIZATION_FAILED。无重试、分块重放或隐式续跑。

## 接口差分和边界

入口为原312行owner的10hunk +97/−108，纯文本双向完全重构。checked只改named总字节帽，原稳定读取/EOF预约和create-only/写后完整读回沿用。新三Python176/128/301行。模块不创建JointLowCost或调用tree/full_metrics。

作者静态核对曾发现草稿metadata的output键重名：目录被限额对象覆盖。旧blobs保留；最终metadata_01分成output字符串与output_contract对象，三个Python原字不动。METADATA_01.patch和SOURCE_BINDINGS给全部旧/新pin，MATERIALIZATION_MAP只消费最终32件。草稿不派发。

所有physical_accepted仍false。保存leaf_exp不是认证数学exp；实际单路径/decoder与批量叶值一致、根和内部抽签执行、装载/encoder/路由/decoder完整费用仍待独立闭合。P/C是已知训练域，不称holdout。源码作者仅immutable blobs/原文/字节差分，未Python/import/AST/H/宿主/ref/模型执行。Root独占真实授权及执行。

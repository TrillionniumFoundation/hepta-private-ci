# F7 R4 实际失败限定复核与 coverage 条件标量约简

## 结论与读取范围

R4 是已闭合的真实失败；它没有完成第六个证明义务，也没有完成全16项资格。失败来自规范 guard 无法建立完整双射，不是求得语义反例。
Root 提出的替代定理在以下前提下成立：两侧分别保留原优先 merge 的全部 guard/值/次序；每行 return；每行内存为对同一初始数组 M 的同一个 Store8；当前运行在同一 H 下已证明两侧 coverage。定理不需要路径互斥或跨侧 guard 双射。
本次是 metadata 和条件定理独审，不是尚未冻结的 R5 实现通过。没有执行 H、parser、AST、SMT、模型或 Git。

完整取得3个 metadata，共612770B；没有读取其余10个 query/query-result 文件。RESULT 与 OUTPUT_MANIFEST 首末全文相同。PROOF 以固定 version 连续10片取得608342B，逐片及整体SHA相同；之后同version末字节/EOF核验通过，没有将末字节核验称为第二遍整文件读取。

| 文件 | bytes | SHA256 |
|---|---:|---|
| RESULT.json | 2116 | 352665aac8dce833fe439a953988abaa2f456075d0dc4769160836665841fc09 |
| OUTPUT_MANIFEST.json | 2312 | 180b19ee2e9cb7d90b6e89a79f7fcf511549e481f052faba8bb41a89a8cdd2b8 |
| F7_PROOF.json | 608342 | 9b35bb8ad9f2c8f2ddea0a5369568c24b5f4a043a31a21aa259144955b7bf707 |

原目录：/home/qian-qi/.cache/ndu-affine-f7-loop-caller-source-282018167c22-v1/revision_04/qualification_run_v1。
manifest列12件1257360B，加自身为13件1259672B，成员长度求和相同；本审没有取得另外10件全文。
Root 已核 H1a2a9acbdcc-d253-1fd19，digest bb9ce15d35591be6a47544e9ff22c0e59ac5f6f0d8a9ac5ce253e611ce01b50d，exit1、完整持久终态、stdout285/stderr0双EOF、无timeout/cancel；该H状态来自Root实际回报，本审未另查进程。

## 已完成与未完成事实

RESULT.passed=false/source_revision=4；N01绑定通过，N02不完整，后14项未运行。五次求解顺序为UNSAT、SAT、UNSAT、UNSAT、UNSAT；started=returned=5，与RESULT的1SAT/4UNSAT/0UNKNOWN相同。
第六行只有义务名字/expected/query_file占位，没有started/returned/query_bytes；输出清单没有f7-05文件。不能把它计作第六次求解或timeout。
proof.complete=false、status=unknown、phase=terminal_pairing；首错为f7 pairing complete canonical guard bijection，helper phase=bijection。
逐条检查两侧各385个保存记录：ordinal完整0..384，kind全return，Store8_structurally_equal全true，status全normalized；显式false/假设false删除数均0。
完整raw根SHA顺序精确等于15原假设、原D、两侧原次序path/value/memory三元组。第2..5个已返回query的前15假设SHA均相同；这只核保存身份一致，没有重建AST。
coverage query f7-04-all_inputs_reach_a_terminal_model_outcome为399346B，SHA fdf4039d8f258a899708f19625e44407a780aa083cef3939ce89bfcd4ebe70f5，保存result=unsat；原断言末项SHA为6eb56684173f5de6806537413f524dea410bd63a8ac29287e53fd10f1ca17d3a。
原固定proof的coverage目标为Not(rc) OR Not(mc) OR cutoff，因此该次H下两侧coverage且无cutoff。该已完成子事实不等于整个作业或F7 refinement通过。
保存source/input/compiler/inherited/retained_callee首末门均true、cleanup_errors=[]；本审未独立重读所有被绑定原件。五次query与失败helper费用保留，不归零，也不预测新结构必在60秒内成功。

## 条件定理

固定任一侧的非空有序列表i=1..n，guard为G_i，值为V_i，行内存M_i=S(M,V_i)。S是同地址、同位宽、同字节顺序的Store8，M是共同初始数组。
原_Theory.merge从V^(0)=0、M^(0)=M开始，依次令V^(i)=If(G_i,V_i,V^(i−1))、M^(i)=If(G_i,M_i,M^(i−1))。
令C=OR_i G_i。任一满足C的赋值有最后真guard j；两条同顺序ITE链都选择j，故M^(n)=S(M,V^(n))。多个guard同时为真不影响结论，也无需跨侧双射。
无条件更强形式是M^(n)=If(C,S(M,V^(n)),M)，可逐项归纳；不能随意删除外层coverage条件。
两侧全return使ra=ma=false。若H蕴含rc AND mc，则原D=(ra!=ma) OR (NOT ra AND rv!=mv) OR (rm!=mm)在H下等价rv!=mv：值相等由共同S/M推出内存相等；值不同已经使D成立。
这里不需要额外证明Store8单射，不使用旧互斥归纳或失败的规范双射。

## R5 必须实际闭合的接口

1. 先取得当前运行原coverage obligation的真实UNSAT；SAT/UNKNOWN/未开始/超时不能启用约简。R4历史结果不冒充R5当前证明。
2. coverage来自当前两份完整outcome列表、同一t/ctx、同guard AST/原次序及同H；绑定query、原断言身份、来源与求解返回，不能只消费脱离AST的true。
3. 逐行核全return、64-bit value和同一M的Store8关系；不删困难行、不只核选中路径，也不依赖此前失败的guard双射。
4. 原rv/mv标量ITE保持原语义/次序；不重排、不换guard选择关系、不用独立摘要替代原值。
5. 两侧Store8的基数组、偏移、大小及字节顺序相同；函数名相同不代替共同参数。
6. receipt分别保存原D、约简目标、适用前提与实际当前coverage证据；原H不增加假设，其他memory-access/ABI/f6/invariant/cutoff义务不删。
7. 保留原7主义务、全部资格期望及1MiB/60s等帽；结构不符/资源耗尽仍不完整，不能默认目标false。新结构核验成本单独登记。
8. 固定Python Core/x86和callee/frame前提仍有条件，不能外推hardware ISA、whole affine lowering或production adoption。

必要反例：一侧无真guard，rv=0、rm=M；另一侧有真guard return0，mv=0、mm=S(M,0)。M的返回字节原非零时，值相同而内存不同。因此列表非空或全return本身仍不足，coverage必须保留。

## 源码引用与后续范围

复用已全文审阅hia_safe_core.py：29611B，9d7f95fe06ec70ab984b24c750339b288e421ceb6849c4d2547501b213f8c79b，其_Theory.merge对值/内存使用相同guard次序并以0/M为默认。
复用R4 hia_affine_f7_proof.py：16135B，97f8c01f417c4fe14aca5b688e7c37acb97855799e6192c176be4c39349ef800，原D和coverage构造未改。
本次不包含R5实现、计量、当前coverage消费或最终query执行审查；源码停写后另作窄审，尚未完成部分不标通过。

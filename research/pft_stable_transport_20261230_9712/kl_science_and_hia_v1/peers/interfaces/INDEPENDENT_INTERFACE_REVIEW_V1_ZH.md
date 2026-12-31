# KL 新数组审计器：独立静态复核 V1

结论：指定三条科学接口无剩余静态阻断；R1（cp437惰性导入被自身guard拒绝）已修补。绑定freeze 721460133a4e69c5a2ebb62e19291e361033d1fc266e98aa5ce9e85dae5e377d。0资格、0数组、0模型、0旧测试、0源码修改。

## 归档接口

新链read_new_archive→read_arrays→旧npz/npy，未调用旧22成员outer_zip。外层≤31+manifest=32，ZIP_STORED、CRC、local/central header、EOCD、无ZIP64/extra/comment及每成员bytes/SHA均核；与C2 outer2499ada…格式相符。7NPZ/21NPY之外另计7布局/21header视图，所有内包小于旧8MiB cap。旧reader/core与恢复原件逐字一致。

## capsule与新数组

固定八段raw views核offset/shape/dtype/bytes/SHA和26296末端。old44只能声称hidden直接比字节、outside比固定旧SHA、三编辑值来自capsule；不声称重新读取旧完整logits。new32两类共64对，完整hidden/outside直接比字节。新384坐标范数与construction一致，旧V3范数只引用。三字段path/bytes/SHA接线正确；76参数状态属于已绑定生产端记录，非本次全权重重哈希。

## 计数与风险界

六阶段32/32/12/32/4–12/32，总144–152，位置≤450+3S≤6594；call_id、事件、prefix、返回/验证、行SHA及outer/inner账本相符。free按实际argmax接续，首EOS停；分歧不伪用旧hidden。负科学结果可审计通过，候选门仍false。

令三改动的2^-149单位为u，outside=0。四点两两差平方和为4Σu²−(Σu)²；固定极值、其余取中点得2osc²≤该和≤4Σu²。因此振幅KL界osc²/(8·2^298)≤Q界[4Σu²−(Σu)²]/(16·2^298)≤Σu²/(4·2^298)。64次调用均在outside字节相等之后；仅保存logits的精确实数softmax点态界，无人口/知识/全前缀外推。近似F64 KL未重算、不作门。

## R1与范围

已读本机Python3.12.16 zipfile1501/1686与encodings99，确认惰性codec路径。修后runtime516169e1…显式预载cp437；helpers92fe23a…首ZIP前真装guard；test5a6c86…把tiny I/O提前。actual仍仅两输出，qualification仅CONTROLS。8组30helper=11返回19预期拒绝只是静态计划。

全文读13审计Python、复用清单、协议/R1差分、四producer科学源；C2 outer只读指定函数范围；旧cleanup只核SHA。详尽身份/范围随JSON保留。未执行任何资格或真实输入，正式唯一资格、实际request与数组终态仍待根准入。

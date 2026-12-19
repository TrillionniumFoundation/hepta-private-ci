# 固定输入恢复：前缀与阶段 1–5 的实际证据

本目录新增 prefix_actual 的 15 件完整小原件（274027 B）和 6 件正常只读运输原件。独立接收交付为 945f30e；ROOT 从固定 Git 正文做了 115 项额外字符串／JSON／base64 检查，含四页计划原字拼接与全部 14 件小文件原文逐字一致。该 V8 检查没有另行重算 SHA，也没有把解析后的 64 位 stat 数值重新发布为原件；原 JSON text 全部原样保留。

prefix 正常 job1a28a8c49fc-774e-6225 succeeded/exit0；10 个既有前缀共1077242946 B已由已审 worker 在原盘全读核 SHA／必要 MD5及前后stat。实际 elapsed18.034615s／CPU9.285416s；这是当时快照，后续拼装仍须重读原payload。

| 阶段 | 正常 H 终态 | 完整原stdout | 实际结果 |
| --- | --- | --- | --- |
| 1 | 4ebed060af53724f64c83f7cd00af1089f2dc971 | 1a16cd861e066117e614c2120c7beab0a65ee4a7 | succeeded0；16/16，75528230 B；wall79.034365s |
| 2 | d05d3aa1422a039305a4b89b13f51773912b5c9b | 7332e1235d22fb1fa159f8217235654cc44bd0bf | succeeded0；16/16，134217728 B；wall148.897486s |
| 3 | f4d0afc8f90656e62b3ead2252a25cd88c720a7a | 5b8e2a863ea25f932b137a9491ae66723ea1e807 | succeeded0；16/16，134217728 B；wall78.825010s |
| 4 | 4cc2d15961151aea4ff1517a108fbb1873466d6b | 422616efeeeaadcdf25929e670e2baa51a190b0d | failed2；15/16完整，e052在206后TimeoutError；wall161.433040s |
| 5 | a47688647310e882b8e1ca8785f7c63f3d196ea6 | 89e2e20b6297a1a475a3f859ad0611d1ed145389 | succeeded0；16/16，134217728 B；wall135.146939s |
| 6 | 尚无终态 | 尚无完整业务回执 | 正常独立启动job1a28aaf3e9a-774e-63c3；实际start原件附后 |

阶段4写入133169152 B含e052的7340032 B残件；该残件partial_identity_verified=false，不纳入有效覆盖。15个其他完整块保留。阶段5使用原固定plan中互不重叠的下一组块；它没有重放阶段4或改变旧结果。e052独立恢复尚待新源码/合同/原失败绑定/审阅。

阶段1–5均有完整durable正常终态、stderr0与完整stdout，后续逐件metadata收件仍在推进；本提交不冒称阶段1–5的所有小文件均已额外入Git。阶段2/3的原始start响应未从重置前的易失store恢复；所附为冻结请求、实际终态及完整业务原text，不用重构JSON伪造原start。阶段4/5/6完整start原text已即时保全。

完整15模型／16视频仍未拼装验收，encoder及神经训练未运行。全部请求均经正常hepta-runtime且固定900秒／1GiB／100%CPU／nice5；无旧任务重放、无自动下阶段。

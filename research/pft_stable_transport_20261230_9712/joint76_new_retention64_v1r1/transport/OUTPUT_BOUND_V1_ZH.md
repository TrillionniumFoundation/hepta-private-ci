# 原始产物与入口的固定上界

单位为 byte；MiB=1048576。这里是冻结上界，不是新实验产物实测。

## 科学层

R1保持原科学预算。四份NPZ的12个NPY payload合计25822208 B；四份完整NPZ合计不超过25825000 B。17个许可原始文件合计上界29740776 B。source bundle上界262144、freeze65536、manifest65536、保守ZIP开销10646，共30144638 B，小于30MiB=31457280。原外层OUTER_RECEIPT≤262144。这一层保留全部64×50304父logits及64×50304候选logits、hidden、call_ids、完整科学结果、事件、stdout/stderr和source/data；不以只存summary节省预算。

## 新transport层

成功时嵌套整个科学archive的原字节，不重新解析任何NPZ。六个对象及上界：

| 对象 | 上界 |
|---|---:|
| native/RESULTS_ARCHIVE.zip | 31457280 |
| native/OUTER_RECEIPT.json | 262144 |
| SOURCE_ARCHIVE.zip | 131072 |
| TRANSPORT_ENTRY.py | 131072 |
| PREPARATION.json | 65536 |
| INPUT_PATHS.json | 8192 |
| 六件合计 | 32055296 |
| 外层ARCHIVE_MANIFEST.json | 65536 |
| ZIP保守开销 | 8192 |
| 全部预检查上界 | 32129024 |

外层ZIP_STORED硬门为31MiB=32505856；entry名字全部短ASCII、无extra/comment/ZIP64，实际最多7条（另设8条cap），8192覆盖headers/central/EOCD。归档关闭后再读全文件检查实际31MiB门和SHA。每个输入有独立cap，不靠压缩率维持全原始数组上界。

外部OPERATOR_RESULT硬门524288。两条collect artifact总门32505856+524288=33030144，低于32MiB=33554432，剩余524288。正常profile不扩容。科学outer stdout≤262144、transport最终stdout≤524288，合计≤786432；不把它们算作另外一份数组归档，也不把provider console的物理传输字节记作已测。

本次已完成的纯字节组装：源ZIP70678，entry127974。entry的更严131072门留3098 B；正常262144门留134170 B。ZIP原始source266848≤科学source bundle的524288 uncompressed cap。所有可执行源码仍完整嵌在entry；源码ZIP不是科学数据通道。

## 失败不伪装完整

R1 inventory_complete只在完整scan与全部SHA成功后true。transport另列missing对象、native inventory与all_outputs_complete。部分archive、超限文件或丢失receipt不能因目录中已有若干文件就标全raw保存。file/hash/写盘错误发生时可能无法收取全部原件；本协议保留该失败，不重跑科学来补齐。

只要是完整的负保持测量，归档口径和正结果完全相同；不删除未过1/5000的样本。对请求级别未知终态，不触碰其他任务，也不据本地文件推断云已停。

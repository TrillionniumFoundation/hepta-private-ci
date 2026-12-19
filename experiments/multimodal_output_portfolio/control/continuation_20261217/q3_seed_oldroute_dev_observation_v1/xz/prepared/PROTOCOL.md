# Q3 同 seed 旧路由 dev 58 原件：整ZIP XZ传输
状态：prepared；本包只构造源码/请求/纯数据，没有执行压缩、H进程、模型、codec、AST、CI或ref。ROOT独占正常执行。
基线为已运行338329cd9e3603b51eb0047467aa123e33d81f2b；最终ceb723cf42256cdf94a3b4ba6a482d885a11ea41（177行/8659B）。8组11处仅doc/路径/实际bytes/SHA/输出名/schema替换，正反全文还原；5 helper原字同，算法与资源无差。
输入来自正常STORED实际receipt b09b1c706f74f22e1710249dba099784c486628b（13575B/SHA719417c9b6610035e19ed5bb9914300a73b1342d5ebb00d59d8674822ebb3156）。已独核58文件清单与outer一致、原字16,217,610B；此准备者未读整ZIP内容或重跑科学。
RAW=/home/qian-qi/HeptaRuntimeTasks/ndu-q3-seed-oldroute-dev-preservation-20261218-v1/originals_58.zip，实际16,226,804B/SHA cb9b9df724393d19f699a34d647c82da6c820f02926d94436edd98465fe90f59。computed Git015b47f5aa27abac9b578fbaa147aefae80946c0不冒称已上传。
SOURCE=/home/qian-qi/HeptaRuntimeTasks/ndu-q3-seed-oldroute-dev-xz-wrap-20261218-v1.py；create-only OUT=/home/qian-qi/HeptaRuntimeTasks/ndu-q3-seed-oldroute-dev-xz-20261218-v1。
输出originals_58.zip.xz及receipt.json；新schema为hepta.q3-oldroute-dev.stored-zip.xz-byte-wrapper.v1。原STORED不写、不改路径内容、不执行归档成员。
正常desktop python3.12 -I -S -B -u，120秒/256MiB/CPU100/nice15；内部110秒alarm，继承FSIZE仅收紧为64MiB。无新增AS/CPU/线程配置，外层正常资源门仍必要。
同步单流LZMA2固定16MiB dict、CRC64；完整反解memlimit64MiB、每块65536。拒绝拼接流、unused_data、trailing bytes与错误长度/SHA，原ZIP先全hash再压缩并保持stat，压后独立全流反解还原相同原SHA。
逐目录/输入/输出NOFOLLOW、regular/nlink1、前后stat，输出O_EXCL；继承既有单用户/稳定读范围，不声称原子快照或目录事务耐久。
XZ cap64MiB，receipt cap128KiB，合67,239,936B输出上界不增；与原科学96MiB及源ZIP存储分开。无压缩率、实际时长、RSS或成功预填。
超时/失败保真实partial，可能没有receipt；不自动覆写/重试。complete只在完整反解、长度/SHA、稳定性门后出版；随后仍需正常终态与完整接收校验。
CREATE使用当前data_base64/expected_version=absent/host/path，解码为完整新源；PROCESS只变source路径/SHA及新idempotency_key，其他原字值保持。
本包不改变ablation的同seed/旧route/dev观察含义、已接Q3的train与dev结果或任何科学接受门。参数/压缩器不根据后续结果调整。

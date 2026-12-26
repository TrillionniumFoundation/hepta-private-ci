# NumPy-only probe 与 science 后继的 I/O 和准入

本包为 source-only。作者只做 Git 全文读取、静态文本差分与不可变 blob 保存，未运行 Python、NumPy、Rust、资格、H 或模型；Root 唯一派发。

## 固定来源

原 source_v3/build freeze 是 f464cadfebe78bfd5c5da766a7fa2510a08deaa9，4511 B / 31b1d074cdf975938dffb994583d8ca6351a19fb811384a14a92f318b64a912c。Root 已接受 compile_run_v3，normal ref 16e8545ee1f0c6daf5579c4169d5e187571d1d94。原数据接受4859a5202773a46abf2224fa6bfa193d5556d764，data_run_v1 原件保持。新源码目录 source_numpy_v1 的 freeze 单独创建，入口分别核这两种身份，绝不把新的 Python 源当成原 Rust 编译源。

Root 的系统发现220ff8a65faca589fe43caea34f1e124fee76f52原字加入源码；六件完整file_info＋version.py完整pin，在NumPy导入前全读并核metadata。version中的nanosecond字符串由Python整数解析。已知系统版本仍2.3.5；新库、链接、inode、BLAS及舍入/线程都须新实测。

## 两个独立请求

1. probe：/usr/bin/python3.14 -I -S -B，显式 -X pycache_prefix 指向新probe输出的空子路径，系统site路径由固定源主动插入。只import原科学闭包、读文件、查询线程/舍入；不调用资格、fit、model、native Owner或exp API。
2. science：只消费probe成功完整原件及Root新AUTH；原data与已保全inference执行文件全pin准入后，执行原8资格、原teacher/fit/test/两次认证exp。原5888 sessions、35328 point、5888 paid Emit、2 native Owner、λ1/512fit/128cal/256 exposed test均不改。没有新build或data请求。

AUTH模板的approved=false，新runtime_H/profile/source_publication及所有未读actual仍为空。Root只能填写实际身份/批准，不得据同版本推测旧epoch。probe仅完成discovery但线程查询unsupported时，不能填“1”；science当前合同要求至少一个已实测的int(void)查询且每个为1。所有BLAS/LAPACK/native maps均留原件，Root需核真正使用的后端。

## 文件与失败寿命

24个native源共251380 B，含23payload和一份SOURCE_FREEZE。两个main共享这份固定源码，只分别创建numpy_epoch_v1与science_numpy_v1；Root材料化不得先建这两个输出。旧source/compile/data/失败run均只读，不删除、不覆盖、不补写。

新probe复用原byte_inputs读取/write_new；普通读帽收紧32MiB/1024次，写16MiB；epoch Reader保持独立2GiB/16384次/4100opens、8×512分片、2048文件/4096模块。before后按实测文件大小先验证完整after可容纳。profile≤256KiB、RESULT≤8MiB、MANIFEST≤64KiB；合计上界8716288 B。正常普通读53文件/113调用，上界返回9743336 B、请求9743389 B，bootstrap三个小读另账。所有是静态界，不是已测用量。Python/NumPy隐式import读取由loaded-set身份门及H全局时间/内存包围，未伪称纳入显式Reader调用账。

完整before已成功后，任何查询失败都尝试尚未尝试的after。已开始失败的snapshot或query不重试。原first_error优先，source_after、cleanup、WRITES前缀和H日志完整保留。最后RESULT写入前的byte_IO不包括自身/manifest；stdout的final_byte_IO记录正常收尾后实际计数。晚写/close失败即非零退出，不能由较早passed字段冒最终成功。

科学输出沿原transport：48MiB受限payload、52MiB目录、原32写尝试与6MiB RESULT。质量门失败是可完成的科学负例，不能当作执行失败自动重跑。数值epoch的首末只覆盖其声明的模块/映射/metadata，不主张整个主机文件系统无变化；实际 /proc/maps 地址字符串可变但文件集合/identity/kernel executable必须同值。

## 未取得的结论

这不是科学成绩、物理价格或泛化验证；旧test已经暴露的边界不变。新F64 BLAS结果可能与任何旧环境不同，Rust对当前实际critic顺序F64的逐字核仍原门，绝不改allclose。新科学结果未出现前，不预填actor改善或full recursive NDU结论。

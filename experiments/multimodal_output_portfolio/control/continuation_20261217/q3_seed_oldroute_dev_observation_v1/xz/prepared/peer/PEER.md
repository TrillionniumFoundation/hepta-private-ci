# 58 原件 XZ 适配：独立窄静审

结论：本次固定身份/路径适配未发现静态阻断；无需修改候选。未执行压缩器、原归档代码、模型、codec、AST、H 进程或 CI/ref。本结论不填新 XZ 的大小、压缩率、时长、RSS 或成功。

## 实读范围

完整最终源码 ceb723cf42256cdf94a3b4ba6a482d885a11ea41（177 行 / 8,659 B / SHA256 74cd9b6361221417761ff92bc321ec7013c8e8d6684447952abcfdf3bd594846）、14 行协议、PROCESS/CREATE/ACTUAL_INPUT、8 组精确 delta，以及实际 STORED receipt b09b1c706f74f22e1710249dba099784c486628b 全文。基准 338329cd9e3603b51eb0047467aa123e33d81f2b 正常 Git 原字取回作独立重放。七件准备 payload 加两原件身份均独算相同。

8 组 / 11 处替换逐一核中间身份，正向得到完整最终源，逆向恢复完整基准；仅 doc、SOURCE/RAW/OUT、实际 ZIP 长度/SHA、输出名与 schema。need/stamp/directory/regular/timeout 五函数逐字一致。没有压缩、反解、稳定性门、限额或生命周期算法变化。

## 原件与请求

actual receipt 记录 complete=true、ZIP_STORED，固定 ZIP 为 16,226,804 B / SHA256 cb9b9df724393d19f699a34d647c82da6c820f02926d94436edd98465fe90f59，computed Git 015b47f5aa27abac9b578fbaa147aefae80946c0。58 条唯一正常相对路径、53 child＋5 parent、原字总量 16,217,610 B 和 8 新 bundle 从原 receipt 独立计数。每项长度、SHA 形式、7-stat 形状及 regular/nlink=1 字段均核；完整大整数时间戳仍按原文保存，不经 JS Number 重写。

本 peer 未读取这份整 ZIP 或独立重哈希 58 个正文，亦未另取 outer manifest 正文；这些边界不影响 wrapper 在执行时要求固定整 ZIP 全 SHA、长度及稳定 stat。receipt 内 manifest 字段只与其对应 file 条目作一致性核，不冒称新增全包科学验收。

CREATE 四键为 data_base64/expected_version/host/path，原 B64 解码完整等于新源；absent 与固定 SOURCE 相合。PROCESS 是 desktop /usr/bin/python3.12 -I -S -B -u，加完整 source SHA；新 idempotency key 对应独立目录。这里只核准备载荷和已知字段，不称已 dispatch 或获得成功回执。

## 生命周期与边界

原 120 秒外窗、110 秒 alarm、256 MiB、CPU100/nice15 不变。单同步 LZMA2、16 MiB 字典、CRC64；反解内存 64 MiB、每块 65,536 B，最多 64 MiB XZ 加 128 KiB receipt，合 67,239,936 B。继承 FSIZE 只收紧，无新增 AS/CPU/线程配置。

输入先完整 SHA/长度核，再压缩第二次全读并核原 descriptor/路径 7-stat；输出 O_EXCL、NOFOLLOW、regular/nlink=1，完整流反解后核 eof、无 unused/trailing/concatenated stream、还原字节总量/SHA 及输出稳定 stat，才写 receipt。输出 fresh，失败或时限停止保 partial，可能没有 receipt；不自动覆盖、重试或重跑科学。源自己的 SHA 绑定不是目录原子事务或新 provenance 授权。

独立 403 项文字/身份/JSON/原件 metadata 检查全过，检查原件 61eff6bf3bebd336291959dfa4d9161eb5106bcb。实际资源可行性及新 XZ 原字仍须 ROOT 正常运行/接收。此次适配不改变同 seed 旧 route 8dev 的观察语义，不替换 accepted model，不把因果对照变成新接受门。

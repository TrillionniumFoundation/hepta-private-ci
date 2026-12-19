# 三视图 490 原件归档器：独立窄差审阅

## 结论与固定范围

本次八处纯身份／计数差分未见静态阻断。可以交 ROOT 按正常数据任务审核派发；本审阅没有启动归档器，也没有验收其未来磁盘读取或 ZIP 原件。

- 最终源码：c28f9327ea850a88838a25bb3db1045197695b26，373 行，18,634 B，SHA256 f0bf43dc6557c4914f41c2af0c16857695c6d18bffdc1887085919ae342749ad。
- 已审基线：2b0dab51467d9e874eb80522176e31784bb4bc22；原独审交付 ed1d276b21110819a9d2ded5e4036d3ed66e3fb2 继续保留。
- 新包：99ad8d6094a0ad3e23c3945145889fc9f345972c；精确差分 8dc0353d2b1a11fb90913e2879e98fe65fe42508。

## 独立核对

八处 before/after 均只有一个匹配，顺序正向重建新源码、逆向恢复旧源码均逐字相同。17 个未改完整定义独立按纯文本边界比较相同；collect_rows、verify_zip、main 的变化只对应新清单与已知统计量。没有新增上传、模型导入、子进程、科学重跑或网络分支。

实际 manifest f26844f45d3bb71e25e04693b90642c4b47cf8ca 全字取回并重算 Git／SHA：73,171 B，SHA256 6c97e35aa1a45a60d07989235391c9d995475adb1b3164cbd6812609997c5d22。独立遍历全部 489 个严格 bytes/SHA 条目，再加 manifest 本身，得到 490 路径、76,072,868 B；按 SHA＋长度去重得到 203 对象、30,318,611 B。17 checkpoint 的路径集合完整，均为 3,308,492 B；7 个唯一 checkpoint 包含指定 initial，因此为 initial 原字＋6 个 XOR。对象加 INDEX／source／RESTORE 三件恰为 206 个 ZIP 成员。没有读取这些参数 payload 或推断其数值内容。

实际父 receipt 186569a65e1c6eb1fbda13bdada44bcaef9b7085 全字身份重算为 10,851 B／SHA256 9a3d8383031c1b5f384965f336bfca98cd6bf307f53342d98855cf963c86dc36，与 manifest 的 parent_receipt.json 完全相同。选择性核对 passed、child_started、group_absent=true，deployment_accepted=false；这只是原件所报状态，不替代 ROOT 对正常 H 终态的认证，也不把成功科学作业当作 490 payload 已接回。

完整 PLAN、PROCESS、协议和预算已读；CREATE 四个支持字段及完整 base64 独立解码后等于新源码。输出 task／exclusive output_01 与原科学 run_01 分离；source SHA、path、cwd、唯一 idempotency key 互相一致。

## 资源和失败边界

原 180 秒外层、170 秒共享内部截止、1 GiB、CPU100／nice5、单原件 4 MiB、ZIP 64 MiB、INDEX 2 MiB 均保持。总输出上界仍为 64 MiB ZIP＋2 MiB INDEX＋2 MiB 失败 partial_index＋两个 64 KiB 记录，即 71,434,240 B（68.125 MiB），源码 staging 另 18,634 B。该预算不计作原科学 96 MiB 的扩容，也不保证压缩率或一次完成时间。

逐原路径 NOFOLLOW、regular/nlink1、完整 SHA 与前后 stat7、每别名独立读取、ZIP CRC 与 XOR 全恢复校验继承原审。成功后 ROOT 仍须完整接收和独立恢复。跨文件原子快照／未来 lease 不在保证内；失败 prefix、旧作业及旧归档历史保留。最终出版已撤 alarm 的既有范围仍由外层截止约束，硬终止可缺最终 JSON。

本次不审科学效果、未保存 soft checkpoint／完整 logits，不把三视图修复拒绝解释成不可行。全部 actual disk/archive/terminal/reception 字段仍 null。0 候选执行、AST、H 调用、ref 变更。独立纯文本／JSON／hash 检查 57 项均通过。

# HIA v2 固定字节材料化

本包只将已发布的 44 个源文件与 Root 已批准的 AUTH 写入新的固定位置。它不解析、导入或执行科学 payload，不加载 ELF，不调用模型、FFI 或资格。原科学失败与旧目录完整保留。

## 固定来源

科学源提交 a38532bdf31e1b756cf5bb02ad761929d08f1cb1；原44项映射 blob 29c98e907ad393472281dd713bdd168b99f81c1f。批准 AUTH 来自提交 8dd8b83d28a59e53166720cde323add11addaa9d，blob a99a86b1b94943f77ec5d4d7fb2addd59ea3daed，19583 B，SHA256 5d6d0ede5ccf61733731c1a8398849bb91868915f03c8e4050aa1da9d8454c33。与模板仅 source_review_complete、previous_results_review_complete、source_publication 三字段不同。科学请求提交 b3524e69d25d77e685ac579b36463a27976262ff 由 Root 单独掌管，不由本包自动执行。

继承已审的 337 行材料化器 3b7434d39f9beb0f0659ec1a8bbd1c7f3ca50ff8，原提交 e43dba5f2097280d1694946e80cba26a1ddec847。精确差分仅 3 hunk、+8/−8：三个新位置、45项静态 SPEC、STDIN 长度/哈希、两个固定总字节断言。函数、控制流和全部资源帽保持原字；正反重构均逐字相等。

## 唯一目的地和调用

现存基目录：
/home/qian-qi/.cache/ndu-single-path-generation-282018167c22-v1

新 source 为 at_hia_binding_source_v2，新 AUTH 为 AUTH_at_hia_binding_v2.json；科学 output at_hia_binding_run_v2 必须在材料化首末均不存在。科学 runner 后续才可创建 output。

唯一材料化 key 为 ndu-at-hia-binding-fixed-stdin-v2-282018167c22。精确 H_REQUEST 使用 rog、/usr/bin/python3.14、-I -S -B -c、固定完整脚本文本和完整 STDIN；120秒 / 256MiB / CPU100，脚本工作限100秒。不修改任何请求字段，不自动再派；未知工具结果只能按原身份查回。

STDIN 775847 B（ac5a16f5a97ab3089b39f58ea3383982d6b4ad4da9d24aafc8e05c9fbb44625b）包含45个规范base64 payload，44源560547 B加AUTH19583 B，共580130 B。ELF 13720 B 原字节不变，部署名 libat_q52_control.so；Python模块仍 at_q52_control.py。没有修改原 build/machine evidence 的历史名称。

## 写前、写中、收尾

先验证完整 STDIN/SHA、精确成员与顺序、每个payload的全SHA。通过 nofollow dirfd 定位固定现存根，并确认 source、AUTH、output 均 absent。15个原科学输入共14817999 B，全部完整SHA与稳定metadata核同后，重新核三个目的地 absent，才允许首个 mkdir。

仅创建一个0700 source目录，44源与AUTH均 O_EXCL/O_NOFOLLOW、0600、普通单链接；每个完整写入后 fsync，在同一个 O_RDWR fd 完整 pread + EOF 哨兵回读，再同步父目录。最后重读15原输入及45新目标，核首末metadata/全SHA和原held目录身份、精确44项source库存；output仍须 absent。无覆盖、删除、回滚或自动重放。

材料化失败仍保留首错、pending阶段、已创建前缀、实际写入数量、逐件readback、首末观察及cleanup错误。短写/短读逐请求预算照记；耗尽或终止可能无法完成全部收尾，不能由部分结果推成功。stdout超过128KiB时压缩报告且强制失败。POSIX身份检查并非排除未知并发writer的全局锁。

## 固定账本

正常非短读写：
- stdin191次，535次读取总计；请求31578714 B、实际返回31572105 B。
- 233次open与close，561次stat；45次写入580130 B。
- 45次file fsync、46次directory fsync、1次mkdir、1次scandir/44个条目。

上界仍为256 opens/close、1024 stat/read、512 stdin calls、40MiB显式请求读、1MiB stdin、45写尝试/256 writes/1MiB请求写、45 file fsync、46 directory fsync、1 mkdir、1 scan/45entries；stdout128KiB/32writes。相对父正常路径仅新增1次stdin/read、7326请求读字节、5385返回字节和1615写字节。解释器/stdlib内部I/O未伪称逐系统调用实测；整个进程由原 H 限额监管。

## 验收

Root须收原H完整终态、完整stdout/stderr及EOF；要求 passed=true、first_error=null、errors/cleanup均空、preflight_complete=true、45 created/verified、15+15输入、45target-after、44库存、written580130、fsync45/46，output absent，且原SCIENCE输入所有首末pin相同。当前 actual H/result 为 null；本包没有产生任何模型或FFI结果。科学阶段应继续原已批准 v2 请求，绝不把材料化通过记为科学通过。

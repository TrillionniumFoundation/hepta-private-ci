# Fixed39 第二次显式缺片续传：v3 准备合同
版本：hepta.encoder.fixed39-second-continuation.protocol.v1。仅源码/纯数据准备；未执行候选、未 H、未改 Git ref。
## 1. 已知事实与新身份
1. 原 job 1a28c698725-774e-7343 在 01_download 的 360.02203538408503 秒子窗超时，正常 parent failed/1；安装尚未开始。
2. v2 job 1a28c891074-774e-74a8 在 01_missing_download 的 360.0221447269432 秒子窗超时；正常终态 failed/1、outer timed_out=false、完整 stdout 19194 B、stderr 0。
3. 两次 leader 清理均 -15、group_absent=true；这只绑定各自已知进程组，不泛称全主机静止。两个失败 receipt、正常 START/STATUS 与所有已取得原记录不改写。
4. v2 receipt 9256c9d4541eff96cb95fe46553546c525810671 的全字 SHA256 为 70e28ea7c7d580a4ac8614770d98400f732ca8a3c28b9a5cf3a5bdb53fbdaed4；正常 STATUS 为 d1f2deaa3e3cf29c59eefe5db19f501d557890f9。
5. 本候选为全新 root /home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-missing-20261218-v3；新 flat parent/child 均 v3，独立 idempotency key。两旧请求永不 replay，旧输出不覆盖/删除。
6. scientific TARGET 仍 /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv；必须不存在才创建。未安装前所有 environment_restored/encoder_accepted/science_executed 均 false。
## 2. 精确来源与覆盖
7. 原 39 包版本/官方 URL/whole SHA/size/内部 METADATA/runtime_lock 完全不变；原固定 PLAN 358477faba9bb725d0b38d639e3ab2ef65e094e2 与 INPUT a879fed7f98100f310358ecdc72548ca240af4d5 仍逐字绑定。
8. 原 62 完成记录共 96,244 B；其声明的 payload 为 57,905,786 B。v2 的 24 完成记录共 38,920 B；其声明 payload 为 168,127,699 B。
9. 24 IDs 精确为 c000–c019、c021、c022、c023、c025。原 v2 的完整 34 请求 PLAN 7630e2e47c4c370d19d83a761887410da881c3d0 保原字；不重新编号或重新合并。
10. 新集合仅 c020、c024、c026–c033：10 请求（9 Range、1 full）、59,617,985 B；每请求至多 8 MiB，覆盖 torch、torchvision、transformers、typing-extensions 四包的余量。
11. 57,905,786 + 168,127,699 + 59,617,985 = 285,651,470 B。旧 62 原 ID、24 所含原 ID 与新 10 所含原 ID 共同精确覆盖原 287 个逻辑片一次；20 wheel 逐包连续无缺口/重叠。
12. 19 个已复制 whole wheel 仍引用第一失败 task 的明确原路径，共 4,124,324 B，不重新下载。最终全 39 wheel 共 289,775,794 B。
13. 新 stdin 是扁平的 589,766 B；不递归嵌套整份 v2 INPUT。raw H 字符串/宽 stat 数字原词保留。输入上限从旧 2 MiB 收紧为 1 MiB。
14. Parent 全字读取旧 v2 的 513,415 B input.original.json，核其固定三字段身份，并逐字段比较其中原始字符串与新扁平输入；原文件留在原 task，不宣称已复制为新原件。
## 3. 任何新网络前的准入
15. Parent 原 source、stdin、helper、child、两次 START/STATUS/receipt 及旧计划均绑定；两次业务必须实际失败于下载前安装，不能用任意 caller success 布尔替代。
16. 原 62 record 及新 24 record 必须与各自原 receipt 的 evidence size/SHA 一致，并全字读取当前已知旧路径比对；完整标志、一次请求、response_admitted、写入长度/HTTP 范围也逐项核。
17. 所有 62+24 payload 在新 GET 前 full SHA256/size/stat 重读；需 regular/no symlink/owned exact path，完整前后 stat 稳定，并匹配原 disk_identity。当前观测不是不可变租约。
18. 19 原 whole wheel 也在新 GET 前 full SHA/stat 核验，然后仅复制到新 task，独立读回核 whole SHA。旧 v2 的重复 whole 副本不作为隐式替代输入。
19. 任一旧完整片/record/source 失配即失败，不自动把它改成新下载范围。未列入且未证完整的旧 partial 不读取/拼接；未知旧网络成本仍 null。
20. 原 helper 89988ff0a77aadd1f4a5c45ac26edacdc3ad92f3 只按固定字节加载定义；START/ROOT/R/ACTIVE/UNSAFE/EVIDENCE 指向本次状态，原 process-group 清理逻辑不改。
## 4. 网络与时间资源
21. 本次正常 H 外层 900 秒、4 GiB MemoryMax、CPU 100%、nice 5；parent 共享 checkpoint 840 秒。系统 Python 3.12.3 与 8,014,048 B 固定 binary SHA 仍不变。
22. 新 download 最多 360 秒且扣实际剩余 840 秒；4 network threads、20 秒 socket、10 个固定请求、每请求至多一次；无 retry/redirect/Range 200 回退，无凭据/路由/profile 修改。
23. 源沿 urllib 默认环境代理；只允许冻结 files.pythonhosted.org 与 download-r2.pytorch.org HTTPS URL，无 query/auth/fragment。CPU wheel 原 ETag/Last-Modified 继续精确验证。
24. Range 必须 206、精确 Content-Range/Content-Length/总长度/identity；full 必须 200 且无 Content-Range。正常完整 body 流写、fsync、独立全盘 SHA 后才发布完整片。
25. 任一传输或 record publication 错误设置 ABORT；在途请求到下一 checkpoint 协作退出。外层 parent 原 TERM/KILL/进程组观察保留；硬取消可能无完整最终 receipt。
26. v2 的 8 MiB 请求实际耗时有 5–7 秒也有 125–200 秒，不能保证新十条一定完成。360 秒不扩大；失败只保全已有完整片及原失败/partial 身份边界，不自动续任务。
27. 仅此三次 restoration 尝试的外层预算合 2,700 秒、下载窗口合 1,080 秒；不声称总成本仍为一次 900 秒，也不包括更早环境任务。
28. 两已知 parent wall 合 721.9861551360227 秒、aggregate CPU 合 16.332933 秒；各原 float/cost 原文继续保存，未知未落 record 的 partial 网络成本不填 0。RSS 不相加。
## 5. 全文件组装与离线安装
29. 使用旧 62 + v2 24 + 本次 10 的显式原 record/路径/身份；组装时再次 full SHA/stat 重读，每包连续范围与全长/官方 whole SHA 均严格一致。
30. 分片是传输方法；RLIMIT_FSIZE 必须允许最终单文件 196,253,677 B，不更改 limit、不用分片规避整 wheel 准入。
31. 组装到新 partial 后 fsync；独立重读整个 wheel 验证全 SHA，才成为新 wheelhouse 的完整原件。final whole 39 名称集合精确，无隐含 cache/wheel。
32. 所有 whole wheel 的唯一顶层 .dist-info/METADATA 全字核到原官方 metadata 观察针；源码 wheel_metadata 与组装/copy_whole 函数不变。
33. 新 TARGET 用 venv --without-pip --copies；三个 Python 副本全 SHA 同原系统。官方 pip wheel bootstrap 来源 5991326115fe5026470165b387ba2bc78bceb006 保留于原闭包。
34. offline pip 仍 --no-index --no-deps --require-hashes --no-compile；bootstrap 60 秒包含在安装共享 360 秒窗，04_install 必须正 remaining，所有命令也受同 840 秒余量。
35. pip check、实际 layout、39 包完整安装 RECORD/路径/全文件 SHA、十 Transformers 固定源码与 runtime_lock 均沿已审原 helper；不导入模型，不测试 ABI。
36. 只有实际六命令成功/安全组清理/全部 whole+metadata+RECORD+lock 通过才 environment_restored=true。新实际安装 receipt/正常终态随后仍须 ROOT 收齐；旧 V6 安装历史不能冒充本次。
## 6. 原件与边界
37. 每次完整记录、两次 history、所有来源身份、新 current reuse validation、copied/assembled wheel 账、命令 stdout/stderr/清理原件均留新 task；原 helper final failure publication 路径不改。
38. evidence/sources/download_records 的 8 MiB 是最终 receipt 写前的事后观察门；另 final receipt 至多 2 MiB。两者不是 OS 磁盘 quota、不是硬取消时完整出版保证。
39. 226,033,485 B 已声明完成网络 payload 必须实际重读才能复用；此前 Git 元数据检查不代替本次磁盘验证。大 payload 不回传此会话。
40. metadata/readset 的新内存与临时 parsed 对象不等 raw-byte cap；4 GiB 是正常 H 实际上限，当前无峰值或成功保证。
41. 两个失败的 prepared training 绑定继续不可准入；本候选也不自动启动 P/E/训练。新成功后另绑定真实 runtime receipt/锁/正常终态及安装来源。
42. 本版本父 460 行、child 230 行；父 16 组和 child 6 组精确可逆替换，父 10 个函数、child 9 个函数逐字不变；无候选 AST/import/执行。
43. CREATE 只有 host/path/data_base64/expected_version 四字段，新路径 absent；source 写入与 process_start 仅 ROOT 正常接口执行，本包作者未调用 H。

# protected-reference 离线资格：原入口的最小扩展

## 状态

本包为 SOURCE ONLY。7 个 Python 源与两个计划已经写入 qualification_v1；只做完整字节回读和静态审阅，没有 import、AST、资格执行、成员解压、模型、provider、网络、安装、H 进程或 Git 操作。生产 candidate_v1 三源及原 source_v1 冻结包未改。

这是原 run_once.py 的后继，沿用同一个普通资格进程、输入首末 SHA、固定解释器、原输出/时限和错误报告；没有新进程 owner。新增的 ReferenceFS/CreateFS/record fixture 是内存模拟，既不创建 /owned 路径，也不申请或改变真实目录权限。

## 固定清单和预期结果

旧 CASE_PLAN.json 逐字不变：78 项、318 检查、预期 5 接受和 73 指定拒绝。fixture_fs.py 与 fixture_bytes.py 也与 6c0004cf 已发表源逐字相同。旧实际日志及其成功/失败身份不改；源稿当时的 qualification_real_runs 字段不被拿来冒充实际 H 收据。

新增 NEW_CASE_PLAN.json 固定 P01、P02、N01…N28，共 30 项、180 检查，预期 2 接受、28 指定拒绝。两段合计预声明 108 项、498 检查、7 接受、101 指定拒绝；这些数字现在是期望值，尚无实际结果。

每段独立保存 summary/cases。先跑完整旧 78 段并核全部原断言，再跑新 30 段；异常、全部负项、未运行数量和首错均保留。只有两段所有检查通过，程序才返回 0。新段需要检查预期异常类型与错误前缀，不能把任意异常算作负例通过。

## 七参和原 78 项兼容

直接 verify_copy 与抽出的四个原 LoadedClosure 方法均接入当前第七参 registered。fixture 的 installed 文件仍使用原 REFERENCE/known/stat；保护 reference 有独立 inode 和证明。LoadedClosure.close 原方法在 fixture 内实际调用，而不是只检查新 helper 的返回值。

原六项 reference 目录观察 case 名称、错误规则和检查数不变，注入点从旧 /usr/local/lib 移到模拟新参考父目录。它们继续检查 root-owned/no-0022、重查 inode、实际失败 stat，以及主错加 close 错；这对应新权威 reference 路径，不能解释为旧 /usr/local/lib 已真实修复。

其余 provider/ELF/maps/known/close case 保留原意图。旧原源方法由受 pin 的当前完整 loaded_closure.py 提取；新的 record fixture 同样只提取已绑定官方源中的 record 与其纯解析依赖，不导入 OfficialWheels 整模块或创建 HTTP opener。

## 新 30 项具体边界

P01 使用真实固定 wheel 字节，调用实际 prepare_reference，但 OS/路径全为显式模拟；强制短写、完整 fsync/readback，再执行七参 verify_copy。P02 执行原 record 方法并验证第二次命中 cache 不增加获取、解压、创建或写入。

N01–N04 覆盖固定 receipt、完整 tail、whole SHA 与 RECORD。N05–N08 的真实变异 wheel 必须先被生产 whole-SHA 门拒绝；这些 case 明确记录后续 parser 未执行，绝不移除或 mock 掉生产 hash 门来声称来源准入。正常 P01/P02 会执行固定 archive 的完整 99 头闭合及单成员解压。这里没有声称深层格式变异分支各自独立跑到。

N09 检查 32MiB 中 reference reservation 超额的实际 record 路径；后续普通 RECORD/jieba 计入相同 reservation 的两处表达式保留源码审阅边界，不冒充又执行了另一份分发。N10–N18 覆盖非规范输出、缺失/链接/非 root 祖先、create-only 冲突、零写、fsync 和父路径改变；原 78 同时覆盖 no-0022 与其重查。

N19 必须保存已经返回的第 704,289 字节。N20 保存 1,000 B 部分写入、原 write 错和随后 close 错；N21 是单独 close 失败。N22–N27 检查 installed、owned root、protected inode、双 inode 混淆、provider hash 与原最终 all-known close 门。N28 从原 record 方法触发 write 主错、descriptor close、失败日志以及 response close 三个后续错误，保留 write 首错及全部 notes。

结果中的 mock reads/writes/close 是模拟接口真实返回的账本，不是 provider 物理成本。真实资格进程的 CPU/墙钟和读取源码/wheel成本另由原入口及实际 H 记录。正例会显式保留 actual_protected_directory_admitted=false、actual_provider_directory_admitted=false；ROG 普通目录没有被当作 root-owned 云目录通过。

## 输入、运行预算和停止

固定 14 输入角色：7 资格模块、旧/新两个 case plan、当前 provider/loaded_closure/official_wheels 三源、已有固定 wheel 与同 SHA 官方 receipt。runtime 沿用原 123 个 stdlib/映射文件和固定 /usr/bin/python3.14；首末总 138 pins。receipt 使用已完整读取的 ba1f 保存副本，与旧 A34 fixture 的 903 B/SHA 完全相同；没有新 acquisition。

外层仍是 60s / 256MiB / CPU100%，内部 45s，输出 2MiB。BUDGET 给固定输入首末与额外 fixture读取的成功路径字节上界；这不是新宣称的内核 aggregate I/O 配额，原 exceptional identity 读取的部分字节接口仍不暴露，不能补零。新模拟 write/read/close 失败账本则逐项保留。

固定 wheel 的解压是后续离线资格的新实际工作，不是模型或 Native 执行。本轮没有做任何解压。所有既有模型、云账户、UNKNOWN、安装目录和源树不操作；资格失败保留新输出，不改 key 或重放旧请求。

## Root 后续操作

先完整审阅并发表新 source 与生产三源，按 SOURCE_MAP 复用不变源的正常 Git 内容；再从 QUALIFICATION_FREEZE.template.json 另写 QUALIFICATION_FREEZE.json，只填真实 source_publication。模板中的 null 不可运行通过；本次未创建实际 freeze。

QUALIFICATION_REQUEST.json 固定新输出和独立 idempotency key，参数仍是原入口格式。Root 唯一派发、读取实际 H 三旗标/双 EOF、完整 RESULT/MANIFEST。旧 78 的历史实际成功不代替当前 108 的真实结果；当前源码完成也不表明新云目录或 provider 可用。

# 固定 Z3 wheel 离线物化 v2
1. 原v1已实际FAILED/exit1，zip_unique_members；两次官方GET与whole-wheel SHA已通过，未解包文件/导入Z3/probe。v2为独立create-only修订，原v1源码/源freeze/旧H/RESULT/wheel与empty site全部保留。
2. 本次仅消费PARENT_INPUTS.json固定5件原输入：wheel、原PyPI JSON、SOURCE_RECEIPT、失败RESULT、原SOURCE_FREEZE；逐件首末完整SHA。原RESULT.passed必须false、首错必须原值、source前后相同；原两GET完整身份与receipt及原版本JSON交叉相等。不会把旧失败说成成功。
3. 输入wheel仍29268352B/SHA7e103a6f203f505b8b8b8e5c931cc407c95b61556512d4921c1ddc0b3f41b08e；无下载/重试/换源。网络helper已移除，entry audit拒绝socket/urllib/http.client与Popen/system/spawn；实际新HTTPGET/新网络body均须为0。本次不import/执行任何wheel代码。
4. 修复仅区分51ZIP条目=44原普通文件+7显式目录。51名字唯一；44文件集合/每件SHA/大小/全部44行RECORD/原metadata Name Version Tags等门保持；不是44条目加任意目录。
5. 七目录exact名单/全部属性在WHEEL_SPEC.directories，来自本次原wheel中央目录：Unix S_IFDIR|0755、DOS directory bit、create_system3、flags0、stored、CRC0、compressed/uncompressed0、extra/comment0；逐名核完整属性，读该local成员至空EOF。ASCII canonical路径/无links/逃逸仍拒绝。
6. 新run_v1必须不存在，目录0700、普通文件0600；仅唯一原RECORD归档0664按固定名/全字节接受，不继承组写。末次目录集合也必须exact7；普通文件exact44、每成员再次完整readback，wholewheel末次SHA同一。
7. 原wheel中的.data/data/bin/z3只在site保存原成员，不装bin/不进PATH/不执行。原44文件没有独立LICENSE，METADATA与所有源内注记全保留，不伪造未提供license。新site输出不是系统安装/ABI证明。
8. 源freeze绑定7输入（含entry本身/三py/四JSON）及原Python3.14.4完整SHA；source目录exact3py，-I -S -B。预加载标准库后只导入已核两个helper。源/Python/5原输入首末全核；原模型/Native/HIA/SMT/测试均不执行。
9. 延续原上限：工作180s、最终200s、H210s、512MiB、CPU100%、初始空闲512MiB、输出128MiB。零网络；旧wheel直接读取，不复制新29MB大包。I/O返回后check不是声称即时内核抢占。成功仍要求实际H0/完整三终态/双EOF及RESULT全部门。
10. 首错保持，最终source/原输入变化为失败，证据写失败经stdout尽可能保留原首错与次错；任何partial或H非0不准入、不自动重跑、不复用v1 key。RESULT写入前时间/bytes是对应窗口，不冒称包含最后写入。
11. 新site=/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v2/run_v1/site。仅Root核实际成功后，将本次RUNTIME_SELECTION.json按原字节复制到既有19文件workflow根，填其原probe请求唯一actual SHA槽；原probe仍只读，不增加安装能力。
12. probe实际通过后，ADMISSION只填dependencies和dependency_control；原materialization仍指完整Hepta V3树、qualification仍指31方法。计算ADMISSION实际SHA后填旧WORKFLOW请求；普通worker的新catalog/context/证据不能从x230或旧negative_u64继承。
13. 原始51条目只读证据与准确v1→v2文本diff在review_v2。中央目录观察只证明ZIP结构，不能替代后继44内容解包回读；当前所有v2源码仅保存/静态核对，作者未运行它。
14. Root唯一负责发布、实际离线物化、后续probe/12+4。v1当时静态未发现问题的草稿保留为历史，明确被本次真实结构与失败原因补正；不将该旧意见写成执行通过。

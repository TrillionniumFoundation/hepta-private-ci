# mixed96 最终装配与科学入口独立静审

## 结论与范围

在本次所读冻结版本中，未发现需要阻止 Root 进入原预声明装配、元数据与后续科学准入的确定源码错误。本结论是静态源码与字节绑定审阅；没有执行装配、metadata、AST、import、资格、模型、NPZ 解码、LP、稀疏求解、Native、HIA、云或 Git 操作，也没有改作者源码。
来源为 /home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_assembly_review_v1；SOURCE_MANIFEST.json 为 3535 B / 547e9629a982f9bdb71ef5839f044d78e7259c35c8feb3b44a2f9411fc5cbf31。全部 24 件 / 181199 B 完整读取，并在审阅结束再读，原文、长度、SHA 均相同。
另完整读取 8 件原入口/helper 与 6 件来源清单/计划/已保存 baseline115 RESULT；详细身份在 SOURCE_BINDINGS.json。ENTRY_DIFF.patch 七段均从实际原文精确重构新文，合计 +78 / −52；旧 assemble_strict_endpoint.py 原字节相同。没有将作者的 AST/H 结果当成本次执行结果。

## 入口与回执

1. bootstrap.py 实际 3560 B / 246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b。prepare_identity、prelaunch、run_once、collect_once 四入口都先读取 3561 B 上限，再要求完整长度恰为 3560 且 SHA 相等，随后才加载既定 bootstrap；旧入口的其余流程按公布差分保留。
2. frozen() 要求完整 SOURCE_FREEZE、实际目录清单与真实 publication 文件的全部 files 对应；回执明确为 github_connector、observed_commit、verified_ref_update_succeeded、normal_ref_full_content_and_blob_equal。没有用 connector 读数伪造 Git 子进程 exit_code。
3. PUBLICATION_TEMPLATE 的未来 commit/files/实际读取字段仍为空；四个请求是明确分阶段模板，不自动串联。Root 仍需以实际 SOURCE_PLAN、SOURCE_FREEZE、正常 ref 完整读回和原 H 终态填入这些槽。

## 装配、来源与预算

4. assemble_mixed96 只调用已固定旧 helper 的字节/JSON/AST/机械引用函数，没有调用旧 helper.main；新增 prerequisite 模块只检查保存 JSON。92 个外部源 684089 B，11 个本地 payload 64958 B，104 个固定数据文档 6116642 B，另加真实 prerequisite packet 与 review manifest，合为 209 件。SOURCE_PLAN 明示元数据后应为 211 件。
5. 已从实际 MIXED_INPUTS 清单独立核其 104 个不同 relative 名、总量 6116642 B、最大单件 908030 B；不读取或重新计算这 104 件的科学内容。本次装配实际执行时才按逐件原 SHA 读取和复制。目的根须新建、路径规范、文件单链接；逐次 read 先预留 extent+1，write 使用 xb、fsync、完整原字节回读；末次再核全部目的文件集合与字节。
6. 逐项重加 BUDGET_BOUND 的保守上界成立：691 次读取 ≤ 768；28523614 B 预留 < 33554432 B；payload 上界 6996761 B < 7340032 B；总装配写入 7652121 B < 8388608 B；元数据后冻结树 7324441 B < 8388608 B。这里的 691 包含 review 至多 32 件及大小上界，不是已执行次数。32 MiB 读帽、8 MiB 写帽在 helper 每步检查；新调用次数和 7 MiB payload 门是明确修订，不沿用旧 512 次/4 MiB 半帽。
7. helper 的 105 s 协作期限在每次读/写前后及 stdout 后检查；失败保留读记录、写入总数与非零退出，不自动重试。32 个机械来源检查仍使用原 24+8 目标/原 consumer 常量、原文件字节；没有为了体积截断科学来源。

## 已有资格的限定复用

8. e96_prerequisites 将 baseline115、mixed20、实际 mixed24 分开。baseline115 的实际 RESULT 与源 MANIFEST/案例顺序/错误预期/零科学字段联接；本次已核其 source_files 与实际 MANIFEST 完全相等、115 名称与固定计划对应。
9. baseline115 只映射 66 个逐字相同 Python，独立比较没有任何 pin 差异；25 个新增或修改 Python 明确列入 not_covered_by_baseline115。mixed20 另核 20 案例、14/9 form 与 verify、3 次原 sparse checker，以及 9 个实际数学来源 pin；这些资格不声称新双角色端点成功。
10. mixed24 使用固定原 H job/digest、RESULT/MANIFEST 和源 manifest 身份，要求完整、无 cleanup failure、首末一致、24 次 form/verify 均返回且 all_slots_qualified。assembly 前后会再次读外部资格结果；运行 snapshot 同样检查，不把普通 passed 布尔单独当作准入。
11. 旧 strict publication/index/完整 proof 的入口保留，预算改名为 legacy_direction_admission；新的 104 文档、30 旧 proof/slot 实例、24 mixed verify、32768 位/有限操作合同另行绑定，不新增 formation、rank、LP 或反向传播。

## 元数据、科学与收尾

12. prepare_identity 在任何科学导入前核原 source/runtime/upstream 首末。RUNTIME_EXTRA 和 SOURCE_FREEZE 写前分别限 262144 B 与 65536 B；两件完成后实际全目录须恰 211 件且 ≤ 8 MiB。RESULT/MANIFEST 写完后另核两件输出合计 ≤ 4 MiB；若此后失败，真实 H 非零不能被旧 passed 字段遮盖。
13. contract 保留科学 child 2400 s、Owner 2640 s、final 2990 s、H 3000 s、CPU 200%、2 GiB 内存、4 GiB 全输出、6 GiB 初始空间/256 MiB 留存。新增装配和 metadata 的帽不改变这一科学合同。
14. run_once 与 collect_once 在此次修改中仅同步 bootstrap pin/读取长度。子进程仍要求原完成/恢复与首末身份；父端仍要真实 child 0、非超时、两流关闭、Owner ECHILD、空观察子孙、完整 saved refold、完整实际库存和最终时限。Collector 已连接已审的新 e96_saved_outputs，保留原 Owner，不添加第二个 owner。
15. 新 96 候选不能与旧 16 个不同候选的历史 TRACE 作逐值相等比较，因此合同明确删去该不适用比较；同次运行 baseline origin、26 物理数组、完整 512 行/叶律/MAC/CE、双角色复制/恢复与五门仍由已审父端核验。旧 TRACE 缺失负结果不因此关闭，cheap 拒绝时 CE/Armijo 仍为空，未完成不能写 all_rejected。

## 实际工作界限

本次工具仅执行完整文本/文件身份读取、文本 diff 重构、JSON 元数据计数与独立报告写入。没有新的进程 H job，也没有 source/科学执行；H 文件工具成功读回不等同 process exit 0。曾有一次支持件合批读取因响应预算拒绝且无 partial，扩大纯读取响应预算后六件完整返回；来源原件未改。
Root 唯一实际派发者仍须保存每阶段原请求、真实终态/双 EOF、源/runtime 首末与所有正负/partial。此次未新增资格层或新的执行 gate。

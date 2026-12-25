# Baseline forward 复用：组合源码交付

## 冻结身份

源码根：/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/candidate_v1

MANIFEST.json：12333 B，SHA256 253b96eefeea1918f2c2e67e9fed8f211b7fee4b6e279b525e514f8903f5e01b。95 payload + 清单自身 =96 件，共731056 B；81 Python /10929行。全部96件完整回读，两次字节身份一致。原 core r2、parent v1、父端 revision02 和原 staged 冻结树保持不变。

新增文件与依赖清单见 DEPENDENCIES.json；95个逐文件完整身份在 MANIFEST，89个复制源路径/身份在 SOURCE_FILE_MAP。旧SOURCE_BINDINGS/RUNTIME/32机械目标均逐项相同。

## 父端收尾最小修订

/home/qian-qi/.cache/ndu-baseline-forward-reuse-source-282018167c22-v1/parent_revision_02/SOURCE_MANIFEST.json：1275 B，SHA256 4d71ec8404d52bfc21c4aabda7a1e1f9d4d799fc543d5b3b42f1bbcae29c4ec1。9件完整源/差分/说明。

修订四文件：backtrack_saved、staged_history、saved_hard_mac_arrays、baseline_boundary_fixtures。主错保持原对象向外传播；数组、历史与基线保存全部分别尝试并记录cleanup。无主错时关闭失败仍拒绝。115案例名称保持，原“主错保留”项扩展到实际父收尾调用；没有新资格入口或owner。

## Root实际资格请求

DISPATCH_REQUESTS.json 的 qualification 是已填准确组合SHA的完整请求。固定 /usr/bin/python3.14，-I -S -B -X 新cache；入口 qualification/strict_endpoint_boundaries.py。120秒、512MiB、CPU100，合作截止100秒。固定158运行文件/30395828 B及解释器SHA由 RUNTIME_BINDINGS 明示。输出与cache使用独立的新 boundary 根，Root先create-only建立父目录。

目前没有执行115资格。Root真实结果必须为同一组合MANIFEST的全部115案例；旧88收据不能满足。之后才用真实新result/receipt填assembly请求，固定S2 receipt与原有资源限额不变。

## 最小装配与发表

assemble_reuse.py仅改原有207行薄接线：同一有界helper、完整current-source绑定、115案例、完整依赖复用；SOURCE_BINDINGS与upstream原身份门保留。ASSEMBLY.patch给出相对原assemble_efficiency的完整差分。

静态集合：装配131件，metadata后133件；必须以Root实际结果确认为准。读取次数保守429<512；32MiB读预约、8MiB写、4MiB源集合门不改。没有实际装配、metadata、prelaunch或科学运行。

PUBLISH_GROUPS提供最少新发表28完整文件分组，其余68件由Root现有正常Git ref中精确映射复用；也提供全96件新前缀的备用分组。每组新增行数<480，最终仍以实际Git numstat<500核验。Root独占Git/实验。

## 新实际可用性阻塞

Root报告只读H 1a2a7c878c5-d253-1b687完整exit1，原staged science/7103/k4/TRACE_000.jsonl.gz缺失。原MF中该文件为5334237 B，SHA1288b884d094e9eee0388ece71616e38450ae8fda19307f778f08f7c609fdcd5。此处没有已核完整staged归档来源；旧strict或六失败归档不能冒充同一原件。

资格只读源码/合成输入，可以由Root先执行；等价科学比较必须先由Root找回全部精确历史原件。保持306输入/两遍612读、全部8192行和三次CE历史门；不重跑旧科学、不用SUMMARY补行、不删除负项。

交付后本代理等待Root真实115结果。新16trial forward节省与wall/CPU均未观察，不宣称当前已提速。

# T22 parent/stager 窄静态补审

结论：在本次声明的载体、collection 与机械差分范围内未发现静态阻断；源码保持不变。ROOT 已独立全文审阅并开始正常 staging，因此这是并行补审，不冒称实际运行通过或启动前唯一准入。

固定对象：parent `78bdec2d6fa938b94bac397d4eabc97734a30ab3`（403 行）；stager `53fea8dd139fe8192bf011896e157dbb06ff7932`（284 行）；RUN `932de3efd7434273382515601b97d12baede0c48`；science INPUT `7f7cd381ca0b36065aecefe1b96a0027a6ff5ac5`。parent/stager 全文已读；driver 仅读 334–452 行的生产返回与最终 publication 接口，不替代 runtime 的算法/真实树 caller 审阅。

## 精确差分与复用

parent 从 f81365d0… 的 8 组、10 个实际命中，完整正反恢复同字；19 个未改顶层函数完整正文相同。stager 从 30e78e00… 的 20 组 offset 差分完整正反同字；从中间 5bea047c… 的 3 组 wire 修正也正反同字，10 个原函数未改。全部核验仅文本切片/替换/JSON/哈希，没有 AST、模块导入或候选执行。108 项独立检查已保存。

## 38 件成功 collection

science INPUT 明确 22 个 column graph，每件最多 4 MiB；RESULT 1 MiB；其余 source/input/verification/receipt/manifest 与 7 source originals 合成恰好 38 个允许名称，独算总 cap **94,896,128 B**。parent 在遍历前核 38/sum；逐文件完整 size/SHA，manifest 的 37 个非自身记录与实际目录严格相等，只有 client exit0、已观察 unit/cgroup 停止、完整 38 名称、manifest.complete 时才能进入成功分支。

成功分支读取实际 RESULT，而不是旧 decision/committed：状态必须是 COMPLETE_FIXED_COLUMN_FORWARD_LAWS，full_trees=22、graphs=22、root_laws=16、weights_updated=false，且 RESULT/verification/process_receipt 的 deployment_accepted 全 false。driver 在写 RESULT 前又核 caller.acceptance_or_deployment=false；其最终 manifest 是 list 形状、manifest_excludes_itself=true，字段与 parent 的真实消费一致。collection 明确 actual_entropy_or_deployment_verified=false，不把完整 forward laws 当实际 entropy/CE 或部署接受证明。

这是固定 **677d** 的 22 个条件策略列；INPUT 明确不覆盖新 583913 fixed55 checkpoint。原 κ 仍单独绑定 95899。此补审没有重算 22 棵树、1672 次 head 或法则数学。

## 生命周期与资源

原 normal H 外层 660 秒、128 MiB 与独立科学 user unit 的 595 秒/1 GiB/MemorySwapMax=0/CPU100% 保持。RuntimeMaxSec、有限 start/stop、KillMode=control-group、SendSIGKILL、固定 unit/source-input description、实际初态 cgroup 观察和最终停止证据均沿已审函数原字。client 退出不等于 unit 停止；unknown 仍保留，未加入重试或旧 unit 操作。

science 单项成功 cap 加 524,288 reserve 为 95,420,416 B，小于 96 MiB；carrier 自身所有允许项 cap 和为 5,472,256 B。两者逐项 cap 和 100,368,384 B 仅是声明目录范围的有界合计，不称共享 cgroup、全进程 RSS 或全磁盘硬配额。失败仍只保留有界已有前缀与可出版记录，不冒称完整 38 成功。

## Stager 增量

新 wire 先核正常 stdin ≤1 MiB 与完整 SHA，再核 base64 压缩体 identity、zlib 单流 EOF/无尾/无未消费输入，以及展开 ≤2 MiB 的完整 SHA/Git identity。不会为了 wire 增加科学执行。14 个 inline、73 个 train bank 原件、4 个原 metadata 解包、原 failed59 XZ 拷贝及环境/原始输入/源/最终报告构成 95+1 文件；不解 failed59，也不拷 recovery44。七模块固定路径和 Git/size/SHA，metadata ZIP 四个固定 member 的 size/CRC/SHA、最终目录全量复核仍在。

本 peer 已读并核代码界与 20+3 差分；**没有重新取齐/解开 913105 B wire 的全部14 payload，也没有重新认证96项实际 staging**，该部分保留 ROOT 的独立原件核和实际回执范围。没有另行 H、模型、测试、编译、ref 或部署操作。

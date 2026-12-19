# 批 slot Hildreth V2：worker / parent / 物化与资源独立静态审阅

结论：在下述实际阅读和纯数据核对范围内，没有发现阻止固定 V2 候选进入一次正常受限运行的静态阻断。没有执行候选，也没有把来源核对或有限计数当作时间、内存或科学成功。
1. 唯一候选 DELIVERY：`35bc85aaa2d1aa814b7e2834cca14f8d9bef1257`，33 件均正常 Git 完整取回，合计 1,320,052 B；全部 bytes/SHA256/Git blob 身份独核一致。
2. worker `a7e901fa7fa4546aee798c36ef16d050a97bdc60`（580 行 / 33,502 B）和 parent `ae470c33d31e04f5cfa6350786b864bd8752cba7`（561 行 / 36,444 B）全部正文已读。
3. 全文读正常 materializer 108 行、METHOD_AND_CONTRACT 34 行、BUDGET 332 行、RUN、SOURCE_CLOSURE、PROCESS 与物化请求；其余交付文件逐字身份核，不把 README 或作者静态 checks 当本人的源码推论。
4. 新 model `9c47234440eebd7d399b041f74fb47a5571bd6a1` 只互补读 sparse_text_candidate 与 repair_text_roots 的完整计数/返回接线及相关声明；全文算法/数学由 control 的独立 peer `a09c8c01f6d67617f63f8d91e587c893d905bb12` 覆盖，不重复冒领其范围。
5. 纯数据独核 `da68009e86b8ded9d17b84c9df28496e7f7fdf4a`：353 项全部通过，另附 3,073 行完整整数前缀核对表；不是 Python/Rust 测试或模型运行。

## 精确增量与真实来源
6. 正常取 V1 worker918b、parent21d、RUNb34d、materializerc58d、modelb004 全原件；worker11、parent16、RUN2、model6 替换均独立正反逐字相同。
7. materializer 仅 10 个 TASK 路径替换，正常原108行生命周期不变；8 个外部原件路径不变。20 个 worker/parent 辅助函数逐字同，其中资源准入、完整输出 schedule、inventory、bank/source读口均保留。
8. 九 stage 原件完整闭包 180,114 B；五 science manifest 的 byte/hash/Git tuple、parent→manifest/admission/phase SHA 与 PROCESS 实际 argv 全核同。
9. RUN 除 schema 与新 task_root 外，其余10字段和前代逐值相同；原 P/E/bank/解释器/runtime 来源与限额不偷偷更换。只确认固定原件关系，不重新认证外部 producer 或当前远端环境。
10. MATERIALIZER_INPUT 的18份 base64 全部解码、独立 SHA/Git、再编码同字；10新source/RUN逐字对应候选，8外部原件与 RUN 固定身份一致。
11. 18 原始 payload 333,860 B，stdin 450,175 B，均在原512KiB/1MiB门；各件≤262144。CREATE 的完整 stager base64、absent、PROCESS -c 代码原文、两个SHA及stdin全部相同。
12. 物化仍单独60s/内部50s/128MiB/1CPU，目录逐层 NOFOLLOW、单链接 regular/7stat 全前后、create-only或已存在同字才接受；失败保 partial，不覆盖既存不同字节，不运行 science。

## 新波次计数与失败前缀
13. 新执行顺序为 view wavefront、同波 position 升序；24 波 sizes 为 11×3、15×3、14×3、10×3、25×3、22×3、14×3、12×3，每扫合369组。
14. 父门确已删除 V1 position-major 部分前缀公式。设 scored=24w+t，groups=369w+sum(sizes[:t])，legal scans=179*groups−scored；每槽 visits 是该槽的同 view 前缀计数。
15. calls 在 bmm 前增加、scored 在评分有限并取回后增加；正常返回允许 calls=scored 或 scored+1，最高1536。完整 score words 采用 calls 的前缀组数×257，不能按 scored 漏掉失败评分调用。
16. 我用独立累加 recurrence 核全部1,537个 scored 前缀与1,536个差一调用前缀，并逐槽核25个 visits；最大 batch 同 calls 前缀一致，完整表附在 checks。
17. 64扫合23616组、4225728合法比较、6069312完整分数，16提案总波24576、完整分数97108992；父/worker 聚合字段与每提案表一致。
18. setup / sweeps / reconstruction / completed_reconstruction 四状态的 nullable setup时间、24..300 Gram调用、重构前零计数及 completed flag相容；正常 setup 预算返回可为零波。
19. 已评分整波并不等于已应用修改；所有组/slot先计评分前缀，dual changes/box calls仅在张量写入后计。标量 helper 异常或未知 Torch/shared deadline 错误仍进入原外层失败，不伪造完整16提案。
20. 只有显式本地 budget/nonfinite/drift 停止或最终有限验收拒绝沿原 unchanged soft candidate；已生成但未通过完整 F32/盒/R8/targets 的文本头不外泄为 accepted candidate。
21. 不把跨槽精确实数可交换证明当作 V1 相同有限时间前缀或 bmm/mv 的 F64 同字保证；新的执行顺序已明确版本化。
22. active_multiplier_peak 是逻辑更新序列的支持计数；geometry_dot_calls 是 setup Gram 缓存计数。二者不等于瞬时内存峰值或所有 dot 操作量。

## 科学门、输出与预算
23. 4臂×4轮、单初始化/deepcopy、8train/8eval、固定输入/目标分流保持；三 gated 仍严格 CE ∧ 四模态固定 μ 正增益，ungated 保原对照，未引入额外候选或回退训练轮。
24. 原224树、28 interval、4固定generator oracle、17024 canonical emit/decode和2016 policy不增。proposal另128..256 initial与384..768 head/decode单列，不计作 canonical 或额外encoder forward。
25. worker 保存完整 proposal checkpoint/metadata 后才做实际 tree 与决定；后续失败保原前缀。最终 source/bank 后验原字检查、父全 namespace/manifest、同16决策与保留checkpoint关系保持。
26. 输出 schedule 独立重建为485 child，原 cap 和100,104,332 B逐路径相同；加524,288父保留为100,628,620 B，比96MiB余34,676 B。
27. 17份原 checkpoint合56,244,364 B；成功原namespace490件，父失败inventory界不变。3日志/phase、父receipt/manifest与外部接收保留的各门均在原reserve内。
28. proposal联合形状含LF独算29,165 B，原32768余3603；112个 emitted repair keys均在联合shape，48 probes/8 roots/24views/25slots/16原梯度blocks/两checkpointSHA均保留。
29. 该联合形状包含互斥字段的上界，不是实际文件大小，也不证明所有 verification/receipt 在失败时一定出版。原每件与总量写口继续硬拒越界，不截断或默增cap。
30. 原600s外层、576s父准入+child共享绝对截止、单process480/481CPU、1GiB cgroup/1CPU、nice15、4MiB FSIZE、原2s组清理不变。
31. 4 CPU / 8 wall solver 是 cooperative 子窗，setup/每波/重构在内，before/after actual probes与其它训练工作不在此子窗；它们仍消耗共享576/600及实际CPU。
32. 同一 native 调用/检查间隔可能越过观察阈值。repair/solver CPU 是 worker CPU 子集；不重复加总，也不声称父子aggregate CPU≤480。
33. 已核4个具名F64基础矩阵3,495,200 B、dense λ758,664 B、两层bool mask189,666 B、feature3264 B，合4,446,794 B；最大indexed head873,800 B和单score51,400 B。此清单遗漏其它索引、暂存、Python和native库，不是RSS上界。
34. 父在成功退出/group absent后才核完整 child，再核所有 admitted original不变。硬kill/绝对期限/出版错误可能只有前缀；原权威终态仍必须独立保留，不补零未知成本。
35. 未将旧V1实际16个budget fallback或作者预期性能提升当作V2成功。实际完成时间、峰值RSS、接受数量、全部输出及科学收益均待正常运行，当前没有这些事实。

## 结语与权限
36. 本审查没有 H/进程调用、AST/import/候选执行、编译/测试、Git tree/commit/ref；只创建本peer与纯数据核对原件。
37. 候选 source、RUN、PROCESS和所有资源不因本peer改动。ROOT 仍唯一执行与发布；本结论仅为固定包的静态接线/资源声明可审性，不赋 production authority。

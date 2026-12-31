# 固定法则组合优化器：具体资格入口

本包把已通过核心源审的 20 案方案落实成可由 Runtime 一次调用的实际入口。当前只有源码和不可变对象，候选、参考及模型执行均为 0。

## 文件布局

- parent_source/：原 e86a7466198bfed633d531ffb33bb2b2ad15bc46 的完整 23 文件，字节不变。
- science_repo/fixed_law_probability_qualification_v1/：新增捕获、身份、持久 deadline、关系核查与编排；actions_io.py 是已有保存原语的精确副本。
- RUN_QUALIFICATION.py：唯一具体入口。
- basis/ROOT_CORE_SOURCE_ACCEPTANCE_V1.json：核心原独审，不充当本次 harness 独审。
- QUALIFICATION_PROTOCOL_V1_ZH.md：固定案例、顺序和边界。
- CAPACITY_AND_WORK_V1_ZH.md：调用和 wire/目录上界。
- FIXED_CALL_LEDGER_V1.json：20 个原案例、预期首拒、168 个允许输出名及预算。
- SOURCE_FREEZE_V1.json：所有执行前 payload 的精确 bytes/SHA；入口在前后读取该清单。
- SOURCE_CANDIDATE_V1.json、SOURCE_LOCATIONS_V1.json、AUTHOR_METADATA_READBACK_V1.json：外部不可变对象和作者元数据读回。

## 具体一次运行形状

```text
python -B <bundle>/RUN_QUALIFICATION.py --bundle <bundle> --output <fresh-output-outside-bundle>
```

Runtime 还须绑定实际解释器和环境、1 CPU/AS512MiB、240 秒 science、270 秒监督、300 秒树外截止；本包不申请 provider 或改任何 Git ref。输出 8 MiB 总帽、4 MiB 单件系统帽、2 MiB JSON writer、192 文件硬帽。stdout/stderr 与外层 RUN/receipt 不计入科学目录 8 MiB，必须外层另行完整保留。

原 20 案先完成 INPUT/ENTERED/RETURNED/CHECK，84 个候选阶段原件逐件校验并 seal；随后才加载原 Decimal 参考。参考只评价已实际完成的点，最多 20 个，再加原 5 个解析锚。无训练、自然数据、媒体、模型、有限差分或新增优化点。

最终读取应交叉核对 CANDIDATE_SEAL、REFERENCE_TOTALS、QUALIFICATION 和原 ARTIFACT_MANIFEST，同时核实际全部输出和外层退出。QUALIFICATION 内 passed 并不覆盖随后可能失败的 flush/close/deadline；外层 exit0 与最终完整原件齐备才可接受。预算停止案例保持开放 gap，不能将资格通过写成所有案例已求得精确最优。

作者的 metadata readback 不运行任何 Python，也不是独立 peer。ROOT 完整审阅本包后才由 Runtime 绑定唯一实际。原核心、既有失败与未知结论均保留。

# HIA word128：原始执行记录与传输

本目录保留三次唯一 H 的完整原件及原始源码包。ACTUAL 的五片按 TRANSPORT.json 顺序直接拼接，恢复 11,303,140 字节的完整 127 成员包；Root 已核对总 SHA256。整包读取失败后采用分片读取，没有重跑原生计算。

完整原始结果中的 Root_final_acceptance 保持 null。Root 的独立复核与最终范围说明在后续同目录文件中给出；这里的原件不因复核而重写。

ROOT_INITIAL_REVIEW 保留首次独立检查发现的三项不匹配：材料化阶段 cwd 的检查器预期不适用，以及两份前置确认中 request_fingerprint 的真实精度损失。原始 H_START 内仍保存精确整数，job_id/request_digest 与执行原件一致。

SOURCE 的两片按 SOURCE_TRANSPORT.json 拼接为固定原始源码包。原件中的 source-only、未运行及证明范围字段全部保留，不反向改成执行后声明。

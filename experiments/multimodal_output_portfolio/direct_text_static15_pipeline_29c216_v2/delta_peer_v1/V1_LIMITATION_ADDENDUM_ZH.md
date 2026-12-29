# V1 独立源审的后续实际限制

本补充不修改 `repo_audit_direct_text_pipeline_source_peer_v1` 的任何已封文件。

根后续报告：V1 source-only normal `1a2b955db69-49c7-13b3` 在 ROG Python 3.14 成功退出，但完整 stderr 有 329 B，指出 `execute_once.py:293` 与 `run_fixed.py:299` 的 `return in finally`。科学调用仍为零。该语法会触发原科学 zero-stderr 门，并有掩盖传播异常的控制流风险。因此原 V1 静审“所审范围无确定阻断”不能解释为已验证 Python 3.14 无告警或可直接科学启动。本补充记录根提供的实际发现，不伪称本代理另取过远端流。

独立 V2 保留 V1 源/实际原件，仅将两条 return 移出 finally，并更换独立 profile/root/key。其三源差分及 145 未变 payload 已由本次 metadata/AST 审阅闭合；V2 实际 Python 3.14 静态正常作业及科学成功均仍由根另行验证。本补充不追认 V1 为通过，也不把新的 AST 检查冒称为新的科学实验。

# V1R1：仅修最终输出的绝对截止保护

## 原问题

原 MF `23d591608b152944cfc2ce35b641307ad279ddcb48d7dd387209fe22ccdaa62e` 的 `run_qualification.py` 在 RECEIPT 后取消唯一 ITIMER，之后才序列化/print 最后 stdout 并正常 SystemExit。完整 peer 将其记为 LR-B01；这使声明的 closing/total 绝对截止不能约束阻塞输出或解释器收尾。它是静态确定阻断，没有发生本资格的实际执行失败。

## 最小修复

删除撤销 timer 的一行；最终输出前 `d.check()`，`print(..., flush=True)`，之后再 `d.check()`，直接 `os._exit(0 if passed else 1)`。原 Deadline 的 close_phase 仍只取一次 `min(entry+50, close_start+10)`，后续 check 只武装其剩余时间，不能延长。closing handler 原有 `_exit(124)` 保持。

timer 在 JSON 序列化、stdout 写入和 flush 期间也有效。遇不可捕获 wall/CPU/存储失败时仅保证已有 durable prefix，不能承诺最终 stdout、receipt 或 ZIP 完整。receipt 已写不等于 normal 已成功；真实退出和完整日志仍由 root 准入。

## 不变项与待执行范围

`exact_lr_algebra.py`、`law_contract.py`、`qualification.py`、理论、接口以及十份数学来源完全原字。9 组、42 requests、34 returns、8 预期拒绝、84 frames、32 assertions、40/10/50 秒、CPU25/30 秒、AS256 MiB、8 MiB raw、10 MiB ZIP 和所有位数/支持门不变。没有新增 fixture、算术、梯度、FD、区间、模型、target、native、采样或 H 调用。

新 namespace 和 source MF 只用于明确独立修版，不追认旧源已合格。旧 SOURCE_ORIGINALS/MF/HANDOFF 和完整 HOLD peer 逐字附入 provenance。固定纯资格仍仅支持给定同点 primal 的有理局部代数；Q04 只含真 z=0，Q07 不含 C0。非零超越 primal、真实 sampler 和 live graph 仍未资格。

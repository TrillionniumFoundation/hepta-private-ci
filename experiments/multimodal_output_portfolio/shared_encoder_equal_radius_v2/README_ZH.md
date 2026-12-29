# Equal-radius V2 源码继任

这是原 V1 `810ef2cde16ad7c685adfc592a9ce5b88672c9ba` 的最小交接修复与未完成菜单继任，状态 SOURCE_ONLY_UNRUN。

- `PROTOCOL_ZH.md`：原失败、tuple→JSON list 修复、旧前缀复用、新 63F/63solve＋64 P160、原预算和全部比较范围。
- `deploy/source/radius_normalize.py`：有界 JSON 规范化及全 scalar/float word 保真检查。
- `deploy/source/radius_resume.py`：按真实 metadata 读取原 84 文件；复用原 16 候选及首 solve。
- `deploy/source/radius_case.py`：原 forward/solve 算序保留，抽出共同包围尾段并添加规范化；独立 first-case reuse 路径。
- `deploy/source/radius_run.py`：先完成原首例包围，然后只执行其余 63 个案例；全部最终比较保持。
- `OWNER.py`、`REQUEST.json`、`PAYLOAD.json`：新独占根/key，原资源帽，300 件命名输出。
- `before/`、`SOURCE_DELTA.patch`、`DELTA_REPLAY.json`：旧件、完整差分和双向重建。
- `authority/`、`RECOVERY_AUTHORITY_INDEX.json`：原 H1/START/状态/双流与真实 BOOTSTRAP，旧失败不改写。
- `STATIC_REVIEW.json`、`SAVED_PREFIX_CHECK.json`：静态源与保存原件接合；不导入候选，不运行新的模型、solver 或区间入口。

原科学源码（shared encoder、control solver、P160 core、比较、Evidence/运行时）保持原字。原 theorem、半径和先验阈值保存在 `before/THEORY_ZH.md` 与旧包中；本修正不改变它们。

唯一实际 dispatcher 为 `/root`，本作者未派任何新 H，未改 ordinary Git refs。

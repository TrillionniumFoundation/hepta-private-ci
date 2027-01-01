# v5 保存数据全量审查草稿

本目录保存第二次环境离线后完成的源码与协议。科学派发、模型/Core/cold/新样本均为 0；没有已冻结 runtime identity、独审通过收据或实际 v5 数值结果。

先阅读 [source/PROTOCOL_ZH.md](source/PROTOCOL_ZH.md) 与 [DRAFT_STATUS.json](DRAFT_STATUS.json)。本草稿仅提供可恢复、可审核的后续实现，不能把准备状态写成成功验证。

恢复固定数据后，将本目录放到 recovery 根下的 saved_numeric_audit_v5/；用原源码树、完整 unique_panel、v2 物理证据目录和原 failed ZIP 运行 prepare5.py 的四个显式参数。该准备入口仅做 metadata/AST 检查。生成的 derived rules 与完整 freeze 必须经过独立 HIA 源审。owner 要求 exact freeze/review SHA，并拒绝重放已存在的 execution output。

原 v4 的工具返回对象被作为新的索引保留，旧内部数值证书仍缺原字。v5 对全 1,536 行执行新审查，不恢复或重放旧 v4 owner，不复用丢失证书。

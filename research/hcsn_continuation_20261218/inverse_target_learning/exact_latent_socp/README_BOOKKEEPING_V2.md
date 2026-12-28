# 后续 runner 的小写分片名修复

run_qualification_v2.py 是原 run_qualification.py 的独立后续文件。唯一源码差异是将全局审查分片的文件 stem 从 specification["id"] 改为 specification["id"].lower()。案例目录、记录内 case_id、全部数学、数据、阈值、求解器及原源码均未修改。实际仓库位置与来源哈希在 RUNNER_BOOKKEEPING_V2.json 中。

静态与记账资格完成 27 项检查，0 失败；没有执行原 driver、优化器或训练。检查编译、反向还原 AST、固定 12 个 ID 的映射合法性与无碰撞，并用原 CaseStore 实际重现大写 stem 拒绝、小写 stem 保存成功、记录内 nonorthogonal_Q 保留、同名重复写入被拒绝且首文件哈希不变。另有 Case/case 的纯名称碰撞负控。后续若更换协议，应重新检查 lower() 后的唯一性；本修复没有宣称允许任意大小写冲突协议。

BOOKKEEPING_RECOVERY.json 是可读恢复记录：11 行来自原不可变审查 NPZ 的原 metadata，第 12 行由已保存 input/summary 独立恢复，明确标注不是原分片。原案例未保存的 after-manifest ledger 保持 null，不由之前的快照冒充。serialization_fixture 是这次持久化资格的新产物，没有写回原 ENV2 目录。

原 ENV2 driver exit 1 / operational completion false 继续保留。本修复没有重跑已经完成的 10 次求解；原 ENV2 wrapper 也未改动或重跑。未来若显式使用新 runner，应与原冻结数学源一起部署并验证两份身份，按独立授权执行。

本地资格来源：

- qualify_runner_bookkeeping_v2.py
- qualification_v2/QUALIFICATION.json
- qualification_v2/BOOKKEEPING_RECOVERY.json
- qualification_v2/serialization_fixture/nonorthogonal_q.npz
- qualification_v2/serialization_fixture/summary.json

资格过程中 117 个原归档文件的内容哈希保持不变。


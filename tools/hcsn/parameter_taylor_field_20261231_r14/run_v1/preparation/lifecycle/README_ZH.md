# 原管理 UNKNOWN 的恢复与同一逻辑请求

首个 execute 管理 argv 错把 `--json` 传给 lifecycle 子命令。正式 parser 为 evaluate/plan 提供该参数，而 execute/inspect/collect 直接输出 JSON；独立 inspect 的原始 argparse 拒绝完整保留。

H 原 job `1a2cda99f75-13a23-5807` 的启动结果 UNKNOWN。同一 key 恢复未重试 launch；正式 router inspect 仍显示同一 request 为 PLANNED、effects 为空。随后只按原 job 和完整 request_digest 调用正式 retire_unobserved，得到 future_original_launch_fenced 和 retirement_publication_confirmed；历史执行及业务效果仍未知，current_process_quiescence_verified=false，未宣称历史未执行、业务已撤销或原 worker 已回收。

只有该 future fence 确认后，才以新管理 key 和正确 argv 继续同一 `hcsn-r14-parameter-field-20261231-v1`；没有更换科学源码/输入/目标/预算，也未另建科学任务。新 H job `1a2cdae7c3c-13a23-5844` 正常 launched，本文件仅记录管理启动，实际云提交、科学成败与释放以其后正式原回执为准。两次管理创建尝试和所有准备成本均保留，不能把管理次数等同于科学求解次数。

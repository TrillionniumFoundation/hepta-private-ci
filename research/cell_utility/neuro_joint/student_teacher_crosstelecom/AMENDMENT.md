# 电信默认档案兼容更正

原计划与程序在 ccc73594cc9bdb1e53bbfe4b8229c3e08585f8d6 固定。原命令 python3 -B -m neuro_joint.student_teacher_crosstelecom.actions OUT.time TAU_REPO 在 Claude 模拟档案触发 ValueError("unregistered assistant method")，输出为空，未进入计分。保留[原投影](projection.py)、[原动作程序](actions.py)和[原评分](score.py)。仅检查三个文件的公开方法名称集合和角色结构后才写此更正。不得将更正称为未经任何接触的首次盲测。

存在十二个助手发起、仅在[用户侧工具声明](https://github.com/sierra-research/tau2-bench/blob/9daa383b5fe51615248e320759c86a9e100ba5fa/src/tau2/domains/telecom/user_tools.py)中定义的方法。这些是助手可见的尝试。不能由此声称方法在服务端可执行、获得授权或产生了实际变更。助手调用不可因方法无效而删掉。用户发起的工具行为及返回仍然完全不可见。

* 主要口径沿用 lookup 和 profile，按公开声明把六个 READ 映射到其他查询、六个 WRITE 映射到操作。复用原五类观测代码与四类目标标签。故操作涵盖未授权写尝试。模拟器是否返回错误不影响类型。
* 另加 service_lookup 和 service_profile，只把正式服务方法写尝试和转交当作正例。全部十二个非正式方法在此口径归为其他查询，表示未注册的非目标调用，不能据此主张它们真是查询。这个对照同时改变观测与目标，不能用于改选主口径。先按角色统计数量，另行复核有多少成了目标。
* 使用原有事件流的只读适配器，仅更改助手批首方法的角色归类，保留原 ID、顺序、标签时序、可见性和任务覆盖。不得把适配后的名称当作原始发生过的动作。出现其他未知方法或结构照旧报错。校验公开用户方法声明文件的 SHA-256。
* 仍按[原预案](PLAN.md)冻结全部样本、分组、训练、传输、比较对象、代价、判据和目标交集。用 amended 模块产生动作摘要，封存后用 measure 模块计分，再独立核算。仅回放既有公开模拟器，不运行任何用户或服务工具。

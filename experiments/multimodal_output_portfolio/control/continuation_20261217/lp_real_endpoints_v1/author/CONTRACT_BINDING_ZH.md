# 只绑定现有正常原件

本步骤是标准库元数据处理，不是LP或模型执行。bind_contract.py固定两个模板SHA；仅ROOT可运行。

ROOT先完整接收single-LP正常终态和八件产物。无candidate不启动生成。保留原失败/UNKNOWN，不能以输出不存在推断没运行。将绑定器和两个模板放入独立控制目录：
/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-lp-endpoints-control-v1
父目录已存在，bound_contract必须不存在。

ROOT按真实原件给五参：--input-template、--process-template、--lp-terminal、--lp-terminal-sha256、--lp-job-id。最后三项只来自保存的完整原始正常H终态，不预填成功。

绑定器读取固定LP_ROOT的八件并完整核manifest pin、source/input和eligible384B系数存在，核原H正常wrapper字段；不新查status、不求解、不复证精确证书。只填INPUT九组null身份、terminal origin路径和binding_state。source/menu/κ/半径/filter/预算不变。

输出INPUT、PROCESS、BINDING_RECEIPT、manifest四件。PROCESS request仅以新INPUT SHA替换两个预留位置。该程序不调用H/systemd，不触碰科学root，不复制或修改原梯度。ROOT全文接收并immutable冻结后，再按具体PROCESS审阅、metadata-only唯一stage及唯一science。具体INPUT/PROCESS是新对象，不能冒用模板pin。

元数据限额8/9CPU软硬、12秒wall、128MiB AS；输入两遍≤10MiB，单输出≤128KiB、总输出≤1MiB。超限/错误exit1保留实际stdout和已写前缀，不造正常manifest。若schema与冻结合同不符，保存阻断回ROOT审阅，不放宽。

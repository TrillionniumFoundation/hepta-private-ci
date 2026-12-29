# 根唯一执行顺序

1. 审完整父544f→本版差分、观察器及所有normal模板；同字create-only安装到/data新root/source，不复制模型或venv。
2. 根保存 RELATED_PIDS.actual.json。只列本任务已有原件可识别的PID和标签；若未提供，rows=[]只意味着未提供，绝不是主机空闲。按 NORMAL_OBSERVE.template.json 填该真实文件SHA后发送 request 字段。
3. 完整读 placement_observation_once_v2/OBSERVATION.json及其normal，审实际allowed集、0.5秒/proc/stat差值、SMT同胞与已知任务affinity。根显式选择一个CPU；保存CPU整数及该实际观察文件descriptor为 PLACEMENT_02.actual.json（或03）。默认模板保持null，没有自动选择或独占声明。
4. 运行源外交付 MAKE_FORWARD_INTENT.py，参数 --unit 02 --authorize-forward --placement <实际file> --placement-sha256 <实际SHA>。它只序列化真实placement与原V4 preparation/四raw，不运行模型。按生成的 CONTROL.NORMAL_REQUEST.json运行原metadata CONTROL，再全字核新forward.BINDING/NORMAL_REQUEST。
5. 根唯一启动实际F。模型调用矩阵及1200秒work保持；source/output在/data，model/venv/observed仍原/home。新执行不冒用旧544f job/key，不采用其失败前缀。可先一行02，03为另独立新key/同预算；不是强迫补跑两行。
6. 不论成功失败，保留完整四normal、外部forward_once_v1.RECEIPT.json、整个forward_once_v1.original.zip。成功还须原CONTROL admit全normal/ZIP/source/typed/12calls42captures44frames。新performance/SAMPLE_*.json与INDEX完整入旧96MiB cap；最终receipt追加archive后的实际采样。

CPU观测normal为系统Python、45秒/384MiB、内部30秒绝对/CPU20,25，0模型。MAKE_FORWARD_INTENT为90秒内metadata，CONTROL原60+30/120normal不变。实际F1440normal、16GiB、nice15、100%单CPU。下游硬锁旧wholeMF/ep_entry的consumer不能静默重标签；新F完整通过后需明确新来源适配。当前actual结果及CPU未填。

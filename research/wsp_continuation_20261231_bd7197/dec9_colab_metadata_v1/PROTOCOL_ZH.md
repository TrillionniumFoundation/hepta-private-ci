# Dec9 正常 Colab：纯环境 metadata 单次合同

Root 已把这一个 metadata 的正常 plan/execute/inspect/collect 生命周期租约交给 shadow_resume。科学模型/训练仍由 Root 独占。本源无 Torch/NumPy/SciPy/torchvision 导入、无数组/权重解码、无数据集下载、无子进程/网络调用。只读取包的 METADATA/RECORD/WHEEL、解释器、CPU affinity、MemTotal/MemAvailable、cgroup上限，并对旧92关键文件按当前prefix作显式匹配。缺失或不同的旧文件是环境事实，不能冒原ROG身份。预先已加载的数值模块另列，不声称平台启动阶段也零导入。

唯一 request-id 为 wsp-bd719729-dec9-colab-metadata-v1。先create-only物化源并核SHA，再从安装的 hepta-compute 正常plan；必须实读plan的源SHA、account、provider、CPU、90s、单一artifact和PUBLIC_ML profile，才execute一次。不修改state/profile/selector、不轮换账户、不重放UNKNOWN。进程自己的成功60s、末端绝对64s、CPU20/21、AS512MiB；provider90s。输出一个≤1MiB JSON。最终需要真实provider停机、完整artifact身份、collect成功与本次owned runtime正常release。

计划与README静态来源为Runtime9af04654e504c6b8a7887eff1b2e27c5378aa547下router源码fb7f3662d7fa79fcbae41b2ee74ea1bdbaff1680。源码规定Colab≤600s、source≤262144B、artifact≤32；历史PUBLIC_ML合同为600s/work1GiB/artifact32MiB，当前真实plan须再核，不把历史receipt当本次准入。正常router接口是plan/execute/inspect/collect，collect内只释放其确认owned的runtime，不另调用底层关闭。

这份metadata不能授Dec9数值资格。下一科学包必须基于真实云环境、可用CPU/物理限、≤600s预算重新冻结并独审；900sROG草案仍为后备，不直接搬云。完整输入绑定/下载和模型运行都不在本源范围。源码静态检查不计metadata成功；失败原样保存、不自动重试。

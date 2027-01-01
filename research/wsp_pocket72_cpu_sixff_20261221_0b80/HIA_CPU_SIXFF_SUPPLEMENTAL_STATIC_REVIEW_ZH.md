# CPU 六次完整前向：补充静态源码审阅

本补充审阅在原科学事件完成之后整理，不伪称是该事件启动前的批准。只读控制器、资源准入、IO、两份运输格式、science_entry、capture、cloud_support、最终协议与已有源差分；没有导入这些模块、Torch、模型或运行任何夹具/前向/下载。原16份模型实现沿冻结来源复用，本补充不声称逐行重新审完这些原模型文件。

结论：已读入口和边界未发现新的实质阻断。

1. Torch 前 actual own cgroup memory.max=6GiB、cpu.max=2CPU、5GiB自身余量、有限祖先及宿主8GiB可用量均为真实读取后准入；这与仅相信H请求不同。AS8GiB是虚拟地址限额。祖先/宿主余量是观察值而非预留。结束检查保留原cgroup路径/限额及oom/oom_kill/max增量为0。
2. 原始公开下载失败与独立补缺成功、第三版私有wheel安装成功都由完整RESULT/manifest pin绑定。解释器-I -S、受限sys.path、overlay全声明文件前后SHA、已固定源码及私有输入字节核验保持。共享Torch/NumPy只核已声明metadata/观察来源，不写成全部native依赖已逐字固定；Python audit不冒充原生安全沙箱。
3. 当前checkpoint的固定0/15/31三行各两次，明确是同一个child模型六次完整encoder/scorer/ACT调用，并非父子各一次。原五tensor构造不重tokenize，参数按未合并RowLoRA调用。每次原接口返回、9通道observer完成、额外7类softmax分别计数；完整base检查和adapter前后字节检查没有被省略。
4. CPU捕获差分仅两个device改为cpu及去掉CUDA同步；CPU返回/拷贝同步。历史ROCm逐字差异仍报告而不作为新CPU重复资格的失败条件；CPU内部repeat必须全部字节一致且finite。不能由本封套推出准确率、旧硬件数值等价或新候选收益。
5. science_entry正常return不代表成功；外层还核science_completed/failure/六次计数/repeat、结束资源门、fsync与stdout flush后的预算，最终仍须原H durable exit0。异常与已开始/已返回计数保持。只读当前run_once.DRAFT.py与controller_saved/SOURCE.py逐字相同，最终协议也绑定同SHA fa964535…66c7；旧REVIEW_INDEX中的8069…对应仅INSTALL v1→v3前的稿件，未拿旧索引冒充最终源。
6. 科学输出预收费2MiB、常规1792KiB及单件256KiB；ZIP2MiB是生成后的门，缓存2MiB/256文件/128目录是结束库存，协议已有准确口径，不把它们叫跨所有写入的预留硬总额。cache目录在入队前核总数/深度。固定运输bzip改版仍核压缩SHA、解压max_length、eof、无unused_data、完整payloadSHA与十文件原字，未放宽输入上限。

本文不修改冻结源、原失败或原成功回执，也不要求重跑任何已完成事件。

# V3 正常 Colab 分配结果

源码commit 966721cb3ee5bfded1d9b086b78cd37c200fadb7；request `ndu-r377-stratified-direction-282018-colab-tomas-v3`。

正常plan通过，完整14输入、CPU600资源与来源pin均一致。execute返回 `REJECTED / COLAB_RUNTIME_NOT_TASK_OWNED`：provider返回runtime未归本任务所有，owned_runtime和owned_kernel均false，runtime_submit_attempts=0、kernel_submit_attempts=0、provider_terminal_state=not_dispatched。没有开始迁移或训练。H包装进程退出码0表示成功返回这份拒绝记录，不是计算成功。

调度reservation已释放，不能据此声称provider runtime已关闭；原件明确resource_released=false。没有接管或关闭该未知runtime，没有重放旧请求。下一步只读核查其他已授权正常资源，保持本候选源码、目标与预定菜单不变。

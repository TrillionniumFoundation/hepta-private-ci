# Theta-200M 官方三臂复现：已确认的 v1 环境失败与 v2 单次启动证据

本批是中间证据发布，尚无可报告的 v2 三臂准确率或成功终态。后续仅追加原作业实际结果；不据 SSH 连接失败判定科学失败。

## 方法与版本

固定官方目标 weightspacelabs/eval-zoo-vit-cifar10 的 model_00 / epoch_100；三臂为原权重、Theta encode-decode、每窗口固定10步 Adam(lr0.05)的 latent refinement。50窗口，计划50 encoder、600 decoder、500 latent backward/Adam，三次完整 CIFAR10 test，共30000例；目标 batch256、窗口batch1、F32、AMP false、固定final10而不挑最佳。Theta参数冻结，但 latent refinement 使用反向传播，不能称无需梯度。

## v1 的实际失败

RESULT SHA f2cb3ac323d3a709423389ced034152906d6c01675261d1331d87d9b52e49b3e。原工作进程在 DataLoader 的 multiprocessing SemLock 创建处遇到 OSError [Errno122] Disk quota exceeded。实际 target构造1、deepcopy1；所有 task/Theta forward、latent backward、Adam均0。目标权重已移到GPU，不能把准备成本写成0。主进程CPU9.073440285秒、worker wall12.767156215秒、outer wall13.974898240秒；cgroupCPU9.114481秒为包含子进程的另一个计量口径，不能重复相加。完整9份实际输出逐字保留于v1_actual。

## v2 的修复与当前证据

仅将 DataLoader workers2改为0，并只在workers>0时传 multiprocessing_context；另换独立目录/schema和协议中的对应版本字段。科学三臂、数据、batch、10步、lr和全部资源门不变。没有修改系统quota或其他任务。旧源和失败原件永久保留。

v2 worker SHA 0ee79d1a551fdb393e40085d49c5a0eda83ce832196a4d7f6a9c3b93a36545d8；protocol SHA6a5b5502ec47a4703da41d559fe33761d9a64a12111d44aafaa25a26365bb8a1。父审阅SHA90c0c843fc590dc050cc0d72f09d41e3cc9c7a0b6d976cdfec9529be0c10300b。最终完整请求SHA0253e0131e4bfecd31bf2829b801076a57269b355e9e6aad1ce44d84e7830a87。

原唯一会话 dpty-caf25dd1214cb3a2c8dec3948fe99d16bca79af8152a0416071c6acae03dde69；原key wsp601614-theta200m-ai395-single-process-science-20261218-v2。18:39:05.998 UTC实际启动返回reused=false，第一次PTY读取确认running。后续原会话读取出现SSH original deadline与connection closed，全部回执原样保存；没有换key或重启。当前这里只能确认已提交原一次作业，不能确认最终完成。

GPU为经实际资格的Ai395 AMD Radeon8060S fallback。未分配Colab/Kaggle GPU；先前云路由超时/unknown保留在根报告，不能写成云复现。资源封套为20GiB cgroup、swap0、CPUQuota200%、TasksMax64、RuntimeMaxSec2400、全cgroup回收；allocator12GiB与host MemAvailable24GiB门另列冻结协议。报告UMA名义100GiB不代表真实可用内存。

## 持久化与边界

原Library映射见EXISTING_LIBRARY_EVIDENCE.json。本目录仅包含UTF8源码/协议/原回执/说明，未复制模型、CIFAR、每例二进制结果或任何checkpoint到Git。原public资产精确SHA与输入前后不变检查保留在协议/实际回执。v2最终完整输出收到后另增结果版，不覆盖本次已确认事实。

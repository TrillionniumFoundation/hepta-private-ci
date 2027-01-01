# Kaggle 私有 T4 六次完整前向：独立资源与生命周期草案

状态是源码审阅，尚未认证、plan、安装、上传、分配或运行模型。`prepared_review_v1` 只由本地标准库打包和完整字节核验生成；没有导入任何待测模块。该目录的科学协议状态为 `DRAFT_NOT_AUTHORIZED`，host 入口和科学入口都拒绝把它作为正式执行协议。

## 科学对象没有更换

原开发样本 0、15、31 各重复两次，六次完整模型调用包含 encoder、共享 scorer 和 ACT，另保留六次派生 softmax、D2H、同步与冻结参数哈希成本。旧六个私有输入文件逐 SHA 复用：179,155 字节输入包、344,508 字节科学源码包、9988 字节 adapter，以及原 candidate、INPUT_PLAN、BASE_MANIFEST。没有使用新 WATCH226 选样、训练或选参数，没有添加 warmup 模型调用。真正设备完成仍须原同步与 `observers_completed`；host 调用返回本身不代表设备完成。

科学源码包内部 18 件原字不变，包括 `capture_saved_inputs.py`、模型/encoder实现、原 `science_entry.py` 与 `cloud_support.py`。仍是 FP32、未合并 LoRA、关闭 autocast/TF32、原公开五文件 revision/SHA 和原预声明依赖兼容区间。不安装新依赖，不在缺少API或严格加载失败后换精度/后端。历史 Pocket ROCm 字匹配只是诊断，本次新硬件 epoch 的同进程重复字一致才是数值资格。原 Pocket v1/v2/552失败、Colab keyring失败及原历史未知身份均保持。

## 新合同是显式的资源变更

| 层次 | 新合同及限制 |
|---|---|
| 正式 provider 请求 | 仅 qiqian 普通 Kaggle batch，T4，180秒；本次当前授权、quota与金额尚未查询 |
| 子进程 | wall160秒，CPU软/硬240/241秒，2核affinity、nice15、NOFILE256、FSIZE1GiB；继承AS必须无限，有限AS在Torch前拒绝 |
| 父监督器 | 子进程创建后才设置CPU10/11秒、AS256MiB、NOFILE64、FSIZE3MiB；此前固定小型解码/七文件复制有大小帽和累计CPU门，不声称从解释器启动即有256MiB硬限 |
| 实例容量 | 有效祖先memory.max或Google GCE guest物理RAM证据，32GiB上限、无swap、开始可用余量至少8GiB；从原16GiB上限变为32GiB需独立批准 |
| 自有进程组 | 6GiB RSS与240 CPU秒采样门，目标间隔0.1秒；实际最大间隔保存。不是硬cgroup，瞬态可能越界，共享页可能重复计数，不能阻止新session逃逸 |
| GPU | Torch前仅把允许的继承mask收窄至逻辑0；实际可见1个T4/7.5，free至少8GiB、total至少14GiB，allocator3GiB；不覆盖driver全部分配，不证明额外provider GPU不收费 |
| 终末与存储 | 170秒进入清理/封存，180秒最终Python闹钟；只向本次Popen进程组发信号。科学ZIP2MiB、每路日志64KiB、各回执64KiB、发布集合3MiB；provider强杀仍可能只有部分输出 |

父10秒和子240秒是分列成本，不能称250秒统一硬限或某个已观测计费金额。CPU入口硬限是在 Popen 后施加，以免将11秒硬上限或有限虚拟地址空间误传给GPU子进程。子进程结束后完整 reaped-child CPU、父maxRSS、采样group峰值及Torch峰值各自保存，不互相替代。

## 完整接线及拒绝条件

`host_bootstrap` 先完整验证旧 `private-t4-process-v1/runtime-files.json` 和12件旧源码，再验证自己新map及固定7件host文件；只添加这两个固定import根。旧map、旧CLI、旧CPU/public合同均不改。新host入口只允许本事件、qiqian、Kaggle/T4、180秒、固定七文件manifest和已审source SHA，拒绝其他dataset/kernel/model/competition refs、state覆盖及任何Colab私有selector。它通过原正式router的plan/owner/quota/lease/private-input/create-only kernel/collection链运行，不替换底层账号或存储身份。

七个输入由原Kaggle private dataset链上传、固定版本挂载；原guard在任务前逐字验证并写原schema的 `hepta-input-attestation-v1`。新controller验证原attestation、复制七字节文件到自己临时根、执行后再核原mount与复制品。原attestation不改名成Colab协议，不凭host声明代替云端字节核验。

云任务只在 `/kaggle/working` 发布小产物。公开基座、源码解包、模型缓存及私有复制品置于新独占 `/tmp/<event>/`，防止原artifact wrapper扫描输出cwd时上传643MB基座。初始cwd必须只有原input attestation；出现任何未预期内容即拒绝，不删除它们。独占根和事件锁不复用，部分失败不自动重入。

监督器唯一 `Popen(start_new_session=True)`。启动前先核/proc可读计数；启动后记录PID/PGID/session/start-ticks。退出、超时、取消只清本次组；无法确认身份或停止状态就留失败，不扩展kill范围。超过64KiB日志只保存可保存的前缀并记录截断，不伪称完整。

科学代码正常返回可能表示它已保存科学失败；resource正常返回也不等于六次前向通过。新cloud controller总是分别保留资源、输入后验、原科学ZIP与整体尝试门。在可捕获失败时正常结束wrapper是为了让Kaggle COMPLETE-only artifact接口收回诊断，`KAGGLE_ATTEMPT.science_qualification_passed`仍为false。若终末晚失败，额外 `KAGGLE_BOOTSTRAP_FAILURE.json` 会使host完整收集资格拒绝；不能只依据provider COMPLETE或先前attempt字段宣称通过。

新host收集资格验证同一个正式intent、account identity、dataset_ref、原七文件attestation、前后私有字、两路完整日志、实际资源与子进程停止、科学ZIP全成员manifest、六调用计数和重复字门。正常九产物加原wrapper manifest缺一即不通过。收集结果另存 `kaggle-sixff-qualification.json`，不重写历史router或科学原件。Kaggle是batch终态，没有Colab release RPC；不自动删除dataset/notebook。收集命令固定 `--max-bytes 4194304`；原接口的provider日志与artifact帽分开，不能把两者说成单一4MiB传输总帽。

## 准备产物和后续次序

本地打包只生成可审字节，不运行目标。`prepare_review.py` 使用AST解析固定profile常量、原字复制六文件、替换平台入口的协议SHA、生成82KB级task、原生私有manifest和普通router规范intent。`prepare_install.py` 生成18个新文件、总928,557字节的create-only安装草案；原13件旧map/源码只读绑定。`install_once.DRAFT.py` 仅允许两个独立新目录及inputs子目录，完整输入核验后创建、逐文件读回；部分安装不续写、不删除。安装仍须审阅后独立授权，不能把源码准备当已安装。

当前待审顺序：完整生命周期/32GiB资源合同与独立小型工程资格源码；批准后一次无GPU工程资格；仅若通过并保持源字不变，再冻结科学协议/host map和安装计划、create-only安装18文件；随后仅一次新正式plan。实际plan的owner/quota/active/blockers交根复核，才可决定唯一execute。原Colab解锁和此新路线不可同时补跑两套六次调用。没有当前费用证据时始终不作经济NDU正结论。

此草案已经构成实际入口、执行监督、私有输入、结果收集的代码闭环；工程资格及当次正式准入尚未完成，不能称已获GPU或真实模型结果。

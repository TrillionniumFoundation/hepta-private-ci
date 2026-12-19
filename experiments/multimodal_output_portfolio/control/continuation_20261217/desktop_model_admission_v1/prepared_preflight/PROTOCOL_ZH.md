# Desktop 独立完整模型任务：只读预检

状态：PREPARED_NOT_EXECUTED。此包只观察一个新的 desktop 任务的实际环境；模型输入、模型加载、四模态 encoder 接受均为 false。
本作者没有调用 H、执行/AST/import 候选、下载权重、修改运行时/profile/凭据/DB 或写 Git refs。

## 已有实际入口与解释器来源

ROOT 的三件原 H 返回已全文读取：desktop 在 host_list 与 effective_config 中 allow_execute/allow_write/allow_job_network=true。
effective_config 自身明确：这些是已加载开关，不证明具体 argv 已获准、路径存在或可达；无 named privileged actions。
hardware_snapshot 原件给 MemAvailable=45926452 kB、Xeon E5-2673 v3、NVIDIA vendor0x10de/device0x2882，VRAM/负载仍 null。
这些是当时观察，不是内存、磁盘或 GPU 的预留。

精确解释器从已成功的另一任务原件恢复：
/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python。
prefix_v2_20261218 的 SCIENCE_REQUEST、START.original 与原生 status 共同绑定 desktop job 1a28849b2e8-774e-4bbb，实际 succeeded/exit0、日志完整耐久。
原 request digest=12d070710334da83d203ed983f9028a1b0c3e845f63f24f7d3fee372a86bccaf；此历史只确定已用过的入口，不证明今天版本未变。
SOURCE_BINDING 原件曾记录 torch=2.14.1+cpu、torchvision=0.29.2+cpu，另有 Pillow/numpy/einops；不能拿它宣布 CUDA 或本次四模态依赖可用。
旧科学任务预算与输入一律不继承；本预检不读旧模型/NPZ/cache 内容，也不重跑该任务。

## 可审的正常 H 请求

PROCESS_REQUEST_PREPARED.json 是可直接交 normal process_start 的完整对象，stdin 为本源原 UTF8。
host=desktop，executable 为上述已观测绝对路径；argv=['-I','-B','-']；cwd=/home/qian-qi/HeptaRuntimeTasks。
新独立 key=ndu-desktop-fullmodel-readonly-preflight-root-20261218-v1。
建议新预检资源：timeout_seconds=60，memory_max_bytes=268435456，cpu_quota_percent=100，nice=10；由 ROOT 正常批准/执行后以实际 supervisor 回执核实。
这 256MiB 仅用于读元数据；不是未来 1.53GB 模型任务的额度，也不修改 Colab 32MiB child FSIZE。
源码 45 秒为逐操作检查点门，不是可抢占的硬总时限；正常 H 外层 60 秒是另一个真实生命周期边界。
没有后台续研、定时任务、重试/新 key 补跑或第二条 provider 执行路径。

## 观察内容与限制

resource.getrlimit 读取 CPU/FSIZE/AS/DATA/STACK/NOFILE/NPROC/MEMLOCK 原软硬值，完全不调用 setrlimit。
读 /proc/self/cgroup 和 mountinfo；仅保留实际 cgroup2 mount 行，按已观测 root/membership 映射，最多四 mount、每个最多32可见祖先。
逐层读 memory.max/current/high/swap、cpu.max、cpuset.cpus.effective、pids.max/current、cgroup.events；不写入、不移动自身或其他任务。
mapping 不明、v1、不可读、超界、前后 membership 变化均如实保留；不猜 /sys 路径、不把可见范围说成完整宿主祖先。
R["cgroup"]["effective_full_host_limits_proven"] 始终 false；ROOT 必须看实际层级记录，不能从 leaf 的 max 推断没有父级限制。
cgroup/内存/磁盘观察按顺序发生，不是原子快照，也不授予后续任务额度。Linux 文档明示 cgroup 约束按层级施加：
https://docs.kernel.org/admin-guide/cgroup-v2.html

读 /proc/meminfo、自身 limits/status、CPU affinity，且只对已观测任务父目录做 stat/statvfs，不创建写入探针或列目录。
完整 distribution Name+Version 清单最多512项，保留重复名；仅调用 importlib.metadata，不 import torch/transformers/numpy/PIL/av/torchvision，不执行入口。
这些包名/version 可形成后续 lock；它们不证明 wheel ABI、Transformers 固定源码 commit 或模型支持。原 worker 所需九项 presence 会单列。
官方 metadata API 的读取对象是 distribution 元数据；本候选不调用 EntryPoint.load：
https://docs.python.org/3.12/library/importlib.metadata.html

只在 /usr/bin:/bin:/usr/local/bin 的正常 binary lookup 找到 nvidia-smi 时，调用一次绝对命令查询 GPU 身份/driver/总量/已用/可用显存/利用率/compute_mode。
argv 只有 --query-gpu 与 --format=csv,noheader,nounits；没有设置、循环、process-list、分配、CUDA context 或模型 forward。
单次 communicate 最多8秒，超时只清理本次创建的 PGID，原 stdout/stderr/exit/partial/清组事实保留；清组最多2秒，未确认则报错。
输出16KiB是 communicate 后的观察门，不冒称流式硬 cap；超限只保 prefix 并标不完整，绝不作为 GPU 准入。
NVIDIA 官方区分 query 与 modification options，且不支持的字段可能为 N/A：
https://docs.nvidia.com/deploy/nvidia-smi/index.html

## 收件与后续准入

ROOT 保存正常 start/status/read 的全部原 text 与完整 stdout/stderr；只观察同一 job，不重放未知 launch。
返回 observation_complete=true 仅表示观察流程走到正常末尾；每文件 complete、错误、缺包、cgroup mapping、GPU query 状态仍须分别读。
本包所有 model_input_admitted/model_loaded/encoder_accepted 一直 false。GPU query 成功也不证明 CUDA 执行权、兼容 wheel 或设备已预留。
总 JSON 最多262144 bytes；超界输出失败摘要并承认完整报告未保存，不把 prefix/摘要称完整观察。
模型导入前后还核 sys.modules 中六个模型根模块，若意外存在则预检失败；这是显式候选的检查，不把普通 Python 启动过程伪称独立安全沙箱。

后续新业务必须明确固定15资产来源/总1525810627B/单权重1488915288B、完整身份、下载存储与空间余量、实际继承FSIZE、运行RAM/CPU/GPU/时间及小输出回收。
若本次实际 FSIZE 不容许新任务合法写完整单权重，不能在本候选提高它或分片规避；应保留该事实并用正常资源契约解决。
依赖需固定版本与所需源码身份、ABI 和四输入后端；当前旧 worker 的环境 lock 仍未准入。此预检不安装或调整环境。
desktop 是已配置 general H process 的独立任务候选，不是 hepta-compute 的 desktop provider，也不改变尚未部署的 Colab model-input capability。

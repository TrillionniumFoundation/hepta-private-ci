# R5 B：官方依赖、实际加载闭包与有限 ABI 门

本组是 SOURCE ONLY 候选。具体冻结源码发布并核对后才运行；当前未下载完整 wheel、import 候选、调用 CUDA、执行模型或安装新环境。

## 版本与独立来源

在固定七小 wheel 安装后，worker 在任何 554.6 MB Torch 整包或 B 原生 wheel 下载前，先持久保存17个 CORE包和CUDA-bindings共18项真实版本/要求/来源根/未验证状态。缺失与不符也保存完整表后拒绝；不借再次分配去探测未知。随后 A2 验证固定 Torch 整 wheel；B 在 Torch 首次 import 前再次核全18项没有变化，才验证17个 CUDA/Triton/pathfinder 包及 CUDA-bindings 13.x（>=13.0.3，来自原 Torch 的依赖约束）。R2 原封存 _version.py 实际为 pathfinder 1.10.0，不能把此前元数据调查的最低兼容 1.1.0 当作实际 provider。
其他已声明基础包保持 BASE_RUNTIME 的精确版本；七个 private target 包保持原 WHEELS 的固定整包 SHA。其余实际被加载的传递包根据当前安装 METADATA 的精确 name/version 和完整 WHEEL tag 集合，向官方 PyPI 请求该唯一版本；torchaudio/torchvision 使用官方 PyTorch cu130 索引。
该过程不把 provider 的 RECORD 当独立官方来源。必须恰有一个匹配 wheel，不试下一个候选、不安装或回退版本；完整官方 wheel SHA 通过后才接受其 RECORD。实际解析的 URL/version/SHA/tag 与 metadata SHA 进入新任务原件。这是预声明来源解析合同，不宣称所有传递 wheel 的 SHA 已在运行前写死。
每 wheel 完整 GET 一次，无 Range/redirect/retry；仅保留末尾 8 MiB 并在整 SHA 通过后提取 <=4 MiB 的 RECORD。若 RECORD/CD 不在固定尾部、ZIP64、来源含糊、长度/CRC/SHA 不符立即失败。最大单 wheel 1 GiB，B 全部 wire <=5 GiB、128 包/256 HTTP；wheel 只流式核验，不落盘或拆文件。
A2 的 554.6 MB、七小包下载、B 流量及全部安装/检查均进入同一个 provider 3,600 秒，不从模型成本中隐去。

## 真正加载路径和可信边界

对所需包的全部 Python/native 可执行成员及 METADATA/WHEEL，核官方 RECORD 的原字节；不只核 import 入口。Torch 的 overlay symlink 受 A2 全表门限制，其他 distribution 文件不允许链接。原 provider 文件始终只读。
closure 还核 sys.modules 所有有文件的模块以及 /proc/self/maps 所有具名映射；必须属于已验证官方分发、冻结任务源/输入，或明确的 provider OS/Python/driver 边界。site-packages/dist-packages 不能借系统边界放行。
OS/Python/driver 采用真实普通 root-owned 不可组/他人写文件的路径/stat/SHA 首末观察；它们不是 PyPI wheel 资格，不能冒称完整 OS 供应链证明。匿名映射/设备内核也不被伪造为 wheel 文件。
具名设备仅允许 /dev/nvidia0、/dev/nvidiactl、/dev/nvidia-uvm、/dev/nvidia-uvm-tools；以 lstat 确认普通路径上的字符设备、root UID、root/video/render GID、0600/0660/0666 权限及 /proc/devices 注册驱动的 major/minor（nvidia/nvidia-frontend=195；UVM 动态 major，minor=0/1）。保存实际 dev/inode/rdev/ctime 与映射区首末观察，不 open 或 hash 设备，不宣称设备内核内容证明；其他 /dev 映射拒绝。
每个加载的第三方路径必须落在独立官方 RECORD；同名版本只允许一个。fresh -I/-B/-X 空 pycache 首末门保持，任何已读 pyc 或 deleted native mapping 拒绝。
网络只在预声明 provenance 阶段开放给已审官方 HTTPS 调用；audit hook 不声称是 IP 网络沙箱。开始 checkpoint 下载前关闭依赖来源解析；此后新分发一律拒绝，已验证同分发的迟加载文件也须落在预核全表。每阶段记录加载闭包，结束重读所有已核文件原字节。

## 四项有限 ABI 与费用

在完成真实 required_imports 及其首次官方闭包核验后，单次执行：
1. CPU/CUDA 两个 2×3·3×2 F32 dot，整数可精确表示，均须恰等于 [[4,5],[10,11]]。
2. CUDA 64×64 F16 固定 linspace 权重的 NF4 压缩/解压，全部 QuantState Tensor 在 cuda:0，固定 max-abs<=0.25；一次真实 bnb.matmul_4bit 与解压 F16 dot 比较 max-abs<=0.125。
3. 1×1600 固定合成正弦的原 torchaudio.compliance.kaldi.fbank，形状必须 8×80 且有限；不替换为别的 backend。
4. 原 torchvision native NMS，两相同框保留索引 [0]；不能以版本相符替代实际执行。
合计可计 Linear MAC 为 8,216；NF4、fbank、NMS、转换、同步、IO、验证均另列，绝不混成零费用。资格拥有真实 wall（包含 CUDA sync）；它不是 Omni forward、真实语音质量、模型性能或多模态完成。
固定一个 T4，capability7.5，free>=12GiB/total>=14GiB；ABI 的存活 CUDA Tensor 增量<128MiB 只是采样门，不冒称全时峰值硬限。原 CPU HWM8GiB/GPU reserved13GiB模型门继续。
任何失败保留真实类型、完整日志和部分网络计数，禁止调整阈值/包版本后同轮重试。ABI 与完整闭包通过后才进入原模型 meta→四 shard 全 SHA→READY→四请求；四模态/视频/codec 未闭合范围保持。

B 的最后 EOF read、完成日志返回，以及 A2 完成日志返回均再次检查同一绝对 deadline；E 公共小资产在 EOF、flush/fsync、SHA 之后也检查 deadline。超时返回不能以最终字节正确为由放行。这些是返回门，阻塞抢占仍由既有 SIGALRM/Owner 负责。

## R5 的必要契约纠错与范围

固定 Torch 2.14.1+cu130 官方 METADATA 的 SHA 为 f50fae9c2fd1e1d1e22f52426296a598741c51378935d0905c2c60288671729a，要求 cuda-toolkit[相关extras]==13.0.3。官方 cuda_toolkit-13.0.3.0 wheel 为2512字节，整SHA d693caaa261214ddd7dbb60d68e71cbed884e68c2be7509778f3051da0b91c3f；其原METADATA为17687字节，SHA 3e28bf0013ae8db8cf863ae392897248f4a1ff6c946fe966547fd4b6c44c0057，nvjitlink要求明确为 >=13.0.88,<14，旧精确==13.0.88不是该官方合同。

R5仅把这一项改为上述区间。接受不含前导零的点分ASCII非负整数release（最多64字符），用整数元组比较并补足三段；预发布/开发/本地后缀拒绝，因此只是官方PEP 440区间的保守子集。其余16项精确门和CUDA-bindings原三段13.x门不变。版本表只是未验证metadata观察；每个实际分发仍须完整官方wheel、独立RECORD、全部code文件字节、实际loaded closure及ABI通过。没有因版本区间改正而允许缺失来源、任意native字节、热替换、provider写入或文件限额规避。

R4实际安装的nvjitlink版本没有保存，保持unknown；不得把这次合同纠错解释为R4该版本必然兼容。R5是新版本唯一执行，R1至R4失败/释放原件完整保留。版本表写入、事件日志或返回deadline任一失败都在大下载前退出；没有自动重试。

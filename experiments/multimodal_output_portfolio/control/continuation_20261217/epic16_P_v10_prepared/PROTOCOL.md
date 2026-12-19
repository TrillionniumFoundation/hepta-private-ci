# P V10：4 GiB 有界实际首跑与完整源码放置

## 固定结论
本包只选定 P 的独立 MemoryMax=4,294,967,296 B，并补齐 ROOT 正常放置请求；P、E、shim及source closure原字零变化。
这是一项待真实验证的有限资源选择，不是静态证明峰RSS必低于4 GiB，也不代表新39包环境已恢复。
当前新环境事件固定1a28c891074-774e-74a8；normal START为fb7f6e12a66d4cd7b4738a45365844c041e1c45f（1359 B/SHA4c961cfd063645293609897dc8280c61e49f34f157e79e76a6b48a869d9e7e58）。
成功terminal、安装receipt和当前解释器/lock验收仍null；原7343失败及旧V6历史保持，不作为当前安装证据。

## 可独立核对的工作边界
固定P d803671691b91416f0c6ee7f7b22a0aa0fc53502逐16视频串行；一次media.extract仅处理该视频固定1秒窗口。
视频解码与音频解码分两个依次关闭的av.open上下文，没有并行视频批次。codec_context.thread_count=1。
frames每流检查8192 packets、每packet≤8 MiB、一次decode返回≤64 frames、总decoded≤2048；不是预分配全部2048帧。
每实际video frame须符合原manifest resolution且width*height≤4096*2160；RGB24一次转换的显式形状最多26,542,080 B。
仅保四个32×32×3视频目标帧及一个32×32×3图像目标，目标原始RGB共15,360 B；原全分辨率previous frame及解码器内部buffer另计。
source codec的packet.decode先产生native frames后才作len/resolution门，PyAV/FFmpeg内部参考帧、缓存、allocator与Python JSON对象没有由这些门给出完整RSS公式。
音频每frame最多8 channels×16,384 samples，rate≤192,000；F64单声道支持累计≤rate+32,768，最大224,768 samples/1,798,144 B。
单frame channels×samples F64显式矩阵最大1,048,576 B；拼接、插值、16,000个Fraction坐标、NumPy临时量与native PCM frame另计。
最终PCM为16,000×2=32,000 B；文本≤63 UTF8 B；每个实际媒体输出≤32,768 B。
P只import av/numpy/PIL及已固定stdlib支持定义；E源只作为原字闭包读取，不compile/import E，不加载torch/model，不执行encoder forward。

## 原件读取和内存的区别
repo独立枚举578b0055575288942b433285868b7e59757f6246已闭：445个唯一完整metadata路径，5,728,332 B，低于8 MiB，余2,660,276 B。
初548次读取、末445+8次复核，合1,001次/14,218,044 B；这是重复IO账，不是unique门或RSS。
graph会把原JSON转成Python对象；其对象膨胀、引用和source编译成本未被5,728,332 B代替。
P前后分别完整SHA256/MD5核16原视频，总1,956,384,776 B；至少3,912,769,552 B流式hash输入，另有窗口解码读。
support.hash_file每次读1 MiB，不将整段1.956 GB视频集合装入内存；hash的前后stat/byte/MD5核必须仍全部通过。
大原视频和模型原件留在desktop原任务中；本包无媒体/权重下载、复制或新网络请求。

## 实际资源准入
普通H外层600 s、4 GiB、CPU100%、nice5；shim同PID收紧当前allowed affinity到一CPU，七线程变量固定1。
shim实际要求可见leaf memory.max恰等4294967296，cpu.max为至多一CPU；未重算所有ancestor、未宣称宿主物理内存预留。
shim不提高任何继承RLIMIT；P的remaining≤576扣除真实shim耗时，P启动后继续扣自身bootstrap，不重置共享窗口。
源自身SIGALRM/IO检查为内部门，普通H外层是独立终态前提；OOM/超时/非零exit均保真实前缀，不自动加额重跑。
4 GiB可覆盖本任务有限显式缓冲并为解释器/native decoder/JSON留余地，但其是否足够与600秒是否足够只能由本次正常原件证明。
Linux ru_maxrss属于同PID峰值，不把shim与exec后的P峰值相加；普通exit0也不等于已证明任意process group为空。
P仍4 MiB/152输出，最后result≤262144；E仍8 MiB/295输出且本包不选其MemoryMax。原首12模型峰值不可当P同一工作负载的测量。

## 放置清单与顺序
STAGING_CREATE_BUNDLE含一项普通text_editor create（SOURCE_MANIFEST，正常建父目录）及十项四字段binary_write create-only。
ssh://desktop路径模式来自已实际使用的原CREATE3bc4e5b064e89ee7db356d86905542096883cd85；host仍desktop，不改路由或账户。
全部11件原始载荷138,057 B：五科学源、closure、candidate、runtime lock、assembly status、model API和flat shim。
source目录=/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-natural-bank-assembly-20261218-v10/source。
shim=/home/qian-qi/HeptaRuntimeTasks/ndu-epic16-bank-affinity-exec-20261218-v7.py。
staging不创建media_01/bank_01；P的fresh mkdir仍自己拒绝已有输出。任何create遇到已存在，ROOT只读核完整原字，不覆盖、删除或改名隐藏旧任务。
runtime_lock.original.json只是冻结期望原字；必须等新continuation真实成功并核其新生成lock同2971 B/SHA，不能将此source副本当当前安装receipt。
ASM68叶+receipt及所有外部history/part/definition仍从原已固定路径由P重核，不复制到source目录、不把放置11件当完整输入租约。
正常START后仍需H terminal/完整双流、P result/152文件与实际metadata计数、16媒体来源/字节后验；不提前填E bank或训练输入。
本包只是可供ROOT审读的stage/PROCESS，当前ready_for_dispatch=false；作者0 H/候选AST/import/执行/ref。

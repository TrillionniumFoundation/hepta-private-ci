# 失败 Q 的正常依赖初始化：只读元数据恢复候选

本候选尚未执行。它只为下一版 Q 收集实际环境中的源字节与文件身份，不是 Q 重跑，也不执行 ldconfig、ffmpeg、Torch、FunASR、模型或任何子进程。已封存 V4 的 provider OS=1 和 Q wait=1 保持原结论。

## 来源与缺口

唯一失败 provider job 为 171912b2-ec85-488f-a795-18be72d456a7。已保存 traceback 显示 Torch 通过 cuda.pathfinder 的 load_dl_linux._load_libdl 调用 ctypes.util.find_library("dl")；CPython 的 _findSoname_ldconfig 拟以 ['/sbin/ldconfig','-p']、cwd=None、env={'LC_ALL':'C','LANG':'C'} 和 DEVNULL/PIPE 参数启动只读缓存查询，被冻结 audit hook 拒绝。此次命令未被放行。

现在不能把 traceback 当作完整依赖字节证明，不能猜测还需要 gcc、objdump 或其他命令，不能声称 ldconfig 输出大小已经观察。先恢复实际 ctypes/util.py、subprocess.py、三个 Torch 导入点、cuda.pathfinder 内至多64份 .py，以及仅 torch/cuda-pathfinder/cuda-bindings 三项公开 METADATA。原始 source 每份至多256KiB，总复制至多2MiB；不导入这些文件。

## 原环境与读取范围

复用已有 qiqian provisioning key ndu-omni-zero-weight-research-282018167c22-v1 的正常 research-3600s-128m-v1 档位；不 create/bind/release/reconcile，不新建 GPU，不修改 journal 或 profile。若原绑定不可用、原失败工作目录已不存在或身份不符，停止并保留实际失败，不自动切换环境。

精确核 Python3.13.18、解释器 SHA dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f、有效 RLIMIT_FSIZE=(134217728,134217728)。原 freeze、原 qualify_zero.py 与原 qualification RESULT 三锚点必须前后相同。它们证明读取关联到原工作目录；本次新读取的包源属于新观察时刻，未追溯证明原失败时全部未记录的系统文件也逐字相同。

对 /sbin/ldconfig 只解析实际路径、读取 stat/mode/uid/gid、64字节 ELF 头和完整 SHA；二进制读取上限16MiB，不复制或执行。对 /etc/ld.so.cache 只记录长度和 SHA，上限2MiB，不解析所有缓存条目、不保存完整缓存。再次验证原路径解析、源、二进制与缓存前后身份。不得输出环境变量全集、账户设置、token 或凭据。

## 有界执行和真实终态

候选只有 Python 标准库；在全部数据读取前安装审计 hook，拒绝所有子进程、网络、ctypes.dlopen、资源上限修改，以及 Torch/cuda/FunASR/transformers import，违规会锁存。sys.dont_write_bytecode 在本进程作用域设为 true，finally 恢复；这是启动侧隔离，不改原九份科学源。

唯一新的 submit key 为 ndu-omni-zero-metadata-282018167c22-v1，wall120秒，正常 provider 限制保持。控制端 H CPU100%/512MiB/nice10；H run等待180秒。只请求 ndu_zero_metadata.json 和 ndu_zero_metadata.tar.xz 两产物，archive自身附加8MiB上限。最终记录各 H actual status/read、provider真实 OS退出与完整两分流、artifact长度/SHA和全部成员清单。代码内部 collected/summary 不能代替实际退出。

归档 RESULT 是“收集完成、归档尚未建立”的记录，只有 collected；顶层 summary 的 passed 还要求归档成功。若早期导入/输出目录创建/I/O失败导致产物不完整，真实失败与缺件保留，不造通过占位，不自动重试。

## 下一版 Q 的边界

获得此元数据后再静态核固定源码和只读 ldconfig -p 的具体调用责任。V5必须新目录/新freeze/新job key，保留原早置 audit hook、一次 ffmpeg、所有其他拒绝和 violation latch、神经 forward 拦截。不通过延后 hook、删除 hook 或泛化命令白名单继续。

此候选不会产生 ldconfig stdout，所以仍不能给该命令虚构输出界或全导入次数。可在确认源码后只给已知一次命令精确权限、其余照常失败，或另提交受限只读命令的具体方案；任何追加实际执行仍须根审阅授权。

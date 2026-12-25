# a34 CUDA 运行库来源缺口：最小后继方案（SOURCE ONLY）
本方案仅据 a34 原件和已审生产函数提出；当前没有修改 admission、扩大路径根、下载、调用 CUDA/Torch 或执行新云程序。

## 现有证据和缺口
- source publication 2946ab228c5cf3357a45c5f5b0670540214eecdf；loaded_closure.py SHA 3c5f14fde2cdf4df0f5bf45f9c0294995e6a3e15ca88504f56f83eadf4b64b6f。
- imports maps 第2073行是 /usr/local/cuda-13.0/targets/x86_64-linux/lib/libcudart.so.13.0.96 的 r-xp 映射，device 08:00，inode 1597523；同一文件另有三段 ---p / r--p / rw-p。它是实际可执行文件映射，不能套共享匿名非执行数据规则。
- _loaded 把无 site-packages/dist-packages 归属的路径交给 _provider_system。原 SYSTEM_ROOTS 是 /usr/lib、/usr/lib64-nvidia、/lib、/usr/local/lib/python3.13；本路径不在其中。当前拒绝与原合同一致。
- 拒绝发生在 _provider_system 第302–304行，早于 st_uid/mode 检查和 identity()。原件没有证明该文件的 size、完整 SHA、ELF header、父链权限或包归属。maps 的文件名/版本、resolve 后同名与 inode 不是这些证明。
- 原任务同时已完整验证官方 nvidia-cuda-runtime 13.0.96 wheel：2243632 B，SHA 7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548。其 RECORD 9697 B / SHA34c7a65651597fd8a376b049b69bb26db399a9ea443a7a142ccd34f5a10f79c4，声明 nvidia/cu13/lib/libcudart.so.13，704288 B，sha256(base64url)=lsQuQYzsGQVBhrlCnDIWA8wZC_JqGBBOGUCBF6KoF7A。
- 上项只证明官方参考成员；不能据它反填被拒绝 provider 路径的字节。离线报告 CUDA_OFFICIAL_REFERENCE.json 将保存原 RECORD 行和换算的完整 SHA。

## 优先可检验的窄准入
只对这个固定 canonical provider 路径增加一种“与已完整验证官方成员相同的文件副本”角色；不把整个 /usr/local/cuda-13.0 或 /usr/local 加入 OS 信任根。
1. 原文件名、严格 resolve 结果和预声明固定路径必须一致；逐层 lstat 记录父链，无 symlink 替换。文件必须普通文件、root 所有、无 group/other 写权限；父链同样不可由非特权账户改写。拒绝设备、FIFO、缺失、删除映射、不可读或变化。
2. 用同一 O_NOFOLLOW 文件描述符取得前后 fstat、精确预期长度和完整 SHA；保留 dev/ino/mode/uid/gid/nlink/ctime/mtime。最终路径再核同一 inode，失败一律拒绝。不能用 basename、版本号或仅 ELF magic 代替字节来源。
3. 从文件字节检查 ELF64、little-endian、ET_DYN、EM_X86_64 和 header/table 边界；这些是格式/平台一致性门，不执行 ldd/dlopen/CUDA，不称 ABI 已通过。
4. 固定参考为当前原官方 wheel / RECORD 的这个唯一成员；保持原 nvidia-cuda-runtime owner/version/tags、whole wheel SHA、完整 RECORD 与实际安装成员验证。只有 provider 副本完整 bytes/SHA 与该参考相同才准入；记录 owner 为 explicit official-member duplicate，不能伪称该路径被 pip RECORD 所有。
5. 若字节不同，不添加现场新 hash 白名单；保留差异并拒绝。必要的后继是另审该 provider 的可验证系统包/镜像 manifest 与完整官方包，绑定准确版本、成员和来源。当前这些材料缺失，不预先声明可用。
6. 映射至少核 dev/inode 与该同一已验证普通文件，并保留所有映射权限/偏移；不允许 w+x 或 deleted。本地文件相同不证明内存页未被私有改写，作用范围仍是原“已加载文件来源”边界。首末文件一致与原 close() 全量复核必须保留。
7. 原 SYSTEM_ROOTS、其他分发门、maps 拒绝、shared-anon 门、网络请求/总 wire/绝对 deadline/128MiB 文件门、ABI/meta/完整四 shard READY 门均不变。新路径角色不扩大模型能力声明。

## 最小先行取证（等待根审与明确执行）
若同 key runtime 仍存在，建议只读 metadata 最长35s、provider60s，0模型/0CUDA调用/0安装/0下载，输出≤1MiB；既有完整 science 不重放。
这次独立 metadata 只证明观察时的当前文件字节，不能追认已退出科学 PID 的内存内容或补填其旧 hash；不为取得 maps 而导入 CUDA。下一生产进程必须重新核自己的映射与文件身份。
程序只读取两个固定对象：上述 provider 文件，以及从本次已验证分发 base 得到的官方 installed libcudart 成员；每件绑定704288B预期上限，先记录实际 stat 再比较。另读预声明父链；原325件 maps 仅作历史对照，metadata 自身的 maps 不冒充原 worker。禁止扫描任意目录或所有系统包。
先保存完整 stat/path/ELF/hash/对照结果；即使不匹配也保留原观测。只做取证，不把 metadata 输出直接作为生产 admission。
若 runtime 不存在或不可观察，本步骤不能通过旧产物补齐；由根另定资源动作，不创建替代任务绕过 UNKNOWN。

## 发布前有限资格建议
只在新 source/freeze 发布后执行：固定普通 ELF 成员接受；错路径/链接/非普通/可写/错 uid/长度/hash/ELF class-machine-type/映射 inode/中途改变/关闭后改变分别拒绝。带保存原始信息的失败也验证。
真实官方参考字节的限定资格可复用已保存或按固定官方 wheel 取得的完整成员，禁止将合成 ELF 测试当 provider 实际匹配。资格费用单列；通过不等于完整骨干 READY。

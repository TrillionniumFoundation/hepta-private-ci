# 新 ELF 运输产物：ROG 通过，云提交未知且读取被拒

本次新 ELF 的固定三输入资格已在 **ROG 实际通过**。Kaggle 的正式无附件提交没有返回可确认的计算身份；原身份的官方恢复读取又收到 `kernels.get` HTTP 403。云提交仍是 `MAY_HAVE_BEEN_SENT`，没有云端资格结果或完整收集，不声称两平台通过。

## 对象与已完成结果

原提交为 `25cd3427e015c2a751617d6f6501c55cc375f951`。已测原 ELF 16,461,792 bytes / SHA `3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399` 不变。GNU strip 2.46 对独立副本执行 `--strip-debug` 后，新 ELF 为 2,081,896 bytes / SHA `20f59dfcb902c08fb38bf7e319f4a14cc62103225dc932cd547f0fa223329cb1`；它是另一个运输产物身份。

新 worker 为 846,717 bytes / SHA `e8935be7a1cd146b1113178f670b37f22d6ad701749fd891bd8f8894aecd4a16`，完整内嵌输入 ZIP 为 625,341 bytes / `59779b3e3bf12998af85f7e08492a35d8be526121bc2341f08031649fdb1bba2`。原 driver、三份统计请求、expected、preparation 和原 STATS_PROTOCOL 均逐字节不变。无 raw rows、seed、probe、prepare、编译、旧 consumer 复跑或候选安装。

同一个新 worker 在 ROG fresh cwd 实际运行一次，三个原生退出码为 0、1、1，原 27 项检查全部通过。候选 digest 为 `8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`，完整 candidate 与旧实际原生结果相同。参数误差界、normal residual 和 delta 预算没有改动。ROG glibc 为 2.43、动态库解析通过。外层命令约 0.173 秒；细分解压、ABI、资格计时均在原记录中，不能用来声称训练速度。

ROG 三主要产物已全量回收：ZIP 1,379,375 bytes / SHA `7fa357bb03dbbb73781a1abdc6dc8d03f0fa59a34ac958d3fe82107e052d8158`，40 个成员全部逐 bytes/SHA 验证；包含新 xz、固定源输入、worker、ABI、原运行结果与 stdout/stderr。已从包中 xz 独立解压重算完整新 ELF SHA。`rog/extracted/` 是原包原字节的展开副本。 独立审阅又完成 120 项只读核对，三份 fixture 的 stdout/stderr 及完整 validation 与原 ELF 的实际资格逐字节一致；审阅没有执行二进制或 driver，见 independent-static-review/ROG_ACTUAL_READBACK.json。

## 原始严格检查失败保持不变

首次严格 SHF_ALLOC section 元数据完全相同检查失败，退出码和原报告保留。唯一实质差异是 `.init_array.sh_entsize` 从 0 到 8。不得把 `allocated_sections_identical=false` 改写成 true。

只读补充核对覆盖全部 12 个 program headers 及它们引用的 file ranges。白名单仅为 ELF header 的 e_shoff（40–47）、e_shnum（60–61）、e_shstrndx（62–63）字节；实际变化只在 40、41、42、60、62。PT_DYNAMIC 的全部 464 bytes 和 29 项动态 entry 相同，DT_INIT_ARRAY=1413976、DT_INIT_ARRAYSZ=16，指向同一初始化数组范围；对应重定位输入也位于已逐字节一致的装载范围。精确 old/new 与每个范围 hash 见 `LOADER_INPUT_READBACK.json`。

ABI 规范以动态标签确定初始化数组地址和字节数：[动态链接](https://gabi.xinuos.com/elf/08-dynamic.html)；section entry size 则有单独定义：[Sections](https://gabi.xinuos.com/elf/03-sheader.html)。这一具体差异足以开展新产物的固定资格，不能推出一般程序行为等价。自读 ELF 或分析工具可观察到元数据变化。

## 云提交的实际边界

正式 router 纯 envelope 函数测得完整代码 1,132,022 bytes，小于真实上限 2,097,152；测量使用同长度 provider key 占位，报告保留。随后正常 plan 通过，冻结真实 execution source SHA 为 `ba62695ddc7ab95f4d097b655ca2524028b5751dd2be7d2d44b39ca4e1c2164f`。这条新路线不含私有附件、不访问之前被拒的数据集、不分段规避大小上限。其后正式 file_info 对实际 execution.py 返回 1,132,022 bytes 与相同完整 SHA，真实文件大小也在上限内。保存于 cloud/EXECUTION_SOURCE_FILE_INFO.json；文件本体没有另外下载，不能声称做过本地逐字节重算。

科学请求 `pft-sdd-compact-elf-kaggle-cpu-20261214-27970-v1`，provider 请求 `hc-9041d036e02e94cd6426a28a3e14b75a4ed41b5f`。execute 保存 submit effect 后收到 TRANSPORT_ERROR。官方本地 inspect 显示 submission_state=UNKNOWN、remote_submission_state=MAY_HAVE_BEEN_SENT、remote_effect_unknown=true、identity_verified=false，kernel_id 与 session_id 均为空。官方原 resume 返回 HTTP 403 / PERMISSION_DENIED / kernels.get。

读取返回的 remote_effect_unknown=false 仅描述这次 GET，没有清除此前 POST 的未知副作用。路径已停止：没有再次提交、换账号、改 source 或取消猜测中的 job。原回执与控制 stdout 保存在 `cloud/`。首次原件回收因操作宿主短时不可达而失败，这些失败记录原样保留；连接恢复后，仅只读取回原 18 份 stdout/stderr/observation，共 16,061 bytes，逐件 SHA/size 全部一致，见 cloud/raw/READBACK_MANIFEST.json。没有再次运行任何 inspect、resume 或 submit 业务操作。

旧 3a5d9 二进制请求仍另列为 datasets.get 403，只有 input_upload effect、没有计算 submit。它与这里新产物的“提交可能已发送 + kernels.get 读取拒绝”是两个不同事实。有限参数控制 Colab 任务则已经完整 COLLECTED/released，不能与本条未知状态混用。

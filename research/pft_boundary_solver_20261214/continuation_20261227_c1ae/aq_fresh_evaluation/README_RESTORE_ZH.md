# AQ fresh8 字节恢复准备

此目录的 restore_inputs.py 只恢复原始文件字节。它不导入 NumPy/Torch，不运行 construct/evaluate，不读取、下载或哈希 validation，不改虚拟环境。成功恢复后，科学评估仍由原冻结 launch_stage.py 单独启动。

## 固定身份

| 对象 | 身份 |
|---|---|
| 已发布 binding commit | 3282f8ec127ca3aca00a2d0b4a683b7a11d60659 |
| BINDING.json SHA256 / bytes | 60086b2d5f614ce055811b907d598c7fc7f06b34bb82a171456f820ab0079d7b / 1,739 |
| 原 source commit | 381592a13f9d834dbf6aadf393692fa9af7f5a7d |
| 原 protocol SHA256 | ce019afef9e29cdff468394a04ad4eac379c2e829e23fdee49c0857f98857b50 |
| 实际 construction commit | 9c6a95edc220021af828db888ba555263b9cc29f |
| AQ raw-parts manifest SHA256 / bytes | bfa0058f8461d8caea8aa29c0a2cbe60dff59cca85a2128ea907070cb97f0050 / 848 |
| AE raw-parts manifest SHA256 / bytes | 0688d28f164b0321843ef4f9a433e5742dc1376074c87e278f3323964971c654 / 1,084 |

新 task root 固定为 /home/qian-qi/HeptaRuntimeTasks/pft-c1ae0dcd7982-aq-eval-v1。root 已单独恢复 venv；本脚本要求 task root 已存在，且不会进入或修改 venv。

脚本首个 HTTP 请求始终读取 --binding-commit 内的本目录 BINDING.json，核对确切字节、SHA、source/protocol、construction commit、AQ 数组身份与九文件表。只有它通过后，才开始恢复其他输入。可跟随 HTTPS 重定向；没有网络重试或 partial 自动续传。

## 恢复范围

| 输入 | 目的地与行为 |
|---|---|
| 10 Python 源 + PROTOCOL.json | 新 taskroot/source；全部从原 381 提交读取，保持字节不变 |
| 已提交的九个 construction 文件 | 新 taskroot/construction；8 个直接文件，AQ_HEAD.npz 由原 9c 两个 raw parts 拼接 |
| binding | 新 taskroot/BINDING.json；保存发布的确切字节 |
| 原 AE | 原 direct/EDITED_HEAD.npz；由原归档两段拼接，15,214,928 字节，SHA 80872c57935bb45079efea5fb934ae6ae76fc67422aa5f8cfe4069771f1ca921 |
| 六个模型缓存文件 | 原 model_cache 绝对路径；固定 pythia-14m revision cf967c0a9a04383db6f7b1108d86b2962634b4ac；总计 30,264,046 字节 |

每个文件的完整 SHA 和字节数直接固定在脚本 PIN 中；模型 URL 同样固定。原路径必须保留，因为冻结 evaluator 无 model_cache/direct CLI 覆盖：

- direct：/home/qian-qi/HeptaRuntimeTasks/pft-direct-sequence-0bf8-20261222-v1/artifacts/direct_boundary_v1
- model_cache：上述 direct/model_cache

不恢复 study OBSERVATIONS、PATCH_FACTORS、PREPATCH、train/test、构造 NATIVE_SCORES 或 dataset_cache。已有完全相同文件只校验复用；已有不同字节、符号链接或非普通文件立即拒绝覆盖。AQ/AE 原始 parts 和小型 manifest 保留在新 taskroot/restore_archive。若完整头已经存在且身份正确，免下载其 parts。

## 发布并审阅后执行

从已发布恢复脚本的绝对路径运行；该命令只执行字节准备：

```sh
/home/qian-qi/HeptaRuntimeTasks/pft-c1ae0dcd7982-aq-eval-v1/venv/bin/python \
  -B /absolute/path/to/restore_inputs.py \
  --binding-commit 3282f8ec127ca3aca00a2d0b4a683b7a11d60659 \
  --deadline-seconds 300
```

默认总准备 deadline 为 300 秒，允许显式设置 30–900 秒。外部监督应留出失败写收据时间；不要启动另一个科学进程来“检查恢复是否成功”。HTTP socket timeout 上限 30 秒，同时有整个准备阶段的 SIGALRM deadline；SIGTERM/普通异常留存失败收据与已产生 partial。SIGKILL 无法在进程内生成最终收据，仍保留进度日志和 partial。

科学输出固定为新 taskroot/evaluation，其 sibling evaluation-launch 也必须不存在。脚本启动前和成功结束前都检查这一点，绝不创建它们。

## 成功与费用核对

退出 0 还需同时检查唯一新生成的 restore_receipts/<本次标识>/RESTORE_RECEIPT.json：

- success=true、ready_for_separate_evaluation=true、required_files_verified=28。
- 11 个 source/protocol、9 个 construction、6 个模型文件、AE、binding 全部按 SHA/字节终核。
- scientific_evaluate_started=false、construct_started=false、model_imports_or_forwards=0、validation_file_accesses_by_script=0。
- preparation_wall_seconds 和 preparation_cpu_seconds 为整个恢复过程至最终收据生成前的费用；外部派发/取回另记。
- downloaded_artifact_body_bytes 是实际从最终 artifact 响应读取的 body 字节，包括失败时已读的 body；复用文件不计为下载。local_assembly_bytes_written 与 reused_verified_bytes 分开。
- HTTP/TLS headers、重定向响应体、TCP/IP 和网络重传未计量，http_tls_wire_bytes=null，不能将上述 body 字节称为网络总 wire 字节。

EVENTS.jsonl 逐文件保留进度。下载和拼接先写专有 .partial，核对后以不覆盖目标的原子 hard link 发布；失败保留 partial，下一次不会自动续传或覆写它。不要删除失败证据来冒充没有发生过准备尝试。

原始收据含本机路径；若另行发布公开摘要，可保留原始收据 SHA 并按实际分享范围处理路径。恢复准备不算科学评估成功。

## 后续科学评估的既定边界

固定 evaluator 会在已发布 binding/九文件/AQ 数组和父模型/AE/资源检查后，才访问 validation。fresh8 是 8 个新评估任务；程序实际读取完整 validation parquet 后重现并排除旧 dev16+B16，再固定选择新 8，并非只打开八篇文本。

科学评估只允许原先固定的一次。程序 exit 0/delivery_complete 仅代表完整交付，必须另读 primary_success 和六个科学门。该恢复脚本不会替 root 执行或重试这一阶段。

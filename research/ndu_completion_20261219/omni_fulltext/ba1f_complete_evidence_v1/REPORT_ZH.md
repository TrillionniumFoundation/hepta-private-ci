# ba1f CUDA 来源门失败：完整原件索引

## 已保存的结论

本次科学执行失败；四模态完成声明为 false。原受控科学子进程的实际 wait 退出码为 1，timed_out=false，后代完整收尾，final_waitid=ECHILD，observed=[]。取回与解包成功只证明失败原件已取回，不改变科学结果。

原 provider job 为 ba1f583c-63e4-4ce7-b696-0690e808472f。科学源码 publication 为 2cf5475e0fb0ed9b815ecc0f4ba4ff27d55c97e1，源码冻结 SHA256 为 60c693e9479b0c51e7b8c9c2ae3959e71e31154e098bf1e80a3e83962733c0f9。旧 A34 原件保持独立，本包不覆盖或代替它。

## 精确失败位置

failure 为 provider_cuda_root_owned_nonwritable_directory，failure_type 为 ValueError。保存 traceback 指向 provider_cuda_copy.py 的 read_fixed(REFERENCE)，在逐级打开参考路径的目录时拒绝。拒绝原件中的 provider_cuda_observation.stage 是 official_reference_gate。

待核映射为 /usr/local/cuda-13.0/targets/x86_64-linux/lib/libcudart.so.13.0.96；官方参考路径是 /usr/local/lib/python3.13/dist-packages/nvidia/cu13/lib/libcudart.so.13。已记录的参考目录链只到 /usr/local，随后失败组件的完整 stat 未保存。本原件不能支持“参考库内容不同”或对未保存组件 mode/uid 的具体断言。它证明的是此目录门拒绝；字节等同性与后续 CUDA 来源门未完成。

imports 的模块循环已完成；maps 拒绝行号 2059，mapped_files=371。这不是整个映射闭包完成或 GPU 运算成功的声明。原始 maps 和 modules 文件、官方分发记录、源码与全部负行均保留在完整 archive 中。

## 完整性与核心文件

完整原 archive 为 3,782,724 字节，SHA256 a4316fcafffd96bd6a24e918bde76c6b9ff17248c07a55e9d1b65de2ed7a9840，包含 326 个文件、展开内容 26,587,735 字节。public/parts 下 20 个分片按序拼接即为该原 archive；前 19 片各 196,608 字节，尾片 47,172 字节。不重压、不重构缺失部分。

公开完整成员范围由 ORIGINALS_MANIFEST.json、MEMBER_CHECKS.jsonl 和 PARTS_MANIFEST.json 给出。core 是便于阅读的完整原件子集；全部326成员由归档保留，不能把 core 子集称为全部展开原件。打包器另在 owned 输出根保留完整原 archive 字节副本；该副本不再重复作为 Git payload。

| 核心原件 | 字节 | SHA256 |
|---|---:|---|
| core/SCIENCE_RESULT.json | 284433 | e48e59edc5e394ca9f071e98d6d2f6fad5a135ab721b93aba6bb3cdcf0989895 |
| core/MAPS_REJECTION.json | 2037 | 0a151e66f1752b3eb69857edfb76d19be47715fbc692a76ec270f1d279d856d5 |
| core/OUTER_RESULT.json | 21226 | 92b03a1411548ab40df733235d0b5b0045233eb42b76697822a26c939dcd5eee |
| core/SCIENCE_STDOUT.log | 521 | 9775dad64a9ff54b57a2e281de259a4ccf9f60292be985e831b6edb47090daae |
| core/SCIENCE_STDERR.log | 649 | af1fa2dbcdddc9123253a3962be5c604c911f24bf193350afc97a55ae2f8769a |
| core/EVIDENCE_MANIFEST.json | 43544 | 87382d4dde6ad1e6824043d44e1d13db6a42f73866ef057041bc1e7376776b95 |
| core/ndu_full_summary.json | 648 | d1f6fbb13ca73d34ce1ea1de9ad7ee4dd391cdd1c1ba14889b0304794f20a9cf |

stdout 保留了 torch_complex 提示和 passed=false；stderr 保留了 pydub 的 SyntaxWarning。这些信息均不替代最终 traceback 的精确失败规则。

## 已保存工作量与其范围

科学 RESULT 保存 optimizer_updates=0、weight_files_written=0；pre_ready_calls 的 frontend_calls=0、neural_calls_before_ready=0。外部 summary 的 actual_requests 和 actual_backbone_forwards 都为 null，必须原样保留；不能用其他阶段的零计数把这两项补成零或成功。

loaded_closure 保存 actually_observed_files=6381、all_known_files_unchanged=true、device_contents_verified=false。该对象记录 199 次 HTTP attempt、wire_bytes=2,757,541,691。它们是这一原来源核验阶段的保存计数，不是本打包任务的新下载，也不是端到端全部 provider 流量或单次模型推理成本。

保存的 worker_elapsed_seconds 为 162.88811840200003；父进程科学 wait 为 165.21052372899987；outer 在归档前为 177.111282695；summary 的含归档 elapsed 为 186.9633558160001。它们是嵌套观测范围，不能相加。bootstrap 的独立 elapsed 为 2.096014406999984；取回三个既存文件的 CLI wall 分别保留在 FETCH_PUBLIC.json，不与科学时间合成虚构性能提升。

## 控制原件与发布边界

ACTUAL_CONTROL_PUBLIC.json 由根代理从真实控制记录另行生成并绑定完整 SHA；本包不读取 provider 凭据、session、endpoint 或私有 Colab ledger，也不复制原 FETCH 命令参数或其 private 原始流。原公开 bootstrap/summary 和完整科学原件按原字节保留。

本报告描述原科学事实。字节打包和 Git 发布各自的完成状态须由对应实际 H、最终 RESULT 及完整远端回读判定；完整 MEMBER_CHECKS、分片和源码存在本身不等于这些执行已发生。打包器只读取、复制、解码归档和核验字节，不运行模型、LP、CUDA 探测或源码中的程序，不放松原门、不自动重试科学任务。

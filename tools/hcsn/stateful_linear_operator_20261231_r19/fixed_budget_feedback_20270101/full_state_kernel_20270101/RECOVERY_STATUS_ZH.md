# 第二项 Colab 资格：科学通过，产物回收存在明确缺口

冻结输入身份已保持；本次科学只执行一次。云端 RESULT.json 确认 44,273 项检查、14,735 次候选入口全部成功。科学 CPU 19.307864817 秒、总 CPU 19.831987066 秒，wall 19.479824366 秒。此为两 cell 的有限完整状态核求积与原目标组合资格，无采样路径、owner 写入或强解普遍结论。

## 已保存的云端原件

原回收工作目录的 artifacts/ 中有11件逐项按云端manifest的字节数及SHA-256校验的原件，包括RESULT、CASES、PROTOCOL、SOURCE_FREEZE、三份PROGRESS、两份较小npz，以及输入/进程attestation。其中9件科学产物和完整stdout/stderr按原字节发布于本包 `results/colab/`。两份attestation及原计划、执行、检查、收集失败、逐件读取、资源reconcile回执保存在私有回收包，已存入Library。来源含账户与endpoint的原始材料不进入Git；公开状态见 [COLAB_KERNEL_RECEIPT_REDACTED.json](results/colab/COLAB_KERNEL_RECEIPT_REDACTED.json)。

## 没有冒充已回收的四件产物

- THEORY.md、kernel_reference.py、qualify_kernel.py：正式下载返回 IntegrityError / artifact_content_mismatch。发送前输入已从先前通过哈希核验的传输归档恢复；这些输入是不同来源，未写入云端 artifacts/。
- two_active_multihit_candidate20.npz：云端 manifest 记录 858,900 字节，SHA-256 d8f063290c09d12b3bf7e4e6b7dd59561a0e481c4846a35fd54c5458f474fbff。第一次正式 fetch 返回 OSError，原请求下的一次读取复核返回 FileNotFoundError，未获得符合该身份的原始字节。未用本地候选输出或新实验替代。

## 资源状态的实际证据

本任务没有调用 release。因大 npz 尚未取回，保留了原请求和恢复路径；随后仅对原 provision key 做只读 reconcile，正式接口返回 FIXED_RUNTIME_NOT_FOUND。不能据此称本任务已释放 runtime，也不能声称收集全部完成。资源消失或不可达的原因未经确认。ROG 私有任务目录、全部 10 输入和已核验产物仍保留，未改路由、权限、缓存或冻结源码。

## 执行环境重启后的恢复

首项已验证的完整云归档，以及第二项 10 输入的原始传输 ZIP，均从先前保存的会话字节缓冲恢复并复核原 SHA。第二项云原件从 ROG 的正式回收目录重新传回。恢复没有重新运行科学。公开归档应明确区分发送前输入恢复、已校验云输出，以及仍缺失的云输出。

进一步只读核查了配置中原job的精确artifact cache：13个现存私有常规文件中没有该858,900字节/固定SHA的大npz，也没有可据同一SHA恢复的缓存副本。该结论仅覆盖原请求缓存，不声称检查了外部备份。

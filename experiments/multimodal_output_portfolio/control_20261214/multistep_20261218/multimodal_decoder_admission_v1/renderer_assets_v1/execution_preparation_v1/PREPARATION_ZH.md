# 完整 renderer 资产下载：唯一普通主机请求

科学源固定根发布 commit 34ed61144fe0c2fa98b9808ed4b98b3f233d2ecc。请求 REQUEST.json 保留既有 key ndu81f0-unclip-assets-c4fa2c55-v1，namespace /home/qian-qi/HeptaRuntimeTasks/ndu-stable-unclip-c4fa2c55-81f0-v1；此前该资产请求从未派发。

launch_once.py（0067afd3d816aebf08a0024e60e466d2d943e9d9）通过 argv 接收固定源码 commit 和 namespace；stdin 是四个冻结 UTF-8 原文，实际 Git blob/SHA256 先核，之后 create-only 写 sources。该 launcher 原始 174d 仅经历格式化及两个必需身份替换（downloader c51bf→d3ac；protocol fdba→90cd），控制流未变。实际 just fmt 与固定仓库 Ruff0.15.13、AST 等价原件位于 ../formatting_v1；原 PATH 缺 just 和未展开 sparse checkout 的两次环境失败均保留，后续成功日志没有覆盖它们。

正常 HeptaRuntime process_start 唯一一次：desktop，既有 Python3.12.3，1800秒、512MiB、CPU100%、nice10。launcher 子阶段1740秒；下载器1700秒并在complete之前再次检查deadline。现有 FSIZE 只读不改，8GiB资产上限及8GiB空间余量保持。19文件6,391,916,119B，全部普通完整文件和精确 provider hash；无拆分规避、无账户/额度改动、无自动重试、无覆盖、无模型或依赖安装。

任何启动 unknown 只协调原 job/key/digest，不改 key 重新派发。失败保留部分文件、DOWNLOAD.jsonl、RESULT或FATAL与外层BEGIN/END、原stdout/stderr。network_received_bytes仅是应用read返回payload，不能当TLS/HTTP及重传总网费。完成后核验 SOURCE_BINDING、四源码前后SHA、全部19文件receipt与外层END；资产权重留在任务目录，不推6.4GB二进制到Git。Git保存固定manifest、source、原件和实际成本。

必须收回原生start/status/read，运行目录的SOURCE_BINDING.json、BEGIN.json、END.json、download.stdout、download.stderr、assets/DOWNLOAD.jsonl、assets/RESULT.json（若有）；发生失败时另留完整原错误及部分文件身份。科学renderer仍需要单独源/预算/依赖冻结，本请求不授权推理。此前32ada/2502/0423207的草稿对象保留；这里没有声称执行过那些请求。

# 027 当前手机 NPU 备忘录与主机读取修复

一次原始后台任务已在安装的 027 上完成 NotallyX 标题、正文、保存、离开和重新打开读回。完整独立消费者通过；第二路 native 审核核对 195 条原生回执、16 次 HTP 前向与 176 次 dense 调用。原外层虚拟屏的正常释放通过两次新鲜检查，显示、任务和辅助进程均不存在，主屏与外屏输入为 0。

`ACTUAL-NPU-NOTES-AND-RELEASE.json` 将每项结论绑定到原件的字节数和 SHA256。手机任务只有一次 Start。修复后的完整消费者在原采集字节上核验业务；随后正式 release 仅核验清理，其 `goal_verified=false` 表示该路径没有重新评价业务，不能覆盖完整业务证明。

当前主机源为 `../host_identity/build_candidate/controller027-r5` 与 `../host_identity/build_candidate/htp-consumer-r2`。生成器、fragment 与 route 的精确 source pin 一并更新，实际生成 driver 与已部署热修复逐字节相同。旧 r4/r1 和其历史回执保留在历史路径，当前选择见 `../continuation028/CURRENT-INTEGRATION.json`。

新 consumer 套件可从仓库直接运行：以本候选 `027` 目录作为 `--root`，运行 `host_identity/build_candidate/htp-consumer-r2/qualify_host.py`，并传入一个尚不存在的 `--output` 目录。它检查当前生产源码的字段和身份绑定，所有合成样本均标为 HOST_FIXTURE_ONLY。新增 CI 运行相同入口；它不代替真实手机证据。

Notes 的有限状态、精确字面意图和工具契约已得到此项验收。商品和机票仍有各自的请求与结果验证缺口；316 配置目前仍限定 Notes。该结果不能被记为通用 foundation model、全应用通过或 HMX 利用率已证明。小米路由源码仅为未部署候选。参见 `app-routes/APP-ROUTES-027.zh.md`。

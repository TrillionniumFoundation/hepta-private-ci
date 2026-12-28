# Colab / Kaggle 接入的有界只读调查

日期：2026-12-21。范围：已配置的 HeptaRuntime `main`、`pocket4`，已知 runtime 源码入口与标准配置路径。没有安装工具、启动训练、提交云任务、修改工作进程或读取认证配置／环境变量值。

## 结论

**本轮未确认一个可以实际调用的 Colab/Kaggle dispatcher、worker 或 API。调查停在运行时接入／文件读取边界；这不证明 Colab/Kaggle 资源不存在。** 不能把主 shell 的 PATH 中没有 `hepta-compute` 写成“没有该计算资源”，也不能把目录中的程序文件写成“已注册且健康的云 worker”。

## 已有来源线索

此前 pocket4 的只读文件定位 job `1a29b52448f-d253-6f20` 已取得完整输出，列出下列入口。本轮沿用其已知路径，没有重新遍历全盘，也没有重派该 job。

| 主机 | 已发现的源码路径 | 能支持的判断 |
|---|---|---|
| pocket4 | `/home/alex/hia-497-current-service-source-closure-r2/runtime/tools/cloud-compute/router/hepta-compute` | 原文件清单中存在该 wrapper 路径；本轮未验证可运行 |
| pocket4 | `/home/alex/hia-497-current-service-source-closure-r2/runtime/tools/cloud-compute/router/hepta_compute.py` | 存在候选 Python router 源码入口；尚未取得 CLI schema |
| pocket4 | `/home/alex/hia-feca16-runtime-postfork-capacity-v1/runtime/tools/cloud-compute/router/hepta-compute` | 另一个已知 runtime checkout 中的入口线索 |
| pocket4 | `/home/alex/hia-feca16-runtime-postfork-capacity-v1/runtime/tools/cloud-compute/router/hepta_compute.py` | 同一替代 checkout 的 Python router 线索 |

原定位命令的 `rg` 返回 2，部分其他路径有权限错误，故该清单不是全盘完整性证明。上表只保留明确返回过的路径，不推断文件对应的是当前运行版本或已部署服务。

## 本轮实际可达性与错误

| 检查 | 实际结果 | 解释边界 |
|---|---|---|
| `host_health(pocket4)` | `reachable=false`、`authenticated=false`、`status=timeout`；工具声明的 deadline 为 10 秒 | 当次 SSH 探测未完成，不是 GPU/worker 健康检查 |
| `host_health(main)` | `reachable=true`、`authenticated=true`、`status=healthy`；SSH invocation roundtrip 约 746 ms；平台 macOS | 只证明该次认证 SSH challenge 成功 |
| main 的只读目录／CLI 调查 | 新 job `1a29b5f6c15-d253-704c` 返回 `launch_unknown`、`Remote launch outcome unavailable` | 无法确认该命令是否已经运行或完成 |
| 对上述原 job 的 status 与 stdout/stderr 读取 | 两项均返回 `direct SSH original deadline expired; no automatic retry` | 未取得调查输出；保持原 job 身份，未另行派发 |
| 对第一个已知 pocket4 wrapper 的直接只读文件获取 | `multi-file read could not complete; verify configured read roots, regular single-link files, strict UTF-8 and byte budgets` | 错误未区分配置读根、文件类型、编码或大小等原因；不能改写为“文件不存在”或“云端离线” |

最后一次文件读取仅请求一个已知 wrapper，限制文件 8 KiB、响应 16 KiB。失败后结束本片调查，没有通过其他执行入口绕过该读取边界。

## 非秘密配置与下一步所需证据

本轮没有取得 router 的参数定义，因此不能可靠列出该版本的必填配置键、status 子命令或服务 URL，也不猜测环境变量名。main 的只读调查脚本被限制为标准 checkout 路径、CLI 路径、源码接口和环境变量名称；不打开认证配置、不输出环境变量值。该脚本的实际执行状态仍未决。

要把候选入口升级为“可用计算资源”，后续至少需要从已核验版本的源码／帮助中取得实际调用方式，并取得其只读 dispatcher/worker 状态：支持的 Colab/Kaggle 后端、已注册 worker、最近健康状态及任务接入条件。这些非秘密信息目前均未确认；目录名称和历史 PATH 状态不足以替代。

接入恢复后，应先读取 **原 main job `1a29b5f6c15-d253-704c`** 的终态与输出，避免重复同一未决调查。随后在允许的读取范围内核对已知 router 源码，再按其真实接口执行只读状态查询。当前没有任何依据把云训练写成已经启动，也没有依据宣布 Colab/Kaggle 不可用。

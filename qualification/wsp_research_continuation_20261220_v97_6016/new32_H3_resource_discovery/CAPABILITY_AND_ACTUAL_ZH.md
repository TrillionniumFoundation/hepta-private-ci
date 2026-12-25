# H3：一次正式 Kaggle T4 查询与来源合同静审

本次唯一正常 evaluate 为 controller `1a29f78b880-d253-cb88`。权威 state=succeeded、exit=0，完整 durable stdout **923 B / fd5b02b0a4ddb98faaa5abb943cd16732ee19d321357d0972f38ef708a0794e4**、stderr=0；正式评估记录 elapsed_seconds=**1.844**。三个已配置账号均 ready=false，唯一 blocker 为 `HTTP_ERROR`；未取得可用 GPU 配额或 image 身份。未创建 plan、分配、模型调用，也未自动重试或轮换账号。控制器退出 0 只表示评估完成。

原字请求、START、STATUS、完整 read/hex/stdout 均在本目录。`authenticated=false` 是 router 候选初值，HTTP_ERROR 在 quota 读取抛出；本证据不足以把问题定性为密码/认证错误。

## 固定官方入口代码能确认的能力

静审实际正式 base router **125670 B / 357a695eec57a5b324ead1b6e69eaed1e934c0aeb0af537670e7728d16fe84d4**；resource_profiles **8652 B / fc664542ce0db61828506a24d700295cc0a386518eb271bdf36201af6aba6b45**。这是同一已安装 v18 正常 CLI 的来源绑定，不从当前 main 猜测运行能力。

| 项目 | 源级事实 | H3 后继需要明确的边界 |
|---|---|---|
| GPU | kaggle_submit_args 把 T4 映射为 NvidiaTeslaT4；正常 probe 查 quota 与 notebook readiness | 配额不是分配保证；本次均 HTTP_ERROR，无可用 T4 实证 |
| 可见性 | intent 固定 kaggle_private=true；计划记 private_notebook | 不是公开 notebook；不能换账号接管其他任务 |
| 网络 | 只有 intent.kaggle_internet=true 才附加 --internet | H3 固定模型/数据下载需要显式网络修订；Colab 的 provider_default 不能照抄 |
| 私有输入 | 正式 private manifest、dataset receipt、挂载前 attestation 和 ownership 校验存在；私有输入总界 64 MiB | 当前 H3 输入已绑定在原 source/config，不需要另造私有上传路径；新增输入接口必须另审 |
| source | 一般 MAX_SOURCE=2 MiB；正常 Kaggle envelope 逐字保留原 source 并形成完整执行 manifest | 原 261953 B H3 source 小于该界，但这不是环境/输出合同已兼容的证明 |
| collection | 正常 COMPLETE 后下载远端 manifest 所列文件，逐件 size/SHA 验证，再核声明工件；默认总 cap 64 MiB，正式可选上限 1 GiB | 仅声明一个 ZIP 不代表只下载它；source/envelope 会列出 cwd 下所有文件 |
| Colab profile | public-ml-600s-work1g-art32m-v1 明确只允许 requested_provider=colab | Kaggle 不能冒用同 profile 或宣称等价 cgroup/输出门，必须显式 provider revision |

## 发现的实质兼容性缺口

H3 原 wrapper（14724 B / 2238bbe4cc157c53d4380532e56fdf7a3670f4033b60c976ad69f0a8c5b9beaf）将 output 和 work 都置于 cwd 的子目录。原 worker 在 work 内保存代码、依赖与模型缓存。正式 Kaggle envelope 对整个 cwd 递归列举并哈希，正常 collect 也处理完整 manifest。因此，直接照搬原 source 会把这些 work 文件纳入平台输出；**不能把它声称为与 Colab 的单 ZIP 收集等价**。本轮没有派发该不完整方案。

若以后正式资源可用，最小候选 provider revision 至少应审阅：外层 work 移至平台输出根之外、原八科学模块与十三输入逐字不变、保留完整 30 件原输出和单 ZIP 的真实总输出界、600 秒中 platform envelope 的额外哈希成本、显式 internet、实际 Torch/CUDA/NumPy/T4 身份。以上只是待审设计，未改原 H3 source、未形成新 plan、更未执行模型。数值 producer 不满足原门时必须作为前置失败留存，不现场调包或放宽门。

两条 Colab 计划前失败和这一次 Kaggle 无可用结果均属资源/控制链证据，不能算三臂实验完成或模型质量失败。当前可继续的具体工作是固定 Colab inventory 的一次隔离、值剔除诊断；其 source/资格/观察请求另成审阅包。

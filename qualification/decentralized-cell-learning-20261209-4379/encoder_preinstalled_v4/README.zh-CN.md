# Qwen3-0.6B：九份输入文件身份已恢复，T4 编码未运行

**本轮只通过输入身份检查。** 原请求 `hepta-objective-qwen-preinstalled-4379-v4` 单次提交，Kaggle 版本 1 返回 ERROR。受管 CLI 的 COLLECTED 表示已回收该失败版本的完整日志，没有回收模型制品。预装的 Torch 是 `2.11.0+cpu`，原 T4 合同要求 CUDA。程序在加载前以 `T4 task lacks CUDA; no CPU substitution` 停止。模型加载、前向、学习更新、SharedEncoderOwner 调用、新用户轨迹和新任务评估均为 0。

## 原始输入与开销

固定仓库 `Qwen/Qwen3-0.6B`、revision `c1899de289a04d12100db370d81485cdf75e47ca`，依据前一资格包 `../encoder_profile_restore/historical_encoder/ORIGINAL_PINNED_ASSETS.json`。本次只读挂载 `qwen-lm/qwen-3/transformers/0.6b/1`。它与原 Hugging Face 目录不同：缺 LICENSE，README.md 与 tokenizer_config.json 的字节数不同。只使用其中身份一致的权重和五份小文件。

| 步骤 | 实际动作 | 数据量 | 时间 |
| --- | --- | ---: | ---: |
| 运行前准备 | 从固定 revision 取 LICENSE、README.md、tokenizer_config.json，三次 HTTP 200，逐件核验并内嵌冻结源码 | 35,040 B | 34.205888 s |
| 受管执行 | 对单一只读权重流式核验 SHA-256 和前后文件属性，权重写入 0 B | 1,503,300,328 B | 15.337461 s |
| 同一执行 | 验证挂载的另五份小文件及三份内嵌原件；预装依赖及 CUDA 条件检查 | 15,872,305 B + 上述 35,040 B | 任务总计 50.093866 s，含权重核验 |

九份原件合计 1,519,207,673 B。模型任务禁用网络，安装尝试 0，下载 0 B，未修改任何资源限制。准备耗时、任务程序耗时、提供方排队和实际计费分属不同口径；没有账单证据。权重、挂载目录、原运行后端和编码特征是四种不同身份。本轮不主张恢复历史 1024 维非归一化后端，不接既有 3072 维路由器。

## 证据索引

- `source/qwen_profile_restore_v4.py` 为提交的 34,292 B 冻结源码。模板、生成和三份公开元数据准备脚本同存。包含原模型许可证的压缩内嵌字节，完整权重不入库。
- `runtime_receipts/` 保留初始计划受阻、原请求缺席、同账户恢复、一次执行、核对及回收。另保留旧 V3 原请求的后续只读核对，旧结果不改。
- `evidence/router-receipt.json`、`provider-log-pages.json`、`stdout.log` 为原件，`RESULT_FROM_STDOUT.json` 只重排同一条标准输出。原始日志 6,701 B，SHA-256 `59142869fe04fcd74cc5b54baf32ab232f6c0be87d120b728cbfdbc918afaa8a`。
- `SOURCE_AND_RESULT_PINS.json` 汇总输入、结果及成本。`assembly/package_encoder_v4.py` 保存本次工作目录中的组包校验程序，依赖原工作目录布局；不是单独运行模型的入口。

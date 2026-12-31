# 精确 Pythia-14m 既有缓存只读核对

已从当前执行账号的实际 HOME 推导标准 Hugging Face hub 缓存路径，并确认根目录实际存在。当前没有观察到覆盖该根的相关缓存环境变量。仅核对指定 revision f1545025bb394553a7f4e547db0874886f05ef9c 的 model.safetensors；目标不存在。随后通过正常文件身份工具核对同仓库中预期 SHA256 命名的 blob，返回 FileNotFoundError，缺失发生在 models--EleutherAI--pythia-14m 仓库目录。没有递归扫描其它模型、任务库存或其它存储。

此次没有读到模型字节：checkpoint hash reads 0、bytes 0、数组解码 0、模型前向 0、下载 0、业务文件写入 0。只读 helper 的权威终态为 succeeded/exit0，表示检查完整完成，并不表示找到了模型。其 main wall 0.000089147 秒、self CPU user 0.01164 秒/system 0.00194 秒、peak RSS 17,080 KiB；独立文件工具的 CPU/wall 未返回。

原始 fetch 仍 UNKNOWN，没有改 key、没有重提下载、没有释放，也不以缓存不存在推断原任务终态。未在这个已经确认的标准缓存根找到已固定输入，后续科学实验仍不能据此准入；其它位置是否有副本保持未观察。公开 projection 去除远端主机、绝对路径、运行 job 身份，保留精确目标身份和所有已知计数/成本。

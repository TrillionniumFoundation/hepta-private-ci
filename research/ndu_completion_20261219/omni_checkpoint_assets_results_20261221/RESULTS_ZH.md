# 固定多模态 checkpoint 的真实头部与音频资产

读取固定 lijiang/Omni-Diffusion 提交 2233ee1ae2aa2b63e00466197afdeea0ca9e0901，以及 FunAudioLLM/SenseVoiceSmall 提交 b89267fa807589e4cdafce084da4ed022326d062。实际 H 作业退出 0，约 128.243 秒；取得并核验 10 个小资产共 10,662,356 B，以及四个 safetensors 头部共 165,504 B。每个分片均通过两次精确 HTTP 206 读取取得长度和头部，未下载权重 payload。

四个分片包含 1,260 个 BF16 tensor，共 8,037,762,367 个元素，其中音频相关键有 921 个。权重 payload 为 16,075,524,734 B；包括头部的四分片总大小 16,075,690,238 B，加 127,992 B 的索引后为 16,075,818,230 B。这三个计量不同，不能把索引与头部计入参数内存。

真实音频形状包括 CTC 25,055×512、音频 embed 16×560、投影 3,584×512 和 3,584×3,584、512 维投影前 LayerNorm。真实配置/BPE/CMVN 已取得完整 SHA256，后续严格加载必须绑定这些文件与全部键。

RESULTS.json 保留全部取得的资产身份、HTTP 请求、头部身份与 checkpoint 元素计数；只移除了与科学结果无关的本机索引路径。TENSOR_HEADERS.json 是完整原始解析记录；fetch_headers_and_assets_v1.py 是当时实际执行源码。

本次模型导入、模型执行、权重 payload 下载均为 0。这里只核验头部和小资产，尚未核验四个完整分片的 LFS SHA256。不得据此声称真实 8B 模型已经加载、量化成功或完成多模态推理。

# 原始完整 full-theta 实验归档

这 26 个二进制分片无损保留同一次实验的全部 111 件原文件，共 119,505,796 B，包括 80 份输出树和实际媒体、完整 checkpoint、梯度、质量及选择记录。重组后的 actual_originals.tar.xz 为 13,399,588 B，SHA256 为 2c8c16abf1dd30549d33c1f3194bd5f43a4b32434d493673f9e444a3c1a01a95。分片只用于传输，不是额外实验。

运行 python3 REASSEMBLE.py，会逐片核验并以 exclusive create 写出同一归档；不会运行模型、训练、选择或求根。MANIFEST.json 绑定各片、完整归档和原始 ARTIFACT_MANIFEST.json。解包时保留原始目录和所有失败/拒绝字段。

原唯一科学作业 1a294e306c8-d253-841 正常 exit 0；publication_complete=true 表示固定实验及文件完整，不表示质量门通过。原训练决定 selected=null，两候选都未满足全部原训练门；deployment_accepted=false。ROOT 已独立接收全部原文件并完成 1680 项字节与名称检查；进一步的有理语义、更新和质量核验在相邻接收报告中逐项记录。

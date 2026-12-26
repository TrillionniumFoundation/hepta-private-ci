# Root 待绑定的当前输入

本包 source/freeze 已固定；以下是实际运行前最小缺项。所有 `null` 保留为未发生，不通过未来 H 动作倒填“预检完成”。

## 只读来源边界

完整历史 pins 在 HISTORICAL_INPUT_EVIDENCE.json。唯一历史绝对模型路径来自 multilingual prepared receipt：
`/workspace/scratch/528d510b462f/model-cache/multilingual-minilm`。
它不等于英语 all-MiniLM-L6-v2，也没有 ROG 当前存在证据。本包不会访问这个路径。

英语模型的完整 repo/revision/六URL/length/SHA 已冻结在 MODEL_SOURCE.json；六文件共23,514,300 B，ONNX为原 official dynamic uint8 AVX2。Root 可在实际已有且 canonical 的模型目录逐件只读核同，再给 source.json 的真实原始 bytes/SHA；source.json 必须 JSON语义等于 MODEL_SOURCE。若不存在，先保留缺失。新下载/安装需独立任务，不能作为本请求隐含动作。

## 两阶段实际绑定

**build AUTH**需要当前原 compiler full snapshot 的完整 bytes/SHA，当前 Owner15 critical 全部核同，以及 SOURCE21/workspace10505/cache2268 完整材料化记录。原历史 compiler reference 在 evidence 中，但它不替代现时 snapshot。旧 workspace/target/缓存不能在此新ROOT被默认为现存。

**integration AUTH**另需成功build完整H/RESULT/MANIFEST及 retained artifact 的实际 path/pin/metadata，以及 NUMERIC_BINDING.actual.json 的真实pin。accepted_build 的 H 必须含 job_id、request_digest、exit_code=0、complete/durable/terminal_confirmed/stdout_eof/stderr_eof 全true。artifact原字段直接来自已验证 build.RESULT.artifact.retained，不重算或猜 binary 名。

NUMERIC_BINDING 至少包含：
- model_directory 与全部7 file pins；
- /proc/cpuinfo 当前解析 vendor/family/model/stepping/flags 的有限去重列表（每组含AVX2；最多8组），并保留原读取来源；
- 在将实际使用的 `-I -S -B` 解释器下观察的 executable/prefix/exec_prefix/version；
- 唯一显式 site、允许的canonical roots≤8、完整文件catalog≤2048（含实际Python/stdlib/NumPy/ORT/tokenizers/BLAS/其它mappedELF的全SHA）、critical≤32、精确aliases≤32；
- 原声明版本 numpy2.3.5/onnxruntime1.24.1/tokenizers0.22.1，实际 module_origins、available_providers；

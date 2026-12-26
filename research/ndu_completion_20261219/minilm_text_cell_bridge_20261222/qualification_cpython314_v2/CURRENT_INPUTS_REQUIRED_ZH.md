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
- 独立只读观察 provenance，actual=true。模板本身不是准入结果。

runtime.files 只列外部运行库文件；本包自动加入21个SOURCE文件和5个固定numeric源码文件，不能在外部catalog重复列入它们。合并后仍≤2048。allowed_roots也必须覆盖固定SOURCE与checkout内这5件源码；目录允许范围不是自行批准未知文件，所有实际文件仍须逐件出现在合并catalog。

新H会在 import 前全读这个catalog，加载后与末次再对所有实际module/map文件核同。目录SHA相同不代替实际loaded closure。Root若没有这样的当前闭包，就不能批准 integration；不得借用PEN/旧Torch环境名或自动pip。

Root在integration批准时填两个完整scope的 `expires_at_ms`，须覆盖计划H和两次原Cell使用，保持request_id=text-emit-0/1和其它固定identity。过期真实失败，不续期重生成packet。随后冻结 AUTH 原字节SHA填入REQUEST最后一参。packet/manifest/result pins只来自该次实际输出，仍为未来空槽。

## 当前独立部署与旧失败的边界

本后继将当前资格根改为 /home/qian-qi/.cache/ndu-mm384-282018-v2，并同步两份源/缓存清单的顶层root；全部成员原字保持，根长度与旧v1相同；原Unix socket预算不变。English部署候选 c1c042a89a0f6a547111470c5dad4439f38b115b 使用 /home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v1 的私有 venv_v1/model_v1。只有实际部署及当前模块/ELF观察完成后，Root才可填写上面的真实路径和原始pin。

ABI原件 c9cae113a56df959dffb768faa698125a55bd69b 已通过，仅证明普通CPython3.14和stdlib可用；不代替该私有venv、ORT1.24.1、真实CPU/模型、完整loaded闭包。此资格入口不安装或下载，也不消费预计wheel值。旧失败06474b3c67729c8eb1edffc263c2944547e60ff4及原ORT1.23.2外层不改。

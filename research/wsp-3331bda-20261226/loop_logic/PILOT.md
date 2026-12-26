# 公开逻辑权重首轮复核

先固定四项各自文件顺序开头连续两题，索引 0、1。BBH 两项为 boolean_expressions、dyck_languages。BBEH 两项为 web_of_lies、shuffled_objects。只读两个公开上游主分支的已解析提交 9ee07bd481feebf959a6b59d61ea57bdcf30964d 与 80d12ca916b7158f22293fcf3144f4d3d854d4be。BBEH 依该版 bbeh/evaluate.py 的 evaluate_correctness 另计规范化成绩。BBH 以原 target 严格文本相等为主，另计只规整空白和大小写。不给网络额外提示，不读取标签生成输入。

使用 looped/pins.json 指认的 mbzuai-oryx/LoopedWSP 提交 faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd 未修改的 weights/run.py。仅调用 load、prompt、generate、answer，FP64，单进程单 BLAS 线程。每题最多 240 秒单进程 CPU 时间，超时、上下文溢出、非有限计算和运行异常均记录，不算答错。首次运行结束后再预先固定追加题量。保留输入文件摘要和顺序摘要、生成结果摘要、字符数与耗时，不保存或发布原题、权重文件。

# 固定剩余输入的分段部署后继 v4

保留 d177f2a096e4fd11d246bac930b874ba67e13cef 全部冻结原件。本后继不扩大整件时间，不改变依赖、English revision、全文件长度/SHA、25个取得Owner或4个离线Owner；原2574字节离线块与Owner7逐字不变。

新源码写 source_v2，批准写 transport_v2，新证据写 acquire_v2/install_v2；仍位于独立 runtime-v2 根。旧 source_v1/transport_v1/acquire_v1/install_v1 不覆盖。wheelhouse_v1/model_v1/venv_v1 保持已约定的最终路径，但创建时必须不存在，不能重放另一候选的失败目录。

8件大于512KiB的对象是 numpy、tokenizers、sympy、mpmath、huggingface_hub、PyYAML、hf_xet及English ONNX。它们分别32/7/13/2/2/2/7/44段，共109段；其余17件一次整件GET。FIXED_REQUESTS.json给全126主请求。每主请求最多4次明确白名单跳转，HTTP open总帽630；每跳重新加入完全相同的Range和identity编码。禁止隐式redirect、任何重试和大对象200fallback。新对象是否支持206仍未知，不能从旧ORT或同域名推定。

每个大响应必须是206，Content-Range精确为该固定区间及已冻结总长，单个Content-Length如存在也必须精确。接收字节、EOF、落盘fsync与响应close成功才进入下一段。每件末尾仍核整个原SHA。小件保持200整件及全SHA。网络数据总56116969字节，最多126个越界探测字节；各文件512次read调用帽、总12800。固定填满read的成功算术是998次，并不是预填实际次数。

原file截止仍 ceil(bytes/20480)+60，原Owner另30秒；大段取min(file截止,段开始+60秒)。socket≤10秒不证明高层urllib.open/HTTPResponse.read至多耗时10秒，也不推出70秒段硬界。原25 Owner上限和5004、work5160/final5320/H5400均保持；installer原900秒保持。若传输不满足这些有限门，则明确失败并保留新前缀。

新增工作含每段hash（共56116969输入字节）、126次数据fsync（较父增加101）、更多HTTP/TLS握手。物理IO/CPU/能耗/价格未知，不计为零。重定向记录只保存状态、白名单host、path/query的SHA及close事实；没有signed query正文泄露。64KiB原stdout帽不放宽，固定44段最大记录的结构上界小于此帽。

ORT前件仍是bc9c8f23的独立24段完整成功；此前两次失败保持。剩余取得的实际H、RESULT、MF和安装实际全部null。安装仅在Root接受全部原始输出及27文件的当前full pins之后执行。observer后继按新stage-result.v3与四条当前安装Owner消费，不制造旧30条成功。所有候选尚未执行；无模型forward或原13资格重放。

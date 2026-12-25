# USPS raw acquisition v3：仅拒绝重定向时接管原 response

## 确定源码问题与最小变化

原 frozen_source_v2/acquire_raw.py 的 NoRedirect.redirect_request 直接抛 ValueError。
固定 Python 3.14 urllib.request.http_error_302 在第 697 行调用该回调，在第 715–716 行才读取和关闭 fp。
回调抛出后 opener.open 未返回，因此原外层 response 仍为 None；ValueError 又不进入既有 HTTPError 接管分支。
这是一项静态发现，原 v2 没有在本次被执行，未声称实际发生 GET、重定向或泄漏。

新代码只把这一抛出改为 urllib.error.HTTPError(req.full_url, code, 固定拒绝消息, headers, fp)。
它保留原 fp；既有 except 在 response 为空时接管 HTTPError，原 finally 明确调用 response.close()。
第一次 fetch 错误仍保留；close 若失败由原 remember('response_close', error) 追加 cleanup_errors。
不返回新 Request、不读取重定向 body、不调用 parent.open，不产生第二 GET。
原 HTTPError 的 addinfourl/addinfo/addbase 链保留同一 fp，并使用标准库关闭包装；本修订不替换 urllib 实现。

## 保持的合同

固定 HTTPS URL、系统 TLS 校验、禁用环境代理、Accept-Encoding=identity、唯一一次 open、15 秒 socket timeout 均不变。
raw 8 MiB、fetch 60 秒、stdout 后 final 100 秒、结果 64 KiB、H 120 秒/256 MiB/CPU100 均不变。
完整原 bytes/SHA/MD5、EOF、写入、fsync、readback、首错与原 stdout/stderr 责任不变。
下载 SHA 仍为未取得；历史 MD5 不是数据授权或真实性证明。数据许可状态保持原未确认声明。
新 source 根 acquire_raw_only_v3 与新 output acquisition_run_v3 均独立；frozen_source_v2 原件保持。
REQUEST.proposed.json 只给 Root 审阅派发；actual H、网络结果和 cohort 均为空。
只有本文件获取阶段可独立审阅，不使其余模型模块或缺失的 exposure index 成为可执行科学闭包。

## 固定来源

- 原 acquire_raw.py：7737 B，29223d52a4230c330fedeca596477af4b35697da37467a5abad438783a172ac1。
- 原 REQUESTS.proposed.json：2377 B，97db7d42b2b4f7f77103ab329049f7f891179af2c19abc94ce6b05f106864c59。
- /usr/lib/python3.14/urllib/request.py：77037 B，7465dbf037295f8f04774c453ab84c31879999c507fa16a82627ce9bd9615992；本次读取 660–730 行完整相关分支，整文件 pin 由 file_info 取得。
- /usr/lib/python3.14/urllib/error.py：2415 B，d12b3cc66af3f42a8ebe63e1c91d24f92c6237b6a93a3702938dffabd812d77b；本次全文读取 HTTPError 的原 fp 接管。
- /usr/lib/python3.14/urllib/response.py：2361 B，7e6c3b6d7a95f0d74f5968f51a87adae8a51bf42390cdfec98c7a99203e7bb76；本次全文读取包装链。

源码差分仅 1 行删除、2 行增加；逐字补丁复建与全文回读是字节验证，不是 AST、导入、网络或运行测试。
本包没有新增 qualification、solver、模型、AD、安装、H 或 Git 效果。Root 保存未来正常 H 两流与所有真实终态。

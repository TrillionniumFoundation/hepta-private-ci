# Torch v2 完整 wheel 恢复

原 H job `1a28684181f-774e-3a17` 于 2026-12-18 00:42:37 UTC succeeded/exit0，未超时。完整 wheel 为196253677 bytes，SHA256 `5a6363570c753812540a05eb82380e329469cbe668643e88111414c12627711f`。worker与parent分别复核全文件；原v1 partial保持。原v1超时记录保留，不重写成成功。

27个逻辑分段请求中第22次TimeoutError，保留2031616 bytes后按原合同续传1次；全job未重启。parent publication前1422.453440005891秒，command1421.041002877988秒，组清理0.00005989056080579758秒。实际cgroup512MiB/CPU100%、单CPU/nice15；AS/FSIZE未修改。新输出196348704 bytes、准备目录485646050 bytes为publication前观察值。

父回执6547 bytes/SHA256 `b48e37ca38bdeb082d36ff7b63a59b3f64176c651086a95d0632624d977edcf5`；worker11011 bytes/SHA256 `a2dc20a7ccf350b252ff3684b6f38755aa59dddc992e3949f34004ee7601ebcb`。本目录保留原件、完整transfer stdout与H原文本。wheel保留在目标任务目录，不重复上传大依赖。

此步pip/model/science调用均0。据真实成功回执，resolver唯一job `1a2869bd224-774e-3b21` 已启动；解析、安装及5项实际import结果另核。原H u64 fingerprint未经数字重写。

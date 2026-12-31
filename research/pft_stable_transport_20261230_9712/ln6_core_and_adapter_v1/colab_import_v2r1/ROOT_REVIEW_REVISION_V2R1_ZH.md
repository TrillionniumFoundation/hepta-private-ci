# V2R1 静态修订记录

根节点审阅指出 V2 草稿 SECRET_ROOTS 比实际 V1 收窄。该误差来自准备代理的旧内存源，不应声称原 guard 全部沿用。V2 原字节、已 create-only 的两远端文件和准备包全部保留；没有执行 V2。

V1 当前持久原件 diagnose_imports.py 为 7466 B / SHA256 422000c30960e247dfc7b98517fab84e93534d5ee6198e83a9b27925356598c8。本修订逐字恢复其五项 SECRET_ROOTS：~/.local/state、~/.config、~/.local/share/keyrings、~/.colab-cli-oauth-config.json、~/.netrc。GOOGLE_APPLICATION_CREDENTIALS/CLOUDSDK_CONFIG 动态追加逻辑未改。sanitizer 全字节不变，仍1860 B / 210d8ae4e099be37d1faa7e52981ddeab8cf9faa20de4cac1ec571b70bb8dabd。

V2R1 相对已审 V2 只替换 SECRET_ROOTS tuple；启动 flags/env/release、五 pin、两目标、资源和返回语义不变。待派发 key 仍 pft971240-colab-import-only-diagnostic-v2（此前0派发），新 request 仅替换 stdin。没有资格/SDK/auth/provider执行；根节点唯一审阅及派发。

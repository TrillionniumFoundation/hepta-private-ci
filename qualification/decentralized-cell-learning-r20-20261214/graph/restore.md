# UTF-8 归档核对

[文本副本](decisions.npz.zlib.b64.txt)由原始 decisions.npz 整个文件先按 zlib 压缩，再按标准 Base64 分行编码。原始档案 198,088 字节，SHA-256 为 5e0a51d895ca053483b8562cc25acc88401c95fb4e83b4de9f45ee4cac2cac09。

[验证程序](verify_text.py)只用 Python 标准库，在内存中解码，检查流终点、摘要、成员名称和校验码。原 NPZ 存在时还逐字节比较。验证程序不改写目录。以下第一条命令直接核对文本，第二条将恢复出的字节送到摘要工具。

~~~bash
python3 -B verify_text.py
python3 -B verify_text.py --binary | sha256sum
~~~

若传输渠道只提供 UTF-8 文件，在本目录缺少 decisions.npz 时可用以下命令恢复。子 shell 启用禁止覆盖，验证成功后才将临时副本移入缺少的原名。原始实验算法和数字均不改变。

~~~bash
( set -C && test ! -e decisions.npz && python3 -B verify_text.py --binary > decisions.recovered && mv -n decisions.recovered decisions.npz )
python3 -B verify_text.py
python3 -B audit.py
~~~

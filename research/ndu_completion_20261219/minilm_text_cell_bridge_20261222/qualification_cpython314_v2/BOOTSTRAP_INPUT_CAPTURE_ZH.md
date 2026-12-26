# Bootstrap pip 原件与实际绑定

本说明附属于部署索引 c1c042a89a0f6a547111470c5dad4439f38b115b；不改变五个部署源码或当前科学资格入口。这里没有预填实际 pip 版本、wheel 路径、大小或 SHA。CPython ABI 已实际通过，resolve/deploy 尚未执行。

## 已确定的解释器和来源

Root 的正常提交 c9cae113a56df959dffb768faa698125a55bd69b 保存 ABI_ORIGINAL.json：1282 B，SHA256 b61353ddf301ba1cb8ea5f2fd937d03499fe3119037b745540ba3444aefc2ca9。实际 /usr/bin/python3.14 为7477160 B，SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41；普通CPython3.14.4、x86_64、glibc2.43。ABI只观察stdlib模块origin存在，未把模块正文或pip wheel当成已核原件。

resolve 的 deploy_support.bootstrap_inventory 将按该ABI原origin读取 /usr/lib/python3.14/venv/__init__.py 与 /usr/lib/python3.14/ensurepip/__init__.py，每件上限2MiB，完整UTF-8/whole SHA及首末metadata；不import ensurepip，也不创建venv。允许根只限Root明确批准的stdlib及精确 /usr/share/python-wheels。原helper为 b025b4ecd36ec7ff205a0fbffcf3491f0da1af28。

## 实际选择与保存字段

返回 RESULT.bootstrap_before.modules 的 venv/ensurepip 各含 path、pin{bytes,sha256}、metadata。selector先取当前sysconfig.WHEEL_PKG_DIR：若配置存在，最多枚举256个目录名，按文件名字典序取最后一个 pip-*.whl；没有可选者时，从实际ensurepip源码唯一字面 _PIP_VERSION 形成同目录 _bundled/pip-VERSION-py3-none-any.whl。任何不同格式/来源/非canonical路径直接失败，不扫描其他venv或缓存。这个selector是要由Root核对实际源码的候选合同，不是由ABI存在性推出的安装实现事实。

selected_pip 给出实际绝对path、whole pin、metadata、version；读取上限16MiB。模块再完整复读，任务末尾重新bootstrap_inventory，要求 bootstrap_after == bootstrap_before。目录内容、source或selected wheel变化不能继续。部署同样要求自己的bootstrap_before与已接受resolve.bootstrap_after逐字段相等。

Root接收resolve后，应保全完整RESULT/MF/20份原PyPI JSON/所有Owner流，并按上述实际path另行完整读取两份stdlib源码及所选pip原wheel。每件以其本次文件version固定分块、校验完整bytes/SHA并比较首末metadata；若不可读或已变化，不批准deploy。将这些原字节或无损分片以及映射清单正常发表，不能只保存一份自行写出的版本摘要。当前包没有声称resolve输出已内嵌这三个原始文件，resolve保存的是完整身份记录。

## 部署前后的强制门

Root须阅读实际venv/ensurepip源码，确认sysconfig目录与字面版本规则就是此解释器将采用的规则，再填独立AUTH.deploy；不执行待选wheel来“验证自己”。deploy_wheels.inspect_archive 对同一pip wheel逐普通成员核CRC/RECORD SHA、size、METADATA/WHEEL；固定门要求纯py3-none-any、包名pip、选定版本且无当前生效外依赖。临用前再完整核同bootstrap_inventory，随后唯一原Owner执行 /usr/bin/python3.14 -I -S -B -m venv --copies --without-scm-ignore-files 到新venv_v1，不带upgrade-deps。

接下来原Owner只离线安装固定20 wheel（--no-index、--no-deps、--require-hashes），pip check，最后stdlib inspect_minilm_install.py读取21个distribution版本，其中第21个为此次实际bootstrap pip。实际venv解释器副本全SHA还须等于原7477160B解释器。仍不import NumPy/ORT/tokenizers，不执行forward。全部原Owner关闭、源/ABI/bootstrap/26下载/venv inventory收尾必须成立。

科学资格另用 NUMERIC_BINDING.actual.json：真实Python/site/catalog/所有已加载module与ELF、当前CPU及七模型文件均须独立观察。成功bootstrap、安装或pip check均不代替该数值epoch，也不代替原8纯Rust、4ORT、1真实Cell资格。

"""Fixed saved J-priority endpoint; no new candidate or target permission."""
from pathlib import Path

PROFILE = 'ndu.shared-W.trial-literal-extract.v1r2'
KEY = 'ndu-shared-W-gap-literal-jpriority-29c21622-v1r2-first'
REMOTE = Path('/home/qian-qi/HeptaRuntimeTasks/ndu-shared-W-gap-literal-29c21622-v1r2')
OUTPUT = REMOTE / 'first_extract_v1'
READER_SOURCE = '7814e2c5df3098640f800a9348801d100315fff84a9b1fb440bddd355b6d0c57'
TRIAL_SOURCE = 'c5553365f1729a9258c71330e3a0d35027c75d36849156cb47e02e81aa89d076'
POINT_SOURCE = '58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353'
KERNEL_SOURCE = 'f3148b9cc90bdf1369cf4383bfbe1637d0dd7cea56e53c495b7b59420562e773'
INPUT_PIN = {'bytes': 12310, 'sha256': 'a5b6b6ffb38df87139c1b621ffda81fcca65a7f4e769fd2d0c1bf9e81e48f939'}
BASELINE_LITERAL_PIN = {'bytes': 12530, 'sha256': 'b3c8001c7a548eb4360294384cc88f3747ab8ad943b3c10965cd6facd71d86a0'}
BASELINE_MAPPING_PIN = {'bytes': 115667, 'sha256': '805539d675220dbf7088a782cecfa2c12aa33791ac04d54a02b305b14505e466'}
PROJECT_RESULT_PIN = {'bytes': 19195, 'sha256': '8b689c5e92b2f0815432e1d53b4044382820de75747bc4db8b609390677c87cc'}
TRIAL_RESULT_PIN = {'bytes': 8548, 'sha256': 'ce9fe5f49eff5f92d87be2e555a31d187211069e633f6fc15c9dc7f004f60fc6'}
POINT_RESULT_PIN = {'bytes': 1544440, 'sha256': 'db0dd625833a5d9cd8f781a2875e8a817a606679c6eb80d409ed299fb6a77be3'}
MAPPING_CAP = 1 << 20
LITERAL_CAP = 4 << 20

"""Fixed saved-only qualification; none of these constants is an actual result."""
PROFILE = 'ndu.full94.saved-cache-qualification.v1r1'
ROOT = '/home/qian-qi/HeptaRuntimeTasks/ndu-full94-cache-qualification-29c21622-v1r1'
PYTHON = '/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v4/shared_environment_v1/venv/bin/python'
ORIGIN_ROOT = '/home/qian-qi/HeptaRuntimeTasks/ndu-full94-text-law-29c21622-v1/first_full94_once_v1'
ORIGIN_JOB = '1a2be577d33-49c7-c7f3'
ORIGIN_KEY = 'ndu-full94-text-law-two-endpoints-29c21622-v1'
ORIGIN_SOURCE = 'd4e3d6aec925c06d20ffb16efb9f56a762e7d1f49f0f086f31e5dc14420e3c19'
CACHE_SOURCE = '0e249b93265bfbdf8b6ad4b4d9d9086aee8c4be29052b8a3cb408507ebf52cd7'
PARENT_SOURCE = '0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f'
LANE = 'before_r0_n00_generate'
LANE_ROOT = ORIGIN_ROOT + '/run/node_lanes/' + LANE
PREPARE_KEY = 'ndu-full94-cache-qualification-29c21622-v1r1-prepare'
QUALIFY_KEY = 'ndu-full94-cache-qualification-29c21622-v1r1-fixed'
PREPARE_LIMITS = (120, 30, 150, 180, 90, 120, 512 << 20)
QUALIFY_LIMITS = (240, 60, 300, 360, 210, 240, 1 << 30)
FILE_CAP = 16 << 20
INDEX_CAP = 8 << 20
SCAN_ENTRIES = 128
SCAN_ENTRY_BYTES = 8 << 20
SELECTED_ENTRIES = 3
CORPUS_FILES = 512
CORPUS_COMPRESSED = 8 << 20
CORPUS_RAW = 32 << 20
CORPUS_DENSE_ITEMS = 256
OUTPUT_FILES = 4096
OUTPUT_BYTES = 128 << 20
FREE_DISK = 512 << 20
CATEGORIES = ('dense', 'bytes', 'array')
PERFORMANCE_ORDER = ('original', 'cold', 'warm', 'original', 'cold', 'warm')
FAULT_ORDER = ('compressed_flip', 'zlib_eof', 'entry_flip', 'midpass_change', 'deadline')
READBACK_CALLS = 16
# Two original + four cached performance passes; five (warm,reject) pairs.
NO_SCIENCE = {'model_calls': 0, 'modal_codec_calls': 0, 'native_calls': 0,
              'target_loader_calls': 0, 'Encoder_calls': 0, 'Store_capture_calls': 0}

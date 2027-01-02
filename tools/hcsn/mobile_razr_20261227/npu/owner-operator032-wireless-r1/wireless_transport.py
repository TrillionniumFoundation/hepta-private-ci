"""Fixed wireless transport; device identity is checked inside every shell call.

This module launches nothing. Existing operators retain their lock, latch,
timeout, original-owner and no-retry behavior.
"""
from contextlib import contextmanager
from pathlib import Path
import hashlib, os, shlex, stat

ADB = '/usr/bin/adb'
SERIAL = 'ZY22LS7WZT'
BOOT = 'bb5a93d4-42c9-4b5c-98fa-b56646967ade'
ENDPOINT = '192.168.0.3:45001'
TRANSPORT = {'schema': 'hepta.fixed-wireless-transport.v1', 'adb': ADB,
             'endpoint': ENDPOINT, 'hardware_serial': SERIAL, 'phone_boot': BOOT}
TEST = 'org.trillionnium.hepta.npuqualification'
TEST_APK = {
    'path': '/home/qq/hepta-razr-d1b5e200-npu-groups-r1/instrumentation-sign-r3/hepta-npu-qualification-r3.apk',
    'bytes': 541276,
    'sha256': '430a807ad913436c714d6af52b8a59f10882df5258074cc4577f6181e895d1f1'}
GUARD_PREFIX = ('[ "$(getprop ro.serialno)" = ' + shlex.quote(SERIAL) + ' ] || exit 97; '
                '[ "$(cat /proc/sys/kernel/random/boot_id)" = ' + shlex.quote(BOOT)
                + ' ] || exit 98; exec ')

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def validate_transport(cfg):
    require(cfg.get('adb') == ADB and cfg.get('serial') == SERIAL
            and cfg.get('phone_boot') == BOOT and cfg.get('transport') == TRANSPORT,
            'exact wireless endpoint and separate original hardware/boot required')

def guarded_shell(cfg, args):
    validate_transport(cfg)
    require(type(args) is list and args and all(type(x) is str and '\0' not in x for x in args),
            'explicit original command arguments required')
    return [ADB, '-s', ENDPOINT, 'shell', '-T', GUARD_PREFIX + shlex.join(args)]

def install_command(apk):
    require(apk == TEST_APK, 'only the unchanged signed test-v3 APK may be installed')
    return ['cmd', 'package', 'install', '-t', '-r', '--user', '0', '--pkg', TEST,
            '-S', str(TEST_APK['bytes']), '-']

@contextmanager
def verified_apk_input(apk):
    """Keep the checked regular APK descriptor as the install subprocess stdin."""
    install_command(apk)
    path = Path(apk['path'])
    before = path.lstat()
    require(path.is_absolute() and path.resolve() == path and stat.S_ISREG(before.st_mode)
            and before.st_nlink == 1 and before.st_size == apk['bytes'],
            'exact regular signed test APK required')
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        opened = os.fstat(stream.fileno())
        fields = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
        require(all(getattr(before, k) == getattr(opened, k) for k in fields),
                'signed APK changed while opening')
        data = stream.read(apk['bytes'] + 1)
        after = os.fstat(stream.fileno())
        current = path.lstat()
        require(len(data) == apk['bytes'] and hashlib.sha256(data).hexdigest() == apk['sha256']
                and all(getattr(before, k) == getattr(after, k) == getattr(current, k)
                        for k in fields), 'signed APK bytes or descriptor changed')
        stream.seek(0)
        yield stream

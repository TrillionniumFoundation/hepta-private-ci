"""Linux only. Never call explicit unlock. Every holder closes its own descriptor."""
from contextlib import contextmanager
import fcntl
from multiprocessing import reduction
import os
from pathlib import Path

from ...durable import Refused
from ..engine import CTX


class Busy(Refused):
    pass


def receive_fd(duplicate):
    return duplicate.detach()


class Owner:
    def __init__(self, root):
        self.fd = os.open(Path(root), os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            self.close()
            raise Busy("prior publisher or worker still owns this stream") from error
        except BaseException:
            self.close()
            raise

    def __reduce__(self):
        # During multiprocessing spawn this passes an fd for the very same open file description.
        return receive_fd, (reduction.DupFd(self.fd),)

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None


@contextmanager
def owner(root):
    handle = Owner(root)
    try:
        yield handle
    finally:
        handle.close()


def blocked(root):
    try:
        with owner(root):
            return False
    except Busy:
        return True


def probe(root, pipe):
    pipe.send_bytes(bytes([blocked(root)]))
    pipe.close()


def independent(root):
    rx, tx = CTX.Pipe(duplex=False)
    job = CTX.Process(target=probe, args=(root, tx))
    job.start()
    tx.close()
    answer = rx.recv_bytes()
    rx.close()
    job.join()
    assert job.exitcode == 0
    job.close()
    return answer == b"\x01"


def transfer(root, link, pid):
    with owner(root) as lease:
        reduction.send_handle(link, lease.fd, pid)
        assert link.recv_bytes() == b"K"
    link.close()


def peer(link, gate):
    fd = reduction.recv_handle(link)
    link.send_bytes(b"K")
    link.close()
    gate.wait()
    os.close(fd)


def publisher_exit(root):
    # Independent helper parents allow the test to join both participants after the publisher exits.
    left, right = CTX.Pipe(duplex=True)
    gate = CTX.Event()
    holder = CTX.Process(target=peer, args=(left, gate))
    holder.start()
    left.close()
    publisher = CTX.Process(target=transfer, args=(root, right, holder.pid))
    publisher.start()
    right.close()
    try:
        publisher.join()
        assert publisher.exitcode == 0 and holder.is_alive()
        denied = blocked(root) and independent(root)
        assert denied and holder.is_alive()
    finally:
        gate.set()
        holder.join()
        publisher.close()
        holder.close()
    released = not blocked(root)
    assert released
    return dict(publisher_exited=True, denied=denied, available_after_exit=released)

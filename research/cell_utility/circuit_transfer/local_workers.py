"""Test harness for local public simulations. Each index gets one input partition."""
from contextlib import contextmanager
import multiprocessing

from laplace import PAIRS
from tree_trial import recv
from teachers import require


def endpoint(participant, i, control, pipes, inputs, samples):
    try:
        control.send(("ready", i))
        while True:
            cmd = control.recv()
            if cmd is None:
                return
            label, spec = cmd
            require(i in spec[1], "inactive")
            observation = participant(i, inputs[label], samples[label.split("_")[0]], pipes, spec)
            control.send((spec[0], observation))
    except BaseException as exc:
        control.send(("error", type(exc).__name__, str(exc)))
        raise
    finally:
        control.close()
        for p in pipes.values():
            p.close()


@contextmanager
def hosts(participant, inputs, samples):
    ctx = multiprocessing.get_context("spawn")
    links = {i: {} for i in inputs}
    clients, jobs = {}, []
    for a, b in PAIRS:
        links[a][b], links[b][a] = ctx.Pipe()
    try:
        for i in inputs:
            clients[i], channel = ctx.Pipe()
            p = ctx.Process(target=endpoint, args=(participant, i, channel, links[i], inputs[i], samples[i]))
            p.start()
            channel.close()
            jobs.append(p)
        for i, c in clients.items():
            require(recv(c) == ("ready", i), "worker init")
        yield clients
    finally:
        for c in clients.values():
            try:
                c.send(None)
            except OSError:
                pass
            c.close()
        for pipes in links.values():
            for conn in pipes.values():
                conn.close()
        for p in jobs:
            p.join(10)
            if p.is_alive():
                p.terminate()
                p.join()
        require(all(p.exitcode == 0 for p in jobs), "worker stopped")

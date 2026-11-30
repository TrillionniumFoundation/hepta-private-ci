"""Bit-level communication of a physical first-spike distribution and its reaction time."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import numpy as np
from race import Race


HEADER = struct.Struct('>4sBBBBHH')
CLOCKS = (.05, .10)
WIDTHS = (4, 6, 8, 12)
METHODS = ('wall', 'log_distance')


def as_coordinate(race, wall, method):
    if method == 'wall':
        return (wall / race.V - .25) / .75
    z = race.cell.z(race.V / wall - 1)
    upper = np.log(race.cell.z(3.))
    lower = np.log(.01)
    return (np.log(z) - lower) / (upper - lower)


def from_coordinate(race, coordinate, method):
    if method == 'wall':
        return race.V * (.25 + .75 * coordinate)
    lo = np.log(.01)
    hi = np.log(race.cell.z(3.))
    distance = np.exp(lo + (hi - lo) * coordinate)
    # Roundoff at the last registered physical knot can be one ULP.
    x = race.inverse_z(np.minimum(distance, race.cell.z(3.)))
    return race.V / (1 + x)


def write_wire(race, wall, method, bits, path):
    coord = as_coordinate(race, wall, method)
    clip_count = int(np.sum((coord < 0) | (coord > 1)))
    codes = np.rint(np.clip(coord, 0, 1) * (2 ** bits - 1)).astype('u2')
    shifts = np.arange(bits - 1, -1, -1)
    packed = np.packbits(((codes.ravel()[:, None] >> shifts) & 1).astype('u1').ravel())
    groups, clocks, classes = wall.shape
    path.write_bytes(HEADER.pack(b'HBW1', bits, METHODS.index(method), clocks, classes, groups, 0)
                     + packed.tobytes())
    return clip_count


def cold_decode(table, wire, output):
    race = Race(json.loads(table.read_bytes()), 256)
    packet = wire.read_bytes()
    signature, bits, scheme, clocks, classes, groups, reserved = HEADER.unpack(packet[:HEADER.size])
    if signature != b'HBW1' or bits not in WIDTHS or reserved or scheme >= len(METHODS):
        raise ValueError('unrecognized boundary message')
    length = clocks * classes * groups * bits
    payload = np.frombuffer(packet[HEADER.size:], dtype='u1')
    if len(payload) != (length + 7) // 8:
        raise ValueError('incorrect physical payload length')
    binary = np.unpackbits(payload)
    if np.any(binary[length:]):
        raise ValueError('nonzero tail padding')
    integer = binary[:length].reshape(-1, bits) @ (1 << np.arange(bits - 1, -1, -1))
    coordinates = integer.reshape(groups, clocks, classes) / (2 ** bits - 1)
    wall = from_coordinate(race, coordinates, METHODS[scheme])
    probabilities = np.empty_like(wall)
    delay = np.empty((groups, clocks))
    for g in range(groups):
        for j in range(clocks):
            z = race.cell.z(race.V / wall[g, j] - 1)
            zero = z <= 0
            if np.any(zero):
                probabilities[g, j] = zero / zero.sum()
                delay[g, j] = 0.
            else:
                probabilities[g, j], _, delay[g, j], _ = race.rates(-2 * np.log(z))
    np.savez_compressed(output, wall=wall, probability=probabilities, mean_time=delay)


def evaluate(args):
    race = Race(json.loads(args.table.read_bytes()), 256)
    out = args.target
    out.mkdir(exist_ok=True, parents=True)
    rows = []
    # Density supremum for epsilon=-log U is t f_U(t) with a=1.
    peak_t = 2 / (1 + np.sqrt(5.))
    max_density = np.exp(-.5 * (1 - peak_t)**2 / peak_t) / np.sqrt(2*np.pi*peak_t)
    for seed in (38071, 38113, 38287):
        with np.load(args.source / f'{seed}.walls.npz') as saved:
            wall, bank = saved['wall'], saved['calibration_probability']
        with np.load(args.source / f'{seed}.predictions.npz') as held:
            p0, labels = held['probability_table'], held['labels']
        equality = (p0[:,None,:] == bank[None,:,:]).all(axis=2)
        assert equality.any(axis=1).all()
        ids = equality.argmax(axis=1)
        for i in range(len(bank)):
            twins = np.flatnonzero((bank == bank[i]).all(1))
            assert np.max(abs(wall[twins] - wall[i])) < 1e-10
        z0 = race.cell.z(race.V / wall - 1)
        orig = -np.log(p0[np.arange(len(labels)),labels]).mean()
        for method in METHODS:
            for bits in WIDTHS:
                name = f'{seed}-{method}-{bits}'
                wire = out / (name+'.bin')
                pred = out / (name+'.npz')
                clipped = write_wire(race, wall, method, bits, wire)
                command = [sys.executable, str(Path(__file__).resolve()), 'decode',
                           str(args.table.resolve()), str(wire.resolve()), str(pred.resolve())]
                subprocess.run(command,check=True,cwd=out)
                with np.load(pred) as r:
                    probs, dm, qwall = r['probability'], r['mean_time'], r['wall']
                z = race.cell.z(race.V / qwall - 1)
                du = -2 * np.log(z/z0)
                tv = .5*abs(probs-bank[:,None,:]).sum(2)
                kl = np.sum(bank[:,None,:]*(np.log(bank[:,None,:])-np.log(probs)),axis=2)
                bound = np.minimum(1.,len(bank[0])*max_density*np.ptp(du,axis=2))
                rel = dm / np.array(CLOCKS)
                low,hi = np.exp(-du.max(2)),np.exp(-du.min(2))
                assert (tv <= bound+2e-9).all() and (rel >= low-2e-8).all() and (rel <= hi+2e-8).all()
                assert abs(probs.sum(axis=2)-1).max()<1e-9
                for j,clock in enumerate(CLOCKS):
                    q = probs[ids,j];ties=np.isclose(q,q.max(1,keepdims=True),rtol=0,atol=3e-11)
                    nll = float(-np.log(q[np.arange(len(labels)),labels]).mean())
                    acct = (ties.argmax(1)==labels).mean()
                    rows.append(dict(seed=seed,method=method,bits=bits,clock=clock,rows=len(bank),classes=wall.shape[-1],
                        clipped_values_in_packet=clipped,packet_bytes=wire.stat().st_size,header_bytes=HEADER.size,
                        packet_sha256=hashlib.sha256(wire.read_bytes()).hexdigest(),max_TV=tv[:,j].max(),
                        max_KL_nats=kl[:,j].max(),max_abs_relative_mean_latency_error=abs(rel[:,j]-1).max(),
                        max_coupling_TV_bound=bound[:,j].max(),NLL=nll,delta_NLL=nll-orig,accuracy=acct,
                        baseline_accuracy=(p0.argmax(1)==labels).mean()))
    record=dict(noise_density_supremum=max_density,rows=rows)
    (out/'summary.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__ == '__main__':
    cli=argparse.ArgumentParser();sub=cli.add_subparsers(dest='mode',required=True)
    d=sub.add_parser('decode')
    for field in ('table','wire','prediction'):d.add_argument(field,type=Path)
    e=sub.add_parser('evaluate')
    for field in ('table','source','target'):e.add_argument(field,type=Path)
    a=cli.parse_args()
    if a.mode=='decode':cold_decode(a.table,a.wire,a.prediction)
    else:evaluate(a)

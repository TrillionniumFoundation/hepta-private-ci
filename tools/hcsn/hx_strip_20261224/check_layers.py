"""Recreate a small full-network write from scratch and reject invalid observations."""

from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import torch

from all_layers import write_network, observe
from contract_package import build_chart
from hepta_flow import HeptaContinuousSpiking
from minimal_layers import reduce_packet, write_minimal
from scalar_transport import encode, decode


def reject(action, why):
    try:
        action()
    except ValueError as e:
        assert why in str(e), e
    else:
        raise AssertionError(why)


@torch.no_grad()
def check():
    torch.set_num_threads(1)
    torch.manual_seed(99)
    x = torch.randn(67, 8, 3, dtype=torch.double) * 0.5
    test = torch.randn(29, 8, 3, dtype=torch.double) * 0.7
    net = HeptaContinuousSpiking(3, 4, 5, 3, dtype=torch.double)
    net.contract_logit.normal_(std=0.4)
    info = observe(net, x)
    count = sum(v.numel() for v in net.parameters())
    full, stats = write_network(x, info)
    assert [rec["columns"] for rec in stats] == [4, 6, 6, 41]
    torch.testing.assert_close(full(test), net(test), atol=1e-8, rtol=0.0)
    for pivot in [False, True]:
        packet = reduce_packet(info, x, net, pivot)
        assert packet.sizes() == (count * 8, 57 if pivot else 0)
        restored, stats = write_minimal(x, packet)
        assert [rec["columns"] for rec in stats] == [4, 6, 6, 41]
        torch.testing.assert_close(net(test), restored(test), atol=1e-6, rtol=0.0)
        assert (
            max(
                float((a - b).abs().max())
                for a, b in zip(net.parameters(), restored.parameters(), strict=True)
            )
            < 1e-6
        )
    reject(
        lambda: write_network(
            x[:33], info._replace(first=info.first[:, :33], scores=info.scores[:33])
        ),
        "insufficient",
    )
    reject(
        lambda: write_network(x, info._replace(calibration=info.calibration + 1)),
        "invalid boundary",
    )
    reject(lambda: write_network(x, info._replace(first=info.first + 1)), "unreachable")
    reject(lambda: write_network(x * 0, info), "rank deficient")
    reject(
        lambda: write_minimal(x, packet._replace(rows=(packet.rows[0] * 0, *packet.rows[1:]))),
        "index",
    )
    reject(
        lambda: write_minimal(x, packet._replace(first=(packet.first[0][:-1], *packet.first[1:]))),
        "shape",
    )
    code = encode(packet)
    assert code.bytes() == count * 2 + 57 + 20
    fixed, _ = decode(x, code)
    err = float((fixed(test) - net(test)).abs().max())
    print("coded error", err, "parameters", count)
    assert err < 0.05
    reject(
        lambda: decode(x, code._replace(scales=(code.scales[0] * 0, *code.scales[1:]))),
        "invalid int16",
    )
    reject(lambda: decode(x, code._replace(rows=(code.rows[0] * 0, *code.rows[1:]))), "coordinates")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "chart_device.py"
        p.write_text(build_chart())
        assert (
            sha256(p.read_bytes()).hexdigest()
            == "b83dbe1265c2ad41a7f5ec05fe4458e45e331c0f48f2c366c55f2c52a4a48115"
        )
        sys.path.insert(0, tmp)
        check()

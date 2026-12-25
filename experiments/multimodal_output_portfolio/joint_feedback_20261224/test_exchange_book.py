"""A short stream never asks for future observations. Reprice every paid prefix."""
from pathlib import Path
import sys
import numpy as np
import torch
from circulate import circulate
from debit import UNIT, debit
from exchange import ARMS, Program
from exchange_book import Book, stream
from filtered_data import DATES, PHYS
from native_circulate import bind as rx
from native_debit import bind as spend
from resource_opt import require
from syntax_data import prepare, BODIES
from syntax_law import factors
from test_filtered import fixture


@torch.no_grad()
def test(pay, move):
    torch.set_num_threads(1)
    data, _, _, design, _ = fixture()
    x, stats = data["x"], prepare(data)
    total = np.zeros(3, np.int64)
    for body in BODIES:
        model = Program(body, 6103, stats, design)
        model.feedback.weight.normal_(std=.25)
        model.calendar.normal_(std=.7)
        model.terminal.normal_(std=.6)
        for arm in ARMS:
            orders, logits, offers, initial = model(torch.from_numpy(x), arm, True)
            content = factors(logits.numpy(), data["colors"])
            actual = initial.numpy().copy()
            for t, cut in enumerate(DATES):
                position = [0]
                def get(a, b):
                    require(a == position[0] and b <= cut, "unpaid prefix")
                    position[0] = b
                    return x[:, a:b]
                book = Book(model, arm, len(x), pay, move)
                records = list(stream(book, get, t+1))
                require(position[0] == cut and len(records) == t+1, "end")
                for j, record in enumerate(records):
                    require(np.array_equal(record["ledger"][:, :j+1, :4], orders[:, :j+1].numpy()*UNIT)
                            and (record["ledger"][:, j+1:] == -1).all(), "trades")
                    require(np.isnan(record["q"][:, j+1:]).all() and
                            abs(content[:, :j+1]-record["q"][:, :j+1]).max() < 1.e-12, "forecasts")
                for k, (a, b) in enumerate(PHYS, 1):
                    actual[:, a:b] += (orders[:, t, k:k+1]*(offers[:, t, a:b]-initial[:, a:b])).numpy()
                require(abs(actual-records[-1]["draft"]).max() < 1.e-12, "paid content")
                total += (book.calls, book.moves, book.nonzero)
    require(total[2] > 0 and total[0] == len(x)*9*10*4 and total[1] == len(x)*3*9*12, "calls")
    print("debits, receivers, nonzero", total)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        test(debit, circulate)
    else:
        test(spend(Path(sys.argv[1])), rx(Path(sys.argv[2])))

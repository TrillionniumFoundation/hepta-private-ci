"""Training-only voting comparison and a gated replication."""
from . import exchange_study, g6

if __name__ == "__main__":
    exchange_study.main(6, g6, ("g5.py", "g6.py", "study6.py"))

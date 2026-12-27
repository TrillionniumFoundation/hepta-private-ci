"""Training-only label margin comparison and a gated replication."""
from . import exchange_study, g5

if __name__ == "__main__":
    exchange_study.main(5, g5, ("g5.py", "study5.py"))

"""Fresh OS processes for the fixed joint-transaction crash and race windows."""
import argparse
import os
from pathlib import Path

from durable_state_v1.budget_types import BudgetError
from .joint_owner import JointOwner
from .qualification_helpers import (
    FINAL, bindings, completions, initial_frontiers, receipt, requests, wait_file, write)


class MidCommitExit(JointOwner):
    def _write_completion(self, db, item, completed, payload_digest, emission_digest):
        super()._write_completion(db, item, completed, payload_digest, emission_digest)
        self.written = getattr(self, 'written', 0)+1
        if self.written == 1:
            write(self.barrier/'READY.json', dict(pid=os.getpid(), uncommitted_members_written=1))
            wait_file(self.barrier/'GO', 5)
            os._exit(67)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', required=True,
        choices=('after_admit', 'mid_commit', 'after_commit', 'resume', 'race'))
    parser.add_argument('--db', required=True)
    parser.add_argument('--directory', required=True)
    parser.add_argument('--worker', default='0')
    args = parser.parse_args()
    directory = Path(args.directory)
    if args.mode == 'resume':
        owner = JointOwner(args.db)
        saved = owner.restore_portfolio('case', bindings())
        assert tuple(row['payload'] for row in saved) == FINAL
        assert all(row['frontier'].epoch == 1 for row in saved)
        output = owner.read_committed('case', 'model:crash', bindings()[1][1])
        assert output['emission'] == b'out!'
        write(directory/'RESUME.json', dict(passed=True, pid=os.getpid(), receipt=receipt(owner),
                    model_calls=0, manual_snapshot_restore_reads=0,
                    post_restore_summary_reads_database_snapshots=True))
        return 0
    if args.mode == 'race':
        owner = JointOwner(args.db)
        frontiers = initial_frontiers()
        write(directory/('READY-'+args.worker+'.json'), dict(pid=os.getpid()))
        wait_file(directory/'GO', 5)
        try:
            tickets = owner.admit_batch('race:'+args.worker, requests(frontiers, args.worker))
        except BudgetError as error:
            write(directory/('RESULT-'+args.worker+'.json'), dict(won=False, simulated_steps=0,
                    pid=os.getpid(), rejection=str(error), model_calls=0))
            return 0
        owner.complete_batch('race:'+args.worker, completions(tickets))
        write(directory/('RESULT-'+args.worker+'.json'), dict(won=True, simulated_steps=1,
                pid=os.getpid(), model_calls=0))
        return 0
    owner = MidCommitExit(args.db) if args.mode == 'mid_commit' else JointOwner(args.db)
    owner.barrier = directory
    tickets = owner.admit_batch('crash', requests(initial_frontiers(), 'crash'))
    if args.mode == 'after_admit':
        os._exit(65)
    write(directory/'EXECUTED.json', dict(simulated_steps=1, model_calls=0, pid=os.getpid()))
    owner.complete_batch('crash', completions(tickets))
    if args.mode == 'after_commit':
        os._exit(69)
    raise AssertionError('declared crash window was not reached')


if __name__ == '__main__':
    raise SystemExit(main())

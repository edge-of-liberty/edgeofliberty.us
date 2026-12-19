"""Phone-sized status for the two normal entry points. No vendor data."""
import os
from pathlib import Path

def count(kind, number):
    if os.getenv('EOL_COUNTS'):
        with Path(os.environ['EOL_COUNTS']).open('a') as f:
            print(kind, int(number), file=f)

def take_counts():
    if not os.getenv('EOL_COUNTS'):return 'checked'
    path=Path(os.environ['EOL_COUNTS'])
    if not path.exists():return 'checked'
    counts=dict(line.split() for line in path.read_text().splitlines())
    path.unlink()
    return f"{counts.get('mail',0)} imported, {counts.get('online',0)} approvals applied"

class Summary:
    def __init__(self):
        self.stages=dict.fromkeys(['Orders','Backend','Pages EOL','Pages CHH','Sheets','Snapshot','Notifications'],'not run')
        self.active='Orders'
    def start(self,name):
        self.active=name
        self.stages[name]='running'
    def finish(self,overall):
        if overall!='SUCCESS' and self.stages[self.active] in ('running','not run'):
            self.stages[self.active]=overall
        print('\n'+' | '.join(f'{k}: {v}' for k,v in self.stages.items()))
        print('Overall '+overall)

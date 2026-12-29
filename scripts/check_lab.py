"""Verify structure, randomization and timing summary of the published SSH run.
Usage: python scripts/check_lab.py [alternate.json]
"""
import json
import random
import sys
from statistics import median
from pathlib import Path


def verify(path,reference):
    data=json.loads(path.read_text(encoding='utf8'))
    rng=random.Random(data['seed'])
    rows=data['rows']
    assert data['blocks']==24 and len(rows)==96 and data['hold_ms']==80
    for block in range(data['blocks']+1):
        labels=['shared-control','split-control','shared-hold','split-hold']
        rng.shuffle(labels)
        if block==0: continue
        for order,mode in enumerate(labels):
            row=rows[4*(block-1)+order]
            assert (row['block'],row['order'],row['mode'])==(block,order,mode)
            assert 0<=row['send_us']<=row['receive_us'] and row['gate_us']>=0
    summary={}
    for mode in sorted(labels):
        group=[r for r in rows if r['mode']==mode]
        summary[mode]={k:median(r[k] for r in group) for k in ('send_us','receive_us','gate_us')}
        summary[mode]['early']=sum(r['received_before_release'] for r in group)
    assert summary==data['summary']
    if reference:
        assert summary['shared-hold']['early']==0 and summary['split-hold']['early']==24
        assert summary['shared-hold']['receive_us']==80845.5 and summary['split-hold']['receive_us']==161.5
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    if not __debug__:raise SystemExit("Run without -O")
    ref=Path(__file__).resolve().parents[1]/'results'/'ssh-run.json'
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else ref,len(sys.argv)==1)

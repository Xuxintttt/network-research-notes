"""Audit exact timing identities, order balance and per-block contrasts. No network use."""
from collections import Counter
from pathlib import Path
import csv
import itertools
import json
import random
import statistics as stats
import sys

ROOT=Path(__file__).resolve().parent
which='repeat' if '--repeat' in sys.argv else 'loopback'
source=ROOT/which


def read(name):
    with (source/name).open(encoding='utf-8-sig',newline='') as f:
        return [{k:v if k in ('mode','family') else int(v) for k,v in r.items()} for r in csv.DictReader(f)]


def summary(ns):
    return {name:round(func(ns)/10**6,8) for name,func in
            [('min_ms',min),('median_ms',stats.median),('mean_ms',stats.mean),('max_ms',max)]}


def main():
    meta=json.loads((source/'design.json').read_text())
    rows=read('timings.csv')
    info=read('rounds.csv')
    blocks=meta['blocks']
    assert blocks==12 and len(info)==blocks and len(rows)==18*blocks
    rng=random.Random(meta['seed'])
    modes=['shared','separate','cold']
    per=[]
    for i,r in enumerate(info,1):
        assert r['block']==i and r['bulk_bytes']==r['sent']==meta['bytes_per_block']
        assert r['first_ns']>0 and r['last_ns']>r['first_ns']
        sub=[x for x in rows if x['block']==i]
        assert len(sub)==18
        order=list(itertools.permutations(modes))
        rng.shuffle(order)
        assert [x['mode'] for x in sub]==[m for t in order for m in t]
        for j,x in enumerate(sub):
            assert (x['triplet'],x['position'])==(1+j//3,1+j%3)
            assert x['due_ns']==meta['schedule_ns'][j] and x['late_ns']==x['start_ns']-x['due_ns']
            assert x['total_ns']==x['finish_ns']-x['start_ns']==x['setup_ns']+x['open_ns']+x['exchange_ns']
            assert x['fully_loaded']==int(r['first_ns']<=x['start_ns'] and r['last_ns']>=x['finish_ns'])==1
        means={mode:stats.mean(x['total_ns'] for x in sub if x['mode']==mode) for mode in modes}
        per.append(dict(block=i,cold_minus_separate=(means['cold']-means['separate']),
                        shared_minus_separate=(means['shared']-means['separate'])))
    results=dict(records=len(rows),blocks=blocks,fully_loaded=sum(x['fully_loaded'] for x in rows),
                 bytes=sum(r['sent'] for r in info),family=sorted({r['family'] for r in info}),
                 schedule_lateness=summary([x['late_ns'] for x in rows]))
    for m in modes:
        results[m]={field:summary([x[field] for x in rows if x['mode']==m])
                    for field in ('total_ns','setup_ns','open_ns','exchange_ns')}
    for field in ('cold_minus_separate','shared_minus_separate'):
        values=[r[field] for r in per]
        results[field]=dict(**summary(values),positive_blocks=sum(v>0 for v in values),
                            all_block_means_ms=[round(v/1e6,8) for v in values])
    payload=json.dumps(results,indent=2,sort_keys=True)+'\n'
    file=ROOT/('timing-summary.json' if which=='loopback' else 'repeat-summary.json')
    if '--write' in sys.argv:file.write_text(payload,encoding='utf8',newline='\n')
    assert file.read_text(encoding='utf8')==payload
    print('validated',blocks,'blocks',len(rows),'measurements')
    for k in modes:print(k,results[k]['total_ns'])
    for k in ('cold_minus_separate','shared_minus_separate','schedule_lateness'):print(k,results[k])
    print('cold setup:',results['cold']['setup_ns'])


if __name__=='__main__':
    if not __debug__:raise SystemExit("Do not disable assertions")
    main()

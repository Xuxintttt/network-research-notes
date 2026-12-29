"""Recompute units and check the raw pool census. Stdlib only."""
import json,csv,random,statistics as st,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def main():
    src=ROOT/'resources'
    d=json.loads((src/'design.json').read_text(encoding='utf8'))
    with (src/'measured.csv').open(encoding='utf8',newline='') as f:
        records=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    assert len(records)==len(d['sizes'])*d['repetitions']
    rng=random.Random(d['seed'])
    for j in range(1,d['repetitions']+1):
        order=list(d['sizes'])
        rng.shuffle(order)
        g=[x for x in records if x['rep']==j]
        assert [x['m'] for x in g]==order
        assert [x['position'] for x in g]==list(range(1,len(order)+1))
    for r in records:
        assert r['idle_ns']>=d['seconds']*1e9*.99
        assert r['serial_setup_ns']>=0 and r['idle_cpu_ns']>=0
        r.update(setup_ms=r['serial_setup_ns']/1e6,init_cpu_ms=r['setup_cpu_ns']/1e6,
                 private_KiB=r['private_bytes_delta']/1024,
                 idle_cpu_ms_s=r['idle_cpu_ns']/r['idle_ns']*1000)
    names=('setup_ms','init_cpu_ms','private_KiB','handles_delta','threads_delta','idle_cpu_ms_s')
    per={}
    for m in d['sizes']:
        g=[x for x in records if x['m']==m]
        per[m]={k:st.median(x[k] for x in g) for k in names}
        print(m,' '.join(f'{k}={v:.5g}' for k,v in per[m].items()))
    diff={}
    for k in names:
        values=[]
        for j in range(1,d['repetitions']+1):
            group={r['m']:r[k] for r in records if r['rep']==j}
            values.append(group[9]-group[8])
        diff[k]=dict(all=values,median=st.median(values),mean=st.mean(values))
    report=dict(medians=per,paired_9_minus_8=diff,
                idle_cpu_zero=sum(x['idle_cpu_ns']==0 for x in records),
                reset_messages=sum(x['reset_messages'] for x in records),
                stderr_lines=sum(x['stderr_lines'] for x in records))
    print('paired',diff,'cpu_zero',report['idle_cpu_zero'],'diagnostics',report['reset_messages'],report['stderr_lines'])
    s=json.dumps(report,sort_keys=True,indent=2)+'\n'
    p=ROOT/'resources-summary.json'
    if '--write' in sys.argv:p.write_text(s,encoding='utf8',newline='\n')
    assert p.read_text(encoding='utf8')==s


if __name__=='__main__':
    if not __debug__:raise SystemExit('Do not disable assertions')
    main()

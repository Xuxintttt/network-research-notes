"""Separate resource census for local prewarmed pools. Measures self only.
Python 3.12, Paramiko and psutil. Never read other processes or open a remote connection.
"""
import argparse
import csv
import gc
import json
import platform
import random
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

import psutil
import paramiko
from bench import Link,probe,require

SIZES=(0,1,2,3,4,8,9)
REPS=5
SEED=907250
SPAN=2.5


def dispose(links):
    for s in links:
        for t in (s.client,s.server):
            t.join(2)
            require(not t.is_alive(),'transport teardown did not finish')


def snapshot(proc):
    mem=proc.memory_info()
    count=proc.num_handles() if hasattr(proc,'num_handles') else proc.num_fds()
    return (getattr(mem,'private',mem.rss),count,proc.num_threads())


def census(m):
    require(m in SIZES,'pool size')
    proc=psutil.Process()
    key=paramiko.RSAKey.generate(2048)
    with ExitStack() as tmp:
        s=Link(tmp,key)
        probe('separate',{'separate':s},key)
    dispose([s])
    del s
    snapshot(proc)
    gc.collect()
    time.sleep(.12)
    before=snapshot(proc)
    with ExitStack() as stack:
        start=time.perf_counter_ns()
        cpu=time.process_time_ns()
        links=[]
        for _ in range(m):
            links.append(Link(stack,key))
            probe('separate',{'separate':links[-1]},key)
        setup_cpu=time.process_time_ns()-cpu
        setup_wall=time.perf_counter_ns()-start
        gc.collect()
        time.sleep(.15)
        initial=snapshot(proc)
        t0=time.perf_counter_ns()
        c0=time.process_time_ns()
        time.sleep(SPAN)
        idle_cpu=time.process_time_ns()-c0
        idle_wall=time.perf_counter_ns()-t0
        final=snapshot(proc)
        require(all(s.client.is_active() and s.server.is_active() for s in links),'connection dropped')
    dispose(links)
    return dict(m=m,serial_setup_ns=setup_wall,setup_cpu_ns=setup_cpu,idle_ns=idle_wall,
                idle_cpu_ns=idle_cpu,private_bytes_delta=final[0]-before[0],
                handles_delta=final[1]-before[1],threads_delta=final[2]-before[2],
                during_idle_bytes_delta=final[0]-initial[0])


def run(out):
    out.mkdir(exist_ok=False,parents=True)
    rng=random.Random(SEED)
    meta=dict(seed=SEED,repetitions=REPS,seconds=SPAN,sizes=SIZES,platform=platform.system(),
              paramiko=paramiko.__version__,python=platform.python_version(),psutil=psutil.__version__,
              unit='one fresh local Python process per pool, both SSH endpoints included',
              observations='private bytes and handles on Windows; RSS and fds elsewhere')
    (out/'design.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
    with (out/'measured.csv').open('w',encoding='utf8',newline='') as f:
        for rep in range(1,REPS+1):
            order=list(SIZES)
            rng.shuffle(order)
            for pos,m in enumerate(order,1):
                p=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--one',str(m)],
                                 stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=40)
                if p.returncode:raise RuntimeError(p.stderr.decode('utf8',errors='replace')[-500:])
                row=dict(rep=rep,position=pos,**json.loads(p.stdout),reset_messages=p.stderr.count(b'10054'),
                         stderr_lines=len(p.stderr.splitlines()))
                if rep==pos==1:
                    w=csv.DictWriter(f,fieldnames=row,lineterminator='\n')
                    w.writeheader()
                w.writerow(row)
                f.flush()
            print('complete resource block',rep,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--one',type=int)
    g.add_argument('--out',type=Path)
    a=p.parse_args()
    if a.one is not None:print(json.dumps(census(a.one)))
    else:run(a.out)

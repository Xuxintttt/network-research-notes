"""Isolated Paramiko timing experiment. No SSH daemon, credentials, files to transmit, or remote destinations.
Run with Python 3.12 and Paramiko 4.0.0. Use --out NEW_DIRECTORY. Session keys are never saved.
"""
import argparse
import csv
import itertools
import json
import logging
import platform
import random
import socket
import statistics
import threading
import time
from contextlib import ExitStack
from pathlib import Path
import paramiko

DEFAULT_BLOCKS=12
SEED=20261230
TOTAL=48_738_432
RATE=2_000_000
STEP=16_000
MODES=('shared','separate','cold')
clock=time.perf_counter_ns


def require(x,msg):
    if not x:raise RuntimeError(msg)


def wait_ns(deadline):
    left=(deadline-clock())/1e9
    if left>0:time.sleep(left)


class Fixture(paramiko.ServerInterface):
    def check_auth_none(self,user):
        return paramiko.AUTH_SUCCESSFUL if user=='fixture' else paramiko.AUTH_FAILED
    def check_channel_request(self,kind,chanid):
        return paramiko.OPEN_SUCCEEDED if kind=='session' else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED


events=[]
state={}
class PhaseWatch(logging.Handler):
    def emit(self,record):
        stage,t=state.get(record.name,('unassigned',None))
        events.append(dict(scope=record.name,phase=stage,code='10054' if '10054' in record.getMessage() else 'other',
                           since_phase_ns=clock()-t if t else None))

class Link:
    counter=0
    def phase(self,label):
        stamp=clock()
        for name in self.names:
            state[name]=(label,stamp)
    def shutdown(self):
        self.phase('teardown')
    def __init__(self,owner,identity):
        a,b=socket.socketpair()
        owner.callback(a.close)
        owner.callback(b.close)
        self.netfamily=a.family.name
        for s in (a,b):
            if s.family in (socket.AF_INET,socket.AF_INET6):
                s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.client=paramiko.Transport(a)
        self.server=paramiko.Transport(b)
        Link.counter+=1
        self.names=['paramiko.transport.fixture_'+str(Link.counter)+'.'+side for side in ('client','server')]
        self.client.set_log_channel(self.names[0])
        self.server.set_log_channel(self.names[1])
        self.phase('setup')
        owner.callback(self.client.close)
        owner.callback(self.server.close)
        owner.callback(self.shutdown)
        self.server.add_server_key(identity)
        ready=threading.Event()
        self.server.start_server(event=ready,server=Fixture())
        self.client.start_client(timeout=5)
        require(ready.wait(5) and self.client.get_remote_server_key()==identity,'local handshake')
        self.client.auth_none('fixture')
        require(self.client.is_authenticated(),'local setup')
        self.phase('ready')
    def channel(self,owner):
        c=self.client.open_session(timeout=4)
        s=self.server.accept(4)
        require(s is not None,'channel')
        c.settimeout(4)
        s.settimeout(4)
        owner.callback(s.close)
        owner.callback(c.close)
        return c,s


def receive(c,n):
    result=bytearray()
    while len(result)<n:
        x=c.recv(n-len(result))
        require(x,'unexpected EOF')
        result.extend(x)
    return result


def probe(mode,links,identity):
    with ExitStack() as owner:
        t=clock()
        if mode=='cold':link=Link(owner,identity)
        else:link=links[mode]
        ready=clock()
        link.phase('measuring')
        c,s=link.channel(owner)
        opened=clock()
        c.sendall(b'q')
        require(receive(s,1)==b'q','request')
        s.sendall(b'x'*1024)
        require(receive(c,1024)==b'x'*1024,'reply')
        done=clock()
        link.phase('verified_reply')
        return dict(start=t,finish=done,setup_ns=ready-t,open_ns=opened-ready,
                    exchange_ns=done-opened,total_ns=done-t)


def single(block,order,key):
    with ExitStack() as owner:
        links={m:Link(owner,key) for m in MODES[:2]}
        # Both warm transports carry a discarded one-byte request and 1024-byte reply.
        for m in MODES[:2]:probe(m,links,key)
        c,s=links['shared'].channel(owner)
        info={'block':block,'bulk_bytes':0,'family':links['shared'].netfamily}
        errors=[]
        def tx():
            try:
                sent=0
                while sent<TOTAL:
                    n=min(STEP,TOTAL-sent)
                    wait_ns(t0+round((sent+n)*1e9/RATE))
                    s.sendall(b'z'*n)
                    sent+=n
                info['sent']=sent
            except BaseException as e:errors.append(str(e))
        def rx():
            try:
                while info['bulk_bytes']<TOTAL:
                    data=c.recv(32768)
                    require(data and data==b'z'*len(data),'bad bulk data')
                    info['bulk_bytes']+=len(data)
                    now=clock()-t0
                    if 'first_ns' not in info:info['first_ns']=now
                    info['last_ns']=now
            except BaseException as e:errors.append(str(e))
        t0=clock()+100_000_000
        workers=[threading.Thread(target=f,daemon=True) for f in (tx,rx)]
        for thread in workers:thread.start()
        rows=[]
        for i,mode in enumerate(order):
            planned=1_100_000_000+i*1_250_000_000
            wait_ns(t0+planned)
            r=probe(mode,links,key)
            start=r.pop('start')-t0
            end=r.pop('finish')-t0
            row=dict(block=block,triplet=i//3+1,position=i%3+1,mode=mode,
                     due_ns=planned,start_ns=start,finish_ns=end,late_ns=start-planned,**r)
            rows.append(row)
        for thread in workers:thread.join(timeout=10)
        require(not any(t.is_alive() for t in workers) and not errors,str(errors))
        require(info['bulk_bytes']==info['sent']==TOTAL,'size')
        for r in rows:
            r['fully_loaded']=int(info['first_ns']<=r['start_ns'] and r['finish_ns']<=info['last_ns'])
        info['mean_Bps_from_start']=round(TOTAL*1e9/info['last_ns'])
        for link in links.values():link.phase('verified_block')
        return info,rows


def main():
    arg=argparse.ArgumentParser()
    arg.add_argument('--out',type=Path,required=True)
    arg.add_argument('--blocks',type=int,default=DEFAULT_BLOCKS)
    args=arg.parse_args()
    require(args.blocks>0,'blocks')
    args.out.mkdir(parents=True,exist_ok=False)
    meta=dict(blocks=args.blocks,seed=SEED,python=platform.python_version(),
              paramiko=paramiko.__version__,system=platform.system(),bytes_per_block=TOTAL,
              planned_Bps=RATE,mode_order='six permutations per block, shuffled',
              small_exchange_bytes=[1,1024],schedule_ns=[1_100_000_000+i*1_250_000_000 for i in range(18)])
    (args.out/'design.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf8')
    channel=logging.getLogger("paramiko.transport")
    handler=PhaseWatch(level=logging.ERROR)
    channel.addHandler(handler)
    rng=random.Random(SEED)
    key=paramiko.RSAKey.generate(2048)
    with (args.out/'rounds.csv').open('w',encoding='utf8',newline='') as a,(args.out/'timings.csv').open('w',encoding='utf8',newline='') as b:
        for k in range(1,args.blocks+1):
            order=list(itertools.permutations(MODES))
            rng.shuffle(order)
            info,rows=single(k,[v for p in order for v in p],key)
            if k==1:
                wa=csv.DictWriter(a,fieldnames=info,lineterminator='\n')
                wb=csv.DictWriter(b,fieldnames=rows[0],lineterminator='\n')
                wa.writeheader()
                wb.writeheader()
            wa.writerow(info)
            wb.writerows(rows)
            a.flush()
            b.flush()
            print(k,'fully loaded',sum(x['fully_loaded'] for x in rows),'of',len(rows),
                  'medians (ms)',[round(statistics.median(x['total_ns'] for x in rows if x['mode']==m)/1e6,4) for m in MODES],flush=True)


    for thread in threading.enumerate():
        if isinstance(thread,paramiko.Transport):
            thread.join(3)
            require(not thread.is_alive(),'transport still running')
    channel.removeHandler(handler)
    (args.out/'events.json').write_text(json.dumps(dict(connections=Link.counter,events=events),indent=2)+chr(10),encoding='utf8')

if __name__=='__main__':main()

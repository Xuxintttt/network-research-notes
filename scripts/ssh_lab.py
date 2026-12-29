"""Local SSH mechanism control. No external endpoint, application data or stored keys.
Python 3.12 + Paramiko 4.0.0. Emits one JSON document to stdout. No system changes.
"""
import json
import random
import socket
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import paramiko as ssh

SEED, BLOCKS, HOLD_MS = 20261229, 24, 80
clock = time.perf_counter_ns


class LocalOnly(ssh.ServerInterface):
    def check_auth_none(self, username):
        return ssh.AUTH_SUCCESSFUL if username == 'local-fixture' else ssh.AUTH_FAILED

    def check_channel_request(self, kind, chanid):
        if kind == 'session':
            return ssh.OPEN_SUCCEEDED
        return ssh.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED


class Pair:
    def __init__(self, stack, key):
        left,right = socket.socketpair()
        self.tx = ssh.Transport(left)
        self.rx = ssh.Transport(right)
        stack.callback(self.tx.close)
        stack.callback(self.rx.close)
        self.rx.add_server_key(key)
        ready=threading.Event()
        self.rx.start_server(event=ready,server=LocalOnly())
        self.tx.start_client(timeout=8)
        assert ready.wait(8) and self.tx.get_remote_server_key()==key
        self.tx.auth_none('local-fixture')

    def channel(self):
        a=self.tx.open_session(timeout=5)
        b=self.rx.accept(5)
        assert b is not None
        for c in (a,b): c.settimeout(5)
        return a,b


def one(worker, gate_transport, bulk, target, delay):
    entered=threading.Event()
    started=threading.Event()
    before,after=[],[]
    packetizer=gate_transport.tx.packetizer
    original=packetizer.write_all
    data=b'B'*8192
    def gate(buf):
        # The SSH packetizer already owns the write lock. Hold the first bulk
        # write before the socket sees any of it. No loss or packet rewriting.
        if not entered.is_set():
            before.append(clock())
            entered.set()
            if not started.wait(3): raise TimeoutError
            if delay: time.sleep(HOLD_MS/1000)
            after.append(clock())
        return original(buf)
    packetizer.write_all=gate
    try:
        f=worker.submit(bulk[0].sendall,data)
        if not entered.wait(3): raise TimeoutError
        t=clock()
        started.set()
        target[0].sendall(b'Q')
        written=clock()
        assert target[1].recv(1)==b'Q'
        read=clock()
        f.result(timeout=5)
        remaining=len(data)
        while remaining:
            b=bulk[1].recv(remaining)
            if not b: raise EOFError
            remaining-=len(b)
        return dict(send_us=(written-t)//1000, receive_us=(read-t)//1000,
                    gate_us=(after[0]-before[0])//1000, received_before_release=read<after[0])
    finally:
        packetizer.write_all=original


def summary(rows):
    groups={}
    for mode in sorted({r['mode'] for r in rows}):
        group=[r for r in rows if r['mode']==mode]
        groups[mode]={k:statistics.median(r[k] for r in group) for k in ('send_us','receive_us','gate_us')}
        groups[mode]['early']=sum(r['received_before_release'] for r in group)
    return groups


def run():
    if not __debug__: raise SystemExit("Run without -O")
    rng=random.Random(SEED)
    rows=[]
    with ExitStack() as stack:
        key=ssh.RSAKey.generate(2048)
        a,b=Pair(stack,key),Pair(stack,key)
        bulk,shared,split=a.channel(),a.channel(),b.channel()
        worker=stack.enter_context(ThreadPoolExecutor(1))
        for block in range(BLOCKS+1):
            modes=[('shared',shared,0),('split',split,0),('shared',shared,1),('split',split,1)]
            rng.shuffle(modes)
            for order,(label,channel,delay) in enumerate(modes):
                r=one(worker,a,bulk,channel,delay)
                if block:
                    rows.append(dict(block=block,order=order,mode=label+('-hold' if delay else '-control'),**r))
    return dict(seed=SEED,blocks=BLOCKS,hold_ms=HOLD_MS,paramiko=ssh.__version__,
                design='socketpair, prewarmed, one discarded warmup block',summary=summary(rows),rows=rows)


if __name__ == '__main__':
    print(json.dumps(run(),indent=2))

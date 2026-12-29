"""Supplemental audit. Same isolated cold probes with timing phase labels on Paramiko log events.
No bulk flow. The run does not provide labels for historical or uninstrumented data.
"""
import json
import logging
import sys
import time
from pathlib import Path
from contextlib import ExitStack
import bench


def check():
    output=[]
    stage='idle'
    rows=[]
    number=0
    class Watch(logging.Handler):
        def emit(self,record):
            msg=record.getMessage()
            output.append(dict(probe=number,phase=stage,code='10054' if '10054' in msg else 'other'))
    log=logging.getLogger('paramiko.transport')
    handler=Watch(level=logging.ERROR)
    log.addHandler(handler)
    try:
        key=bench.paramiko.RSAKey.generate(2048)
        for i in range(1,73):
            number=i
            with ExitStack() as owner:
                stage='setup'
                link=bench.Link(owner,key)
                stage='channel'
                c,s=link.channel(owner)
                stage='message'
                c.sendall(b'q')
                bench.require(bench.receive(s,1)==b'q','q')
                s.sendall(b'x'*1024)
                bench.require(bench.receive(c,1024)==b'x'*1024,'reply')
                rows.append(i)
                stage='after_reply'
            for tr in (link.server,link.client):
                tr.join(2)
                bench.require(not tr.is_alive(),'unjoined transport')
        return dict(completed=len(rows),events=output)
    finally:
        log.removeHandler(handler)


if __name__=='__main__':
    print(json.dumps(check(),indent=2))

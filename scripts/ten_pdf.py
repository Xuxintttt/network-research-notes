"""Render only the standalone retrospective. The four previous reports stay immutable."""
from datetime import datetime,timezone
import os
from pathlib import Path
import typeset as t


def main():
    os.environ.setdefault('SOURCE_DATE_EPOCH',str(int(datetime(2026,12,29,tzinfo=timezone.utc).timestamp())))
    body=(t.ROOT/'notes'/'10.md').read_text(encoding='utf8')
    t.SOURCE=body
    t.allpages=[('10',s.strip()) for s in body.split('<!-- page -->')]
    assert len(t.allpages)==5
    t.fonts()
    t.book('10.pdf',t.allpages)


if __name__=='__main__':main()

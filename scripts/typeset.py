"""Typeset four standalone reports and their collected edition.
Adapted from the author's network-isolation-leases and ssh-multiplexing-study tools.
"""
import io
from datetime import datetime, timezone
import os
import re
from pathlib import Path
from functools import lru_cache

import matplotlib as mpl
from matplotlib.mathtext import MathTextParser
from matplotlib.font_manager import FontProperties
from fontTools.ttLib import TTFont as OpenFont
from fontTools import subset
from fontTools.varLib.instancer import instantiateVariableFont
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as metrics
from reportlab.pdfbase.ttfonts import TTFont
from art import ART

ROOT=Path(__file__).resolve().parents[1]
GROUPS=[('01',[1,2,3]), ('02',[4,5,8]), ('03',[6,7]), ('04',[9])]
def read(p):
    return (ROOT/p).read_text(encoding="utf8").strip()

allpages=[('00',read("papers/index.md"))]
for k,ids in GROUPS:
    allpages.append((k,read('papers/'+k+'.md')))
    for n in ids:
        allpages.extend((k,t.strip()) for t in read(f'notes/{n:02}.md').split("<!-- page -->"))
SOURCE="".join(t for _,t in allpages)
EXTRA="".join(op[3] for art in ART.values() for op in art.ops if op[0]=='text')+"网络连接与许可研究手记合集第一二三四篇版本编号"
SERIF=Path(os.environ.get("CJK_FONT","C:/Windows/Fonts/NotoSerifSC-VF.ttf"))
mpl.rcParams.update({"mathtext.fontset":"stix","mathtext.default":"it","pdf.fonttype":42})
FONT_DIR=Path(mpl.get_data_path())/"fonts/ttf"
W,H=A4
L=58
WIDTH=W-2*L
parser=MathTextParser("path")
leading=23.6
size=12.65
math_size=16.1



def fonts():
    for tag,file in [("R","STIXGeneral.ttf"),("B","STIXGeneralBol.ttf")]:
        metrics.registerFont(TTFont(tag,str(FONT_DIR/file)))
    for tag,wt in [("CN",410),("CNB",715)]:
        font=OpenFont(SERIF, recalcTimestamp=False)
        lib=subset.Subsetter()
        lib.populate(text=SOURCE+EXTRA+"的，。−–“”‘’（）《》、×")
        lib.subset(font)
        if "fvar" in font:
            instantiateVariableFont(font,{"wght":wt},inplace=True)
        buf=io.BytesIO()
        font.recalcTimestamp=False
        font.save(buf)
        buf.seek(0)
        metrics.registerFont(TTFont(tag,buf))


@lru_cache(None)
def maths(s,fs):
    # GitHub Markdown needs command forms for comparisons and literal braces.
    s=re.sub(r"\\lt\b", "<", s)
    s=re.sub(r"\\gt\b", ">", s)
    return parser.parse("$"+s+"$",dpi=72,prop=FontProperties(size=fs))


registered={}
def formula(c,x,y,s,fs):
    m=maths(s,fs)
    for ft,pt,num,dx,dy in m.glyphs:
        name=ft.fname
        if name not in registered:
            tag="ST"+str(len(registered))
            metrics.registerFont(TTFont(tag,name))
            registered[name]=tag
        tag=registered[name]
        if num not in metrics.getFont(tag).face.charWidths:
            raise ValueError(("math character unavailable",num,tag,s))
        c.setFont(tag,float(pt))
        c.drawString(x+float(dx),y+float(dy),chr(num))
    for dx,dy,a,b in m.rects:
        c.rect(x+float(dx),y+float(dy),float(a),float(b),fill=1,stroke=0)


def parts(text,fs,bold=False):
    # A token is (data, font, size, width, link). Keep formulas and Latin words intact.
    seq=[]
    for part in re.split(r'(\[[^\]]+\]\(https://[^)]+\)|\*\*[^*]+\*\*|\$[^$]+\$)',text):
        if not part:continue
        url=None
        strong=bold
        if part.startswith('**'):
            strong=True
            part=part[2:-2]
        if part.startswith('$'):
            f=fs*1.075
            s=part[1:-1]
            seq.append((s,"math",f,float(maths(s,f).width),None))
            continue
        if part.startswith('[') and '](https://' in part:
            part,url=part[1:-1].split('](',1)
        for token in re.findall(r'[\x21-\x7e]+|.',part):
            latin=ord(token[0])<128 or token in "–×−ε"
            font=("B" if strong else "R") if latin else ("CNB" if strong else "CN")
            pt=fs*(1.06 if latin else 1)
            width=metrics.stringWidth(token,font,pt)
            for letter in token:
                if ord(letter) not in metrics.getFont(font).face.charWidths and letter!=' ':
                    raise ValueError(("unsupported text glyph",letter,ord(letter),font))
            seq.append((token,font,pt,width,url))
    return seq


def width(seq):
    return sum(t[3] for t in seq)


def lines(seq,maxw):
    line=[]
    closing='、。．，）》”’：；！？〕】.,)]'
    opening='（《“‘〔【'
    for token in seq:
        if token[3]>maxw:
            raise ValueError("long token "+token[0])
        if width(line)+token[3]>maxw and line:
            tail=[]
            if token[0] in closing or line[-1][0] in opening:
                tail.insert(0,line.pop())
                while line and (line[-1][0] in opening or line[-1][0]==' '):tail.insert(0,line.pop())
            while line and line[-1][0]==" ":line.pop()
            if line:yield line
            line=tail
        if token[0]!=" " or line:line.append(token)
    if line:yield line


def draw(c,x,y,seq,justify=0):
    if not c:return
    gaps=[i for i,t in enumerate(seq[:-1]) if t[1].startswith("CN") or t[0]==" "]
    spacing=min(1.5,(justify-width(seq))/len(gaps)) if justify and gaps else 0
    i=0
    while i<len(seq):
        s,font,pt,w,url=seq[i]
        prev=x
        if font=="math":
            formula(c,x,y,s,pt)
            x+=w+(spacing if i in gaps else 0)
            i+=1
            continue
        gap=spacing if i in gaps else 0
        chunk=[]
        while i<len(seq):
            s1,f1,p1,w1,u1=seq[i]
            if (f1,p1,u1)!=(font,pt,url):break
            g=spacing if i in gaps else 0
            if len(chunk) and (g!=gap or len(chunk[-1])!=1 and gap):break
            chunk.append(s1)
            x+=w1+g
            i+=1
        c.setFont(font,pt)
        c.drawString(prev,y,"".join(chunk),charSpace=gap)
        if url:
            c.setLineWidth(.28)
            c.line(prev,y-2,x,y-2)
            c.linkURL(url,(prev,y-2,x,y+pt),relative=0,thickness=0)


def blocksplit(page):
    return [x.strip() for x in page.strip().split("\n\n") if x.strip()]


def layout(c,index,page,scale=1.0):
    y=H-60
    bl=blocksplit(page)
    ref=False
    fs=size*scale
    lh=leading*scale
    def rule(yy,stroke):
        if c:
            c.setLineWidth(stroke)
            c.line(L,yy,W-L,yy)
    for i,b in enumerate(bl):
        if bl[0].startswith("# ") and i<3:
            pt=[21.25,14.2,10.8][i]*scale
            q=parts(b.lstrip("# "),pt,i==0)
            assert width(q)<WIDTH
            draw(c,(W-width(q))/2,y-pt,q)
            y-=[37,27,32][i]*scale
        elif b.startswith("##"):
            h=b.startswith("## ")

            if i>0:y-=(4 if bl[i-1].startswith("## ") else (10 if h else 6))*scale
            q=parts(b.lstrip("# "),fs*(1.23 if h else 1.09),True)
            assert width(q)<WIDTH
            draw(c,L,y-fs*1.09,q)
            y-=(31 if h else 26)*scale
        elif b.startswith("!["):
            figure=ART[Path(b.split("](")[1].rstrip(")")).stem]
            if c:figure.draw(c,L,y,parts,draw,width)
            y-=figure.height+5
        elif b.startswith("$$"):
            s=" ".join(b.splitlines()[1:-1])
            pt=math_size*scale
            m=maths(s,pt)
            if m.width>WIDTH:
                pt=pt*(WIDTH-3)/m.width;m=maths(s,pt)
            assert m.width<=WIDTH and pt>9.6,(s,pt,m.width)
            if c:formula(c,(W-m.width)/2,y-4-m.height+m.depth,s,pt)
            y-=m.height+17*scale
        else:
            caption=b.startswith("**图 ")
            style=11.05*scale if ref else (10.1*scale if caption else fs)
            seq=parts(b,style)
            chunks=list(lines(seq,WIDTH))
            for k,row in enumerate(chunks):
                if width(row)>WIDTH+0.25:raise ValueError((b,width(row)))
                draw(c,L,y-style,row,WIDTH if k+1<len(chunks) and not ref else 0)
                y-=(17.8 if ref else 17.2)*scale if ref or caption else lh
            y-=(5.8 if ref else 7.25)*scale
    return y


def book(filename,pages):
    c=canvas.Canvas(str(ROOT/"papers"/filename),pagesize=A4,pageCompression=1,invariant=1,lang="zh-CN")
    title=pages[0][1].splitlines()[0].lstrip('# ')
    c.setTitle(title)
    c.setAuthor("Xuxintttt")
    c.setCreator("Xuxintttt / network-research-notes")
    for i,(group,page) in enumerate(pages):
        mark="page"+str(i+1)
        c.bookmarkPage(mark)
        cover=page.startswith('# ')
        label=blocksplit(page)[0].lstrip('# ')
        c.addOutlineEntry(label,mark,level=(0 if cover else 1))
        if not cover:
            name=next(p for g,p in allpages if g==group).splitlines()[0][2:]
            c.saveState()
            c.setFillGray(.36)
            draw(c,L,H-35,parts(name,9.2))
            c.setFont("R",9.7)
            c.drawRightString(W-L,H-35,"Xuxintttt  /  2026.12")
            c.setStrokeGray(.66)
            c.setLineWidth(.38)
            c.line(L,H-43,W-L,H-43)
            c.restoreState()
        sc=1.
        while layout(None,i,page,sc)<52 and sc>.85:
            sc-=.005
        bottom=layout(c,i,page,sc)
        if bottom<46:raise RuntimeError(f"Page {i+1} does not fit: {bottom:.1f}")
        if filename=='collection.pdf':print(i+1,round(sc,3),round(bottom,1),label[:16])
        c.setFont("R",10.5)
        c.drawCentredString(W/2,30,str(i+1))
        c.showPage()
    c.save()


def main():
    edition=datetime(2026,12,29,tzinfo=timezone.utc)
    os.environ.setdefault("SOURCE_DATE_EPOCH", str(int(edition.timestamp())))
    fonts()
    assert len(allpages)==30
    for fig in ART.values():fig.save()
    book("collection.pdf",allpages)
    for k,ids in GROUPS:book(k+".pdf",[(g,t) for g,t in allpages if g==k])


if __name__=="__main__":main()

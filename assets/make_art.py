#!/usr/bin/env python3
"""Regenerate original NIGHTWIRE wallpaper and concept preview (requires Pillow)."""
from PIL import Image, ImageDraw, ImageFont
import math
import os
import random
from pathlib import Path

root=Path(__file__).resolve().parent
W,H=2560,1440
fonts=Path("/usr/share/fonts/truetype/dejavu")
def font(size,bold=False,mono=True):
    names = ["DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"] if mono else ["DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"]
    for n in names:
        for p in (fonts/n,Path("/usr/local/share/fonts/dejavu")/n):
            try: return ImageFont.truetype(str(p),size)
            except OSError: pass
    return ImageFont.load_default(size=size)
def tint(a,b,t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))
random.seed(79)
# Smooth dark, cool radial light—kept subtle for use behind applications.
im=Image.new("RGB",(W,H))
p=im.load()
for y in range(H):
    for x in range(W):
        a=max(0,1-math.hypot((x-1900)/1900,(y-675)/1350))
        b=max(0,1-math.hypot((x-500)/1500,(y-1400)/1400))
        p[x,y]=(round(10+8*a+3*b),round(16+19*a+6*b),round(21+20*a+7*b))
d=ImageDraw.Draw(im)
# Restrained grid; the motif is a fictional signal-routing network.
for x in range(0,W,64):
    d.line((x,0,x,H),fill=(23,35,40),width=1)
for y in range(0,H,64):
    d.line((0,y,W,y),fill=(23,35,40),width=1)
for x in range(0,W,256):
    for y in range(0,H,256):
        d.line((x-4,y,x+4,y),fill=(38,55,59))
        d.line((x,y-4,x,y+4),fill=(38,55,59))
# Central motif, shifted right to leave a quiet area for windows/icons.
cx,cy=1830,700
for rad in [214,280,370,438,514]:
    c=(38,69,69) if rad in (280,438) else (29,47,52)
    d.ellipse((cx-rad,cy-rad,cx+rad,cy+rad),outline=c,width=2)
for rad,start,end,col,width in [(370,206,292,"#3c7e79",3),(438,20,110,"#285961",3),(280,286,355,"#44e4a6",4),(214,88,161,"#54c8e8",3),(514,122,171,"#2c5d62",2)]:
    d.arc((cx-rad,cy-rad,cx+rad,cy+rad),start,end,fill=col,width=width)
for i in range(72):
    t=i*math.tau/72
    r1=455 if i%6 else 446
    r2=464
    d.line((cx+r1*math.cos(t),cy+r1*math.sin(t),cx+r2*math.cos(t),cy+r2*math.sin(t)),fill=(56,84,86) if i%6==0 else (32,53,56),width=2)
for rad,theta in [(280,332),(438,70),(370,237),(514,145)]:
    a=math.radians(theta); x=cx+rad*math.cos(a); y=cy+rad*math.sin(a)
    d.ellipse((x-5,y-5,x+5,y+5),fill="#44e4a6")
    d.ellipse((x-12,y-12,x+12,y+12),outline="#37645e",width=2)
# Traced paths, not random scribbles: balanced geometric turn points.
paths=[
 [(128,1040),(800,1040),(1120,720),(1392,720)],
 [(320,1120),(850,1120),(1170,800),(1335,800)],
 [(128,1170),(965,1170),(1280,855),(1336,855)],
 [(1010,256),(1160,256),(1450,546),(1525,546)],
 [(1080,192),(1240,192),(1500,452),(1585,452)],
 [(2215,635),(2320,635),(2384,571),(2560,571)],
 [(2245,820),(2350,820),(2480,950),(2560,950)],
 [(1710,1165),(1710,1320),(1610,1420)],
 [(1915,1195),(1915,1290),(2065,1440)],
]
for i,pts in enumerate(paths):
    d.line(pts,fill="#2e5b5c" if i in (0,3,5) else "#213c43",width=2)
    x,y=pts[0]; d.rectangle((x-3,y-3,x+3,y+3),fill="#467b78")
# Central modular mark, two offset paths suggesting a folded signal loop.
d.line([(cx-108,cy+83),(cx-108,cy-82),(cx-35,cy-82),(cx+108,cy+82),(cx+108,cy-82)],fill="#44e4a6",width=15,joint="curve")
d.line([(cx-73,cy+83),(cx-73,cy-26),(cx+73,cy+83)],fill="#54c8e8",width=7,joint="curve")
d.text((cx-6,cy+134),"SIGNAL / ROUTE / CONTROL",font=font(19),fill="#7da4a7",anchor="mt")
# Typography fits the quieter left half.
d.text((154,320),"NIGHTWIRE",font=font(92,True,False),fill="#d3e5e3")
d.rectangle((158,435,241,443),fill="#44e4a6")
d.text((158,472),"X11  /  ENGINEERING WORKSTATION",font=font(25),fill="#79c9bc")
d.text((158,523),"DEBIAN  +  FREEBSD",font=font(21),fill="#7a939e")
d.text((158,1286),"01  /  LOCAL SYSTEM",font=font(18),fill="#56747c")
d.line((158,1318,408,1318),fill="#30575f",width=2)
d.text((W-158,H-116),"NW / 1.0",font=font(18),fill="#56747c",anchor="rt")
im.save(root/"nightwire.png", optimize=True)
# A deliberately labeled static design preview, not a live screenshot.
w,h=1600,900
preview=im.resize((w,h), Image.Resampling.LANCZOS)
D=ImageDraw.Draw(preview)
D.rectangle((0,0,w,39),fill="#0c1217")
ws=[("1:TERM",False),("2:WEB",False),("3:CODE",False),("4:NET",True),("5:VOICE",False),("6:VDI",False),("7:CHAT",False)]
x=12
for key,active in ws:
    tw=int(D.textlength(key,font=font(14)))+21
    D.rectangle((x,7,x+tw,32), fill="#16372e" if active else "#121f25", outline="#44e4a6" if active else "#263f45",width=1)
    D.text((x+10,19),key,font=font(14,active),fill="#76f1be" if active else "#8aa0aa",anchor="lm")
    x+=tw+5
right=[("KUSANAGI / FREEBSD","#44e4a6"),("LAN 192.0.2.31","#44e4a6"),("CPU 14%","#54c8e8"),("RAM 38%","#54c8e8"),("ROOT 112G","#54c8e8"),("Fri Dec 25  00:16","#e5f6f1")]
rx=w-12
for text,color in reversed(right):
    D.text((rx,19),text,font=font(12),fill=color,anchor="rm")
    rx-=D.textlength(text,font=font(12))+17
    if rx>x+8:
        D.text((rx+8,19),"/",font=font(11),fill="#3c535a",anchor="mm")
def window(rect,title,active=False):
    x1,y1,x2,y2=rect
    D.rectangle(rect,fill="#10181c",outline="#44e4a6" if active else "#263f45",width=2)
    D.rectangle((x1+2,y1+2,x2-2,y1+32),fill="#162a27" if active else "#142126")
    D.text((x1+13,y1+17),title,font=font(13,True),fill="#e5f6f1" if active else "#a4b7bc",anchor="lm")
    D.line((x1+2,y1+33,x2-2,y1+33),fill="#263f45")

# Two tiled windows with an additional floating utility, as an illustrative workspace.
window((20,58,945,880),"NIGHTWIRE / TRACE REVIEW",True)
D.text((40,112),"SIP SIGNALING  /  SAVED TEST CAPTURE",font=font(17,True),fill="#44e4a6")
D.text((40,145),"Illustrative sample · RFC 5737 documentation addresses",font=font(14),fill="#7a939e")
headers=["NO.","TIME","DIRECTION","MESSAGE"]
xs=[40,112,240,630]
for x,hdr in zip(xs,headers):
    D.text((x,201),hdr,font=font(13,True),fill="#92a8b0")
rows=[
("001","0.000s","192.0.2.31 → 198.51.100.9","INVITE","#54c8e8"),
("002","0.013s","198.51.100.9 → 192.0.2.31","100 Trying","#92a8b0"),
("003","0.128s","198.51.100.9 → 192.0.2.31","180 Ringing","#ffb45e"),
("004","1.874s","198.51.100.9 → 192.0.2.31","200 OK","#44e4a6"),
("005","1.880s","192.0.2.31 → 198.51.100.9","ACK","#54c8e8"),
("006","8.425s","192.0.2.31 → 198.51.100.9","BYE","#92a8b0"),
("007","8.439s","198.51.100.9 → 192.0.2.31","200 OK","#44e4a6"),
]
for i,row in enumerate(rows):
    yy=230+i*36
    if i==3:D.rectangle((26,yy-4,938,yy+28),fill="#1e3a38")
    for xx,value in zip(xs,row[:4]):
        D.text((xx,yy),value,font=font(14),fill=row[4])
D.line((40,508,925,508),fill="#263f45")
D.text((40,534),"SELECTED MESSAGE",font=font(14,True),fill="#92a8b0")
for i,line in enumerate(["SIP/2.0 200 OK","Via: SIP/2.0/UDP 192.0.2.31:5060","CSeq: 1 INVITE","Content-Type: application/sdp","Content-Length: 144"]):
    D.text((40,566+27*i),line,font=font(15),fill="#d9e9ec")
D.text((40,835),"NETWORK ANALYSIS  /  LOCAL CAPTURE",font=font(13),fill="#7a939e")
window((956,58,1580,470),"nightwire@kusanagi: ~")
for i,(s,c) in enumerate([("nightwire@kusanagi:~ % uname -s","#44e4a6"),("FreeBSD","#d9e9ec"),("nightwire@kusanagi:~ % ls ~/Coding","#44e4a6"),("Tandem    SIPHER    MUX","#54c8e8"),("TrunkMonkey    EIDOLON","#54c8e8"),("nightwire@kusanagi:~ % _","#44e4a6")]):
    D.text((978,112+i*34),s,font=font(14),fill=c)
window((956,481,1580,880),"NIGHTWIRE / SYSTEM")
D.text((978,539),"LOCAL TELEMETRY",font=font(17,True),fill="#44e4a6")
for i,(label,val,col) in enumerate([("CPU",14,"#54c8e8"),("RAM",38,"#54c8e8"),("DISK",42,"#44e4a6")]):
    yy=595+i*63
    D.text((978,yy),label,font=font(14),fill="#d9e9ec")
    D.rectangle((1050,yy,1488,yy+12),fill="#202e35")
    D.rectangle((1050,yy,1050+round(438*val/100),yy+12),fill=col)
    D.text((1552,yy+7),str(val)+"%",font=font(14),fill=col,anchor="rm")
D.text((978,830),"DESIGN PREVIEW  /  NOT A LIVE SESSION",font=font(12),fill="#7a939e")
preview.save(root.parent/"NIGHTWIRE-Preview.png",optimize=True)

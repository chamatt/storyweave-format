"""Build small deterministic StoryWeave archives from original synthetic media."""
import argparse
import copy
import hashlib
import json
import struct
import zlib
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[1] / "examples"

def uid(n):
    return f"12345678-abcd-4000-8000-{n:012d}"

def png(accent, alternate):
    def chunk(kind, data):
        return struct.pack(">I",len(data))+kind+data+struct.pack(">I",zlib.crc32(kind+data))
    pixels = b"".join(b"\0"+b"".join(bytes(accent if (x-33-alternate*38)**2+(y-35)**2<23**2 else (24,36,57) if y<64 else (55,101,114)) for x in range(112)) for y in range(84))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",112,84,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(pixels))+chunk(b"IEND",b"")

def vectors(audio):
    date = "2026-01-01T00:00:00Z"
    m = dict(formatVersion=2,mode="bundle",
        book=dict(id=uid(1),title="Two Lanterns",author="StoryWeave format sample",
                  audioFileName="fixture.mp3",durationSec=2,createdAt=date,lastOpenedAt=date,
                  playbackRate=1,languageCode="en",stylePackId="example",comicEnabled=True,isDemo=False),
        chapters=[dict(id=uid(2),bookId=uid(1),index=0,title="Lanterns",startSec=0,endSec=2)],
        spans=[dict(id=uid(3),bookId=uid(1),chapterId=uid(2),index=0,startSec=0,endSec=2,
                    stage="ready",attemptCount=1,usedFallback=False)],
        lines=[],entities=[],panels=[],bubbles=[],renders=[])
    art={}
    for i in range(2):
        panel, render = uid(4+i), uid(6+i)
        name=f"lantern-{i+1}.png"
        art["renders/"+name]=png((252,173,78) if i==0 else (93,216,193),i)
        m["panels"].append(dict(id=panel,bookId=uid(1).upper(),chapterId=uid(2),spanId=uid(3),
            index=i,startSec=i,endSec=i+1,visual="A light appears over the water",shot="wide",
            characterIds=[],placeText="Lake",mood="Still",seed=i,activeRenderId=render,
            needsRedraw=False,renderFailCount=0))
        m["renders"].append(dict(id=render,bookId=uid(1),panelId=panel,version=1,fileName=name,
            width=112,height=84,engine="synthetic",model="circle",prompt="Lantern",negativePrompt="",
            inputsHash="",seed=i,durationMs=0,createdAt=date))
        m["bubbles"].append(dict(id=uid(8+i),bookId=uid(1),panelId=panel,index=0,kind="caption",
            speakerName="",text=("One light.","Then another.")[i],startSec=i,
            frame={"x":0.1,"y":0.1,"w":0.5,"h":0.16},isPlaced=True))
    s=copy.deepcopy(m); s["mode"]="sidecar"; s["book"]["audioFileName"]=None
    s["audioMatch"]={"durationSec":2,"sha256":hashlib.sha256(audio).hexdigest(),
                     "chapterCount":1,"chapterDurationsSec":[2]}
    v=copy.deepcopy(m); v["formatVersion"]=1; del v["mode"]
    for base,ext,manifest,data in [("bundle","storyweave",m,True),("track","swtrack",s,False),
                                   ("legacy","storyweave",v,True)]:
        data_json=(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n").encode()
        yield base+".json",data_json
        buf=BytesIO()
        with ZipFile(buf,"w") as z:
            z.writestr(ZipInfo("book.json" if base=="legacy" else "manifest.json"),data_json,ZIP_DEFLATED)
            if data: z.writestr(ZipInfo("fixture.mp3"),audio,ZIP_STORED)
            for path,payload in sorted(art.items()):
                z.writestr(ZipInfo(path),payload,ZIP_STORED)
        yield base+"."+ext,buf.getvalue()

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    for name,data in vectors((ROOT/"fixture.mp3").read_bytes()):
        path=ROOT/name
        if args.check:
            # Compare uncompressed entries: valid DEFLATE output can vary by zlib build.
            if name.endswith(".json"):
                assert path.read_bytes()==data,name
            else:
                with ZipFile(path) as a, ZipFile(BytesIO(data)) as b:
                    assert [(i.filename,i.compress_type,a.read(i)) for i in a.infolist()]==[(i.filename,i.compress_type,b.read(i)) for i in b.infolist()],name
        else:
            path.write_bytes(data)

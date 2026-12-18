"""Validate canonical StoryWeave archives without extracting files."""
import argparse
import hashlib
import json
import re
import stat
import sys
import unicodedata
from pathlib import Path
from zipfile import BadZipFile, ZIP_STORED, ZIP_DEFLATED, ZipFile

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "manifest.v2.schema.json"
MAX_MANIFEST = 16 << 20
MAX_ENTRIES = 100_000
MAX_EXPANDED = 32 << 30

def require(condition, message):
    if not condition:
        raise ValueError(message)

def no_duplicates(pairs):
    result = {}
    for key, val in pairs:
        require(key not in result, "duplicate JSON member: "+key)
        result[key] = val
    return result

def path_parts(raw):
    require(raw and not re.search(r"[\\:\x00-\x1f\x7f]",raw),"unsafe path: "+repr(raw))
    parts = raw.removesuffix("/").split("/")
    require(all(p not in ("",".","..") for p in parts),"unsafe path: "+repr(raw))
    return parts

def validate(package, audio=None):
    with ZipFile(package) as z:
        items = z.infolist()
        require(len(items) <= MAX_ENTRIES and sum(i.file_size for i in items) <= MAX_EXPANDED,
                "archive exceeds checker resource bounds")
        files, seen = {}, set()
        for i in items:
            parts = path_parts(i.orig_filename)
            key=unicodedata.normalize("NFC","/".join(parts)).casefold()
            require(key not in seen,"duplicate or ambiguous path: "+i.filename)
            seen.add(key)
            mode=stat.S_IFMT(i.external_attr >> 16)
            require(mode in (0,stat.S_IFDIR,stat.S_IFREG),"unsupported special file: "+i.filename)
            require(not i.flag_bits & 1,"encrypted entry: "+i.filename)
            require(i.compress_type in (ZIP_STORED,ZIP_DEFLATED),"unsupported ZIP method")
            if not i.is_dir():
                files[i.filename]=i
        names=("manifest.json","book.json","demo.json")
        primary=[(n,"") for n in names if n in files]
        if not primary:
            roots={n.split("/")[0] for n in files if not n.startswith((".","__MACOSX/"))}
            if len(roots)==1:
                root=roots.pop()+"/"
                primary=[(root+n,root) for n in names if root+n in files]
        require(bool(primary),"missing manifest")
        name, root=primary[0]
        require(files[name].file_size <= MAX_MANIFEST,"manifest exceeds checker resource bound")
        def reject_nonfinite(name):
            raise ValueError("non-finite JSON number: "+name)
        with z.open(files[name]) as f:
            m=json.loads(f.read(MAX_MANIFEST+1).decode("utf-8"),object_pairs_hook=no_duplicates,
                         parse_constant=reject_nonfinite)
        require(isinstance(m,dict),"manifest must be an object")
        v=m.get("formatVersion",1)
        require(type(v) is int and v in (1,2),f"unsupported formatVersion: {v}")
        require(isinstance(m.get("book"),dict),"missing book object")
        book=m["book"]
        def asset(filename,directory="",strict=True):
            require(isinstance(filename,str) and len(path_parts(filename))==1 and not filename.endswith("/"),
                    "asset must be a plain filename")
            path=root+directory+filename
            require(path in files and files[path].file_size>0,"missing or empty asset: "+path)
            if strict:
                require(files[path].compress_type==ZIP_STORED,"asset must use STORE: "+path)
        if v==1:
            require(name.rsplit("/",1)[-1] in names[1:],"legacy archive requires book.json or demo.json")
            asset(book.get("audioFileName"),strict=False)
            return "legacy v1 bundle (packaging smoke check)"
        require(name==root+"manifest.json","v2 requires manifest.json")
        require(files[name].compress_type==ZIP_DEFLATED,"manifest must use DEFLATE")
        schema=json.loads(SCHEMA.read_text(encoding="utf-8"))
        validator=Draft202012Validator(schema,format_checker=FormatChecker())
        err=next(validator.iter_errors(m),None)
        require(err is None, f"{err.json_path}: {err.message}" if err else "")
        mode=m["mode"]
        if mode=="bundle":
            asset(book["audioFileName"])
        else:
            require(not any(n.startswith(root+"audio.") or (n.startswith(root) and
                "/" not in n[len(root):] and n.lower().endswith((".mp3",".m4b",".m4a",".wav",".aac",".flac",".ogg",".opus")))
                for n in files),"sidecar contains apparent bundled audio")
            match=m["audioMatch"]
            if match.get("chapterCount") is not None and match.get("chapterDurationsSec") is not None:
                require(match["chapterCount"]==len(match["chapterDurationsSec"]),"audioMatch chapter counts disagree")
            if audio is not None:
                require(bool(match.get("sha256")),"no fingerprint to verify supplied audio")
                with open(audio,"rb") as f:
                    h=hashlib.sha256()
                    for block in iter(lambda:f.read(1<<20),b""):
                        h.update(block)
                require(h.hexdigest()==match["sha256"],"external audio fingerprint mismatch")
        if book.get("coverFileName"):
            asset(book["coverFileName"])
        groups={}
        for k in ("chapters","spans","lines","entities","panels","bubbles","renders"):
            table=groups[k]={}
            for row in m[k]:
                id_=row["id"].lower()
                require(id_ not in table,f"duplicate {k} id: {id_}")
                table[id_]=row
                require(row["bookId"].lower()==book["id"].lower(),f"{k} bookId does not match")
                if "endSec" in row:
                    require(0<=row["startSec"]<row["endSec"]<=book["durationSec"],
                            f"invalid {k} time range")
        def ref(k,id_):
            require(id_.lower() in groups[k],f"missing {k} reference: {id_}")
            return groups[k][id_.lower()]
        for k,field,target in (("spans","chapterId","chapters"),("lines","spanId","spans"),
            ("entities","firstSpanId","spans"),("panels","chapterId","chapters"),
            ("panels","spanId","spans"),("bubbles","panelId","panels"),("renders","panelId","panels")):
            for row in m[k]:
                if row.get(field) is not None: ref(target,row[field])
        for e in m["entities"]:
            if e.get("portraitFileName"): asset(e["portraitFileName"],"portraits/")
        for p in m["panels"]:
            for id_ in p["characterIds"]+(p.get("entityIds") or []):
                ref("entities",id_)
            if p.get("placeId"): ref("entities",p["placeId"])
            if p.get("activeRenderId"):
                r=ref("renders",p["activeRenderId"])
                require(r["panelId"].lower()==p["id"].lower(),"active render belongs to another panel")
        for b in m["bubbles"]:
            if b.get("speakerId"): ref("entities",b["speakerId"])
        for r in m["renders"]:
            asset(r["fileName"],"renders/")
            if r.get("videoFileName"):
                vname=r["videoFileName"]
                fallback=r["fileName"].rsplit(".",1)[0]+".mp4"
                if root+"videos/"+vname in files:
                    asset(vname,"videos/")
                else:
                    asset(fallback,"renders/")
        return f"v2 {mode}"+(" (audio fingerprint verified)" if mode=="sidecar" and audio else "")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--audio",type=Path,help="optional sidecar audio for exact match")
    options=p.parse_args()
    try:
        print("OK: "+validate(options.archive,options.audio))
    except (ValueError,OSError,BadZipFile,RuntimeError,OverflowError,RecursionError) as e:
        print(f"INVALID: {e}",file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    sys.exit(main())

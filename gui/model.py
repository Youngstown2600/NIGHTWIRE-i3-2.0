"""Non-destructive i3 text model and validated, reversible user-file transactions."""
from dataclasses import dataclass
from pathlib import Path
import datetime, glob, json, os, re, shlex, shutil, stat, subprocess, tempfile

HOME = Path.home()
BASE = HOME / ".config/nightwire"
BACKUPS = Path(os.environ.get("XDG_STATE_HOME", str(HOME / ".local/state"))) / "nightwire/control-center"
WALLPAPER = BASE / "gui/wallpaper.png"
ROOT_SCOPE = ()

@dataclass
class Record:
    start: int
    end: int
    indent: str
    text: str
    directive: str
    value: str
    scope: tuple

@dataclass
class Block:
    scope: tuple
    start: int
    close: int
    indent: str
    header: str

class Document:
    def __init__(self, text=""):
        self.text = text
        self.parse()
    def parse(self):
        self.lines = self.text.splitlines(keepends=True)
        self.records = []
        self.blocks = {}
        scope = ()
        i = 0
        while i < len(self.lines):
            start = i
            raw = self.lines[i].rstrip("\r\n")
            i += 1
            # i3 supports logical lines continued by a trailing backslash.
            while not raw.lstrip().startswith("#") and raw.endswith("\\") and i < len(self.lines):
                raw = raw[:-1] + " " + self.lines[i].rstrip("\r\n").lstrip()
                i += 1
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            indent = re.match(r"\s*", raw).group()
            if s == "}" and scope:
                self.blocks[scope].close = start
                scope = scope[:-1]
                continue
            # Only recognize actual i3 block headers; never interpret arbitrary
            # shell braces, regex braces or JSON inside exec/bindsym as blocks.
            if re.fullmatch(r"(?:bar|colors|mode\s+.+)\s*\{", s):
                label = s[:-1].strip()
                scope = scope + (f"{label} · {start+1}",)
                self.blocks[scope] = Block(scope, start, len(self.lines), indent, label)
                continue
            parts = s.split(maxsplit=1)
            self.records.append(Record(start, i, indent, s, parts[0], parts[1] if len(parts)>1 else "", scope))
    def _update(self, lines):
        self.text = "".join(lines)
        self.parse()
    def replace(self, record, value):
        newline = "\r\n" if self.lines[record.start].endswith("\r\n") else "\n"
        value = value.strip("\r\n")
        if not value.strip():
            raise ValueError("Use Remove to delete a directive.")
        new = [record.indent + x.lstrip() + newline for x in value.splitlines()]
        self._update(self.lines[:record.start]+new+self.lines[record.end:])
    def remove(self, record):
        self._update(self.lines[:record.start]+self.lines[record.end:])
    def add(self, scope, value):
        value = value.strip("\r\n")
        if not value.strip():
            raise ValueError("Enter a directive.")
        if scope and scope not in self.blocks:
            raise ValueError("Block no longer exists; select it again.")
        index = self.blocks[scope].close if scope else len(self.lines)
        indent = self.blocks[scope].indent + "    " if scope else ""
        lines = self.lines[:]
        if index and not lines[index-1].endswith(("\n","\r")):
            lines[index-1]+="\n"
        lines[index:index] = [indent+x+"\n" for x in value.splitlines()]
        self._update(lines)
    def matching(self,scope,prefix):
        pat=re.compile(r"^"+r"\s+".join(re.escape(x) for x in prefix.split())+r"(?:\s+|$)")
        result=[r for r in self.records if r.scope==scope and pat.match(r.text)]
        if prefix=="tiling_drag":
            result=[r for r in result if not re.match(r"^tiling_drag\s+swap_modifier(?:\s|$)",r.text)]
        return result
    def set_value(self, scope, prefix, value):
        matches=self.matching(scope,prefix)
        if matches:
            self.replace(matches[-1], prefix+" "+value)
        else:
            self.add(scope,prefix+" "+value)
    def get(self, scope, prefix):
        matches=self.matching(scope,prefix)
        pat=re.compile(r"^"+r"\s+".join(re.escape(x) for x in prefix.split())+r"(?:\s+|$)")
        return pat.sub("",matches[-1].text,count=1).strip() if matches else ""
    def scope_name(self, scope):
        return " / ".join(scope) if scope else "Global"
    def configure_wallpaper(self, mode):
        if mode not in ("fill","scale","center","tile","max"):
            raise ValueError("Unsupported wallpaper mode.")
        marker="# NIGHTWIRE CONTROL CENTER WALLPAPER"
        command=f"feh --no-fehbg --bg-{mode} ~/.config/nightwire/gui/wallpaper.png"
        lines=self.lines[:]
        for i,line in enumerate(lines):
            if line.strip()==marker:
                if i+1<len(lines) and lines[i+1].lstrip().startswith("exec_always "):
                    old=lines[i+1]
                    prefix="exec_always --no-startup-id "
                    if "$nw/bin/session && " in old:
                        prefix+="$nw/bin/session && "
                    lines[i+1]=prefix+command+"\n"
                    self._update(lines)
                    return
        for r in self.records:
            if r.scope==() and r.text=="exec_always --no-startup-id $nw/bin/session":
                lines[r.start:r.end]=[marker+"\n","exec_always --no-startup-id $nw/bin/session && "+command+"\n"]
                self._update(lines)
                return
        self.add((),marker+"\nexec_always --no-startup-id "+command)

def split_criteria(value):
    if not value.startswith("["):return None
    quoted=False
    escaped=False
    for i,ch in enumerate(value[1:],1):
        if escaped:escaped=False;continue
        if ch=="\\":escaped=True;continue
        if ch=='"':quoted=not quoted;continue
        if ch=="]" and not quoted:return value[:i+1],value[i+1:].strip()
    return None

def local_path(path):
    path=Path(path).expanduser().absolute()
    # Refuse symlink entry or path escaping the user's home.
    if path.is_symlink() or HOME.resolve() not in path.resolve().parents:
        raise ValueError("Only ordinary files inside your home directory may be edited.")
    if path.exists() and not path.is_file():
        raise ValueError(f"Not a regular file: {path}")
    return path

def read_bytes(path):
    return path.read_bytes() if path.exists() else None

def ipc(kind, payload=None):
    args=["i3-msg","-t",kind]
    if payload is not None:
        args.append(payload)
    proc=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=6)
    if proc.returncode:
        raise RuntimeError(proc.stdout.strip() or "Unable to reach running i3.")
    try: data=json.loads(proc.stdout)
    except ValueError: return proc.stdout
    if isinstance(data,list) and any(isinstance(x,dict) and x.get("success") is False for x in data):
        raise RuntimeError(json.dumps(data,indent=2))
    return data

def discover():
    try:
        data=ipc("get_version")
        path=data.get("loaded_config_file_name")
        if path:
            p=Path(path).expanduser().absolute()
            if HOME.resolve() in p.resolve().parents and p.is_file():
                return p
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError,AttributeError):
        pass
    legacy=HOME/".i3/config"
    xdg=Path(os.environ.get("XDG_CONFIG_HOME", str(HOME/".config")))/"i3/config"
    return legacy if legacy.exists() and not xdg.exists() else xdg

def include_files(doc, parent):
    """Enumerate simple include paths and glob patterns, without evaluating shell code."""
    result=[]
    for r in doc.records:
        if r.scope or r.directive!="include":
            continue
        if "$(" in r.value or "`" in r.value:
            continue
        try: parts=shlex.split(r.value)
        except ValueError: continue
        for p in parts:
            pattern=os.path.expanduser(os.path.expandvars(p))
            if not os.path.isabs(pattern):
                pattern=str(parent/pattern)
            for item in sorted(glob.glob(pattern)):
                f=Path(item).absolute()
                if f.is_file() and f not in result:
                    result.append(f)
    return result

def native_validate(path):
    if not shutil.which("i3"):
        raise RuntimeError("i3 was not found in PATH. Install i3 before saving active configuration.")
    proc=subprocess.run(["i3","-C","-c",str(path)],cwd=path.parent,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=30)
    output=proc.stdout.strip()
    # Some releases print ERROR lines even when the exit status is zero.
    if proc.returncode or re.search(r"(^|\s)ERROR:",output,re.M):
        raise RuntimeError(output or f"i3 rejected the configuration (exit {proc.returncode}).")
    return output or "i3 configuration validation passed."

def validate_draft(path, content):
    path=local_path(path)
    if not path.parent.is_dir():
        raise RuntimeError("Configuration directory does not exist yet. Save & validate will create it.")
    fd,name=tempfile.mkstemp(prefix=".nightwire-check-",dir=path.parent)
    candidate=Path(name)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(content)
        return native_validate(candidate)
    finally:
        candidate.unlink(missing_ok=True)

def write_atomic(path,data,mode=None):
    path=local_path(path)
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=".nightwire-write-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if mode is None:
            mode=stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
        os.chmod(name,mode)
        os.replace(name,path)
    finally:
        if os.path.exists(name): os.unlink(name)

def snapshot(root, originals):
    BACKUPS.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix=datetime.datetime.now().strftime("%Y%m%d-%H%M%S-"),dir=BACKUPS))
    items=[]
    for i,(path,data) in enumerate(originals.items()):
        name=f"file-{i}"
        mode=stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
        if data is not None: (folder/name).write_bytes(data)
        items.append({"path":str(path),"file":name,"existed":data is not None,"mode":mode})
    (folder/"manifest.json").write_text(json.dumps({"root":str(root),"files":items},indent=2))
    return folder

def commit(root, edits, expected, allow_missing_root=False):
    """Write only after explicit Save; validate the real root and restore on error.
    Includes are validated in place, because relative paths and variables matter.
    Returns backup path and validation output; never sends an IPC command.
    """
    root=local_path(root)
    edits={local_path(p):v for p,v in edits.items()}
    originals={p:read_bytes(p) for p in edits}
    for p,old in originals.items():
        if old!=expected.get(p):
            raise RuntimeError(f"File changed on disk since it was opened: {p}. Reopen it before saving.")
    if not shutil.which("i3"):
        raise RuntimeError("i3 is missing; no files were changed.")
    if not edits:
        return None,native_validate(root)
    backup=snapshot(root,originals)
    modes={p:stat.S_IMODE(p.stat().st_mode) if p.exists() else 0o600 for p in edits}
    done=[]
    try:
        for p,data in edits.items():
            # Check again immediately before writing; do not clobber concurrent changes.
            if read_bytes(p)!=originals[p]:
                raise RuntimeError(f"File changed during save: {p}")
            write_atomic(p,data,modes[p])
            done.append(p)
        if root.exists():
            output=native_validate(root)
        elif allow_missing_root:
            output="Restored absence of prior config."
        else:
            raise RuntimeError("Root configuration does not exist.")
        return backup,output
    except Exception as err:
        failures=[]
        for p in reversed(done):
            try:
                if read_bytes(p)!=edits[p]:
                    failures.append(f"{p} changed during validation; not overwritten")
                    continue
                write_atomic(p,originals[p],modes[p])
            except Exception as exc: failures.append(f"{p}: {exc}")
        message=f"Save rejected; {'rollback needs attention' if failures else 'original file(s) restored'}.\nBackup: {backup}\n{err}"
        if failures: message+="\n"+"\n".join(failures)
        raise RuntimeError(message) from err

def restore_snapshot(folder):
    folder=Path(folder)
    if BACKUPS.resolve() not in folder.resolve().parents:
        raise ValueError("Choose a Control Center backup directory.")
    meta=json.loads((folder/"manifest.json").read_text())
    root=local_path(meta["root"])
    edits={}
    for entry in meta["files"]:
        p=local_path(entry["path"])
        name=entry["file"]
        if not re.fullmatch(r"file-\d+",name):
            raise ValueError("Invalid backup manifest.")
        edits[p]=(folder/name).read_bytes() if entry["existed"] else None
    expected={p:read_bytes(p) for p in edits}
    return root,commit(root,edits,expected,allow_missing_root=True)

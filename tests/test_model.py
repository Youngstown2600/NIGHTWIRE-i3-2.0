import os,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"gui"))
import model as M

FIXTURE='''# preserve comment \\
set $mod Mod4
set $ws1 "1:TERM"
font\t pango:DejaVu Sans Mono 10
unknown_new_directive keep.this
exec echo '{foo}'
for_window [class="x[ab]"] floating enable
bindsym $mod+t \\
  exec xterm
mode "RESIZE" {
    bindsym h resize shrink width 10 px
    bindsym Escape mode "default"
}
bar {
    id first
    colors {
        background #0c1217
    }
}
bar {
    id second
    position bottom
}
tiling_drag swap_modifier Shift
tiling_drag titlebar
'''
class ModelTests(unittest.TestCase):
    def test_roundtrip(self):
        d=M.Document(FIXTURE)
        self.assertEqual(d.text,FIXTURE)
        self.assertEqual(len(d.blocks),4)
        self.assertEqual(d.get((),"font"),"pango:DejaVu Sans Mono 10")
        self.assertEqual(d.get((),"tiling_drag"),"titlebar")
        self.assertEqual(d.get((),"tiling_drag swap_modifier"),"Shift")
        d.set_value((),"tiling_drag","modifier titlebar")
        self.assertIn("tiling_drag swap_modifier Shift",d.text)
        self.assertIn("unknown_new_directive keep.this",d.text)
        self.assertIn("# preserve comment",d.text)
        self.assertIn("exec echo '{foo}'",d.text)
        self.assertIn('bindsym $mod+t \\\n  exec xterm',d.text)
        self.assertEqual(M.split_criteria('[class="x[ab]"] floating enable'),('[class="x[ab]"]','floating enable'))
    def test_nested_edit(self):
        d=M.Document(FIXTURE)
        bars=[k for k,v in d.blocks.items() if v.header=="bar"]
        d.set_value(bars[1],"position","top")
        self.assertIn("id second\n    position top",d.text)
        self.assertIn("id first\n    colors",d.text)
        self.assertIn("background #0c1217",d.text)
    def test_wallpaper(self):
        d=M.Document("exec_always --no-startup-id $nw/bin/session\n")
        d.configure_wallpaper("fill")
        d.configure_wallpaper("center")
        self.assertEqual(d.text.count("NIGHTWIRE CONTROL CENTER WALLPAPER"),1)
        self.assertIn("$nw/bin/session && feh --no-fehbg --bg-center",d.text)
    def test_include_glob(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);(p/"part.conf").write_text("font x\n")
            d=M.Document('include *.conf\ninclude `echo ignored`\n')
            self.assertEqual(M.include_files(d,p),[p/"part.conf"])

class Transaction(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.home=Path(self.tmp.name)
        self.oldhome=M.HOME;self.oldbackup=M.BACKUPS;self.oldpath=os.environ.get("PATH","")
        M.HOME=self.home;M.BACKUPS=self.home/"snapshots"
        bin=self.home/"bin";bin.mkdir()
        mock=bin/"i3"
        mock.write_text('#!/bin/sh\nif grep -q INVALID "$3"; then echo "ERROR: invalid"; exit 1; fi\nif [ -f "$(dirname "$3")/part.conf" ] && grep -q INVALID "$(dirname "$3")/part.conf"; then echo "ERROR: invalid include"; exit 1; fi\nexit 0\n')
        mock.chmod(0o755);os.environ["PATH"]=str(bin)+":"+self.oldpath
        self.root=self.home/"config";self.root.write_bytes(b"font good\ninclude part.conf\n")
        self.part=self.home/"part.conf";self.part.write_bytes(b"set $foo bar\n")
    def tearDown(self):
        M.HOME=self.oldhome;M.BACKUPS=self.oldbackup;os.environ["PATH"]=self.oldpath;self.tmp.cleanup()
    def test_success_restore(self):
        before=self.root.read_bytes()
        backup,_=M.commit(self.root,{self.root:b"font new\n"},{self.root:before})
        self.assertEqual(self.root.read_bytes(),b"font new\n")
        M.restore_snapshot(backup)
        self.assertEqual(self.root.read_bytes(),before)
    def test_bad_rollback(self):
        before=self.root.read_bytes();p=self.part.read_bytes()
        with self.assertRaisesRegex(RuntimeError,"restored"):
            M.commit(self.root,{self.root:b"font new\n",self.part:b"INVALID\n"},{self.root:before,self.part:p})
        self.assertEqual(self.root.read_bytes(),before)
        self.assertEqual(self.part.read_bytes(),p)
    def test_external_conflict(self):
        before=self.root.read_bytes();self.root.write_bytes(b"changed externally\n")
        with self.assertRaisesRegex(RuntimeError,"changed on disk"):
            M.commit(self.root,{self.root:b"new\n"},{self.root:before})
        self.assertEqual(self.root.read_bytes(),b"changed externally\n")
    def test_validate_only(self):
        before=self.root.read_bytes()
        with self.assertRaises(RuntimeError):M.validate_draft(self.root,b"INVALID")
        self.assertEqual(self.root.read_bytes(),before)
    def test_validate_nonexistent(self):
        p=self.home/"new"
        M.commit(p,{p:b"font good\n"},{p:None})
        self.assertTrue(p.exists())
    def test_symlink_rejected(self):
        p=self.home/"link";p.symlink_to(self.root)
        with self.assertRaises(ValueError):M.local_path(p)
if __name__=="__main__":unittest.main()

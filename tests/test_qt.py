"""Real Qt Widgets smoke test, with a mock user home/native validator."""
import os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"gui"))
from PyQt5 import QtWidgets as W, QtCore as C
import control_center as CC, model as M
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as temp:
    h=Path(temp)
    M.HOME=h;M.BASE=h/".config/nightwire";M.WALLPAPER=M.BASE/"gui/wallpaper.png";M.BACKUPS=h/".local/state/nightwire/control-center"
    p=h/".config/i3/config";p.parent.mkdir(parents=True);before=(root/"config").read_text();p.write_text(before)
    app=W.QApplication([]);app.setStyle("Fusion");app.setStyleSheet(CC.STYLE)
    center=CC.Center(p);center.show();app.processEvents()
    for i,name in enumerate(center.NAV):
        center.nav.setCurrentRow(i);app.processEvents()
        assert center.page.isVisible(),name
        print("PASS rendered:",name)
    # Actual GUI editing through the general settings dialog.
    center.nav.setCurrentRow(0);app.processEvents()
    table=center.page.findChild(W.QTableWidget);table.selectRow(0)
    def choose_font():
        d=app.activeModalWidget();assert isinstance(d,W.QDialog)
        d.findChild(W.QComboBox).setEditText("pango:DejaVu Sans Mono 12");d.accept()
    C.QTimer.singleShot(50,choose_font)
    next(b for b in center.page.findChildren(W.QPushButton) if b.text()=="Edit selected…").click()
    assert center.doc.get((),"font")=="pango:DejaVu Sans Mono 12"
    # Actual binding editor.
    center.nav.setCurrentRow(1);app.processEvents()
    def add_binding():
        d=app.activeModalWidget();assert isinstance(d,CC.BindingDialog)
        d.key.setText("$mod+F12");d.command.setPlainText("exec xterm");d.accept()
    C.QTimer.singleShot(50,add_binding)
    next(b for b in center.page.findChildren(W.QPushButton) if b.text()=="Add…").click()
    assert "bindsym $mod+F12 exec xterm" in center.doc.text
    # Raw source roundtrip / navigation.
    center.nav.setCurrentRow(9);app.processEvents()
    center.raw.appendPlainText("# test custom directive retained")
    center.nav.setCurrentRow(0);app.processEvents()
    assert "# test custom directive retained" in center.doc.text
    assert center.dirty()
    print("PASS real Qt settings and binding edits, source synchronization")
    # Capture clean GUI screenshots, if requested by the test runner.
    if "--preview" in sys.argv:
        center.load_root(p,initial=True);center.nav.setCurrentRow(0);app.processEvents();center.grab().save(str(root/"CONTROL-CENTER-Preview.png"))
        center.nav.setCurrentRow(1);app.processEvents();center.grab().save(str(root/"CONTROL-CENTER-Keybindings.png"))
        center.nav.setCurrentRow(8);app.processEvents();center.grab().save(str(root/"CONTROL-CENTER-Directives.png"))
    center.entries[p].original=center.entries[p].bytes
    center.close();app.processEvents()

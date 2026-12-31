#!/usr/bin/env python3
"""NIGHTWIRE Control Center — native Qt Widgets i3 configuration workbench."""
import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W
import model as M
from catalog import GENERAL, BAR, CLIENT_COLORS, BAR_COLORS, COMMANDS

ROOT=Path(__file__).resolve().parent
ACCENT="#44e4a6"
STYLE="""
QWidget { background:#111a20; color:#e0eef0; font-family:"DejaVu Sans"; font-size:10pt; }
QMainWindow,QDialog {background:#10181c;}
QLabel#brand {font-size:18pt;font-weight:700;color:#44e4a6;}
QLabel#section {font-size:17pt;font-weight:600;color:#edf7f7;}
QLabel#hint {color:#92a8b0;}
QLabel#pill {color:#44e4a6; padding:5px 10px; border:1px solid #28594d;border-radius:5px;background:#162a27;}
QListWidget#nav {background:#0c1217;border:0;padding:8px;outline:0;}
QListWidget#nav::item {padding:12px 13px;margin:2px;border-radius:5px;color:#a5b9bf;}
QListWidget#nav::item:selected {background:#1e3a38;color:#76f1be;}
QPushButton {background:#1b292f;border:1px solid #30434b;border-radius:5px;padding:7px 12px;font-weight:500;}
QPushButton:hover {background:#253e42;border-color:#44e4a6;}
QPushButton:disabled {color:#61757a;background:#172126;border-color:#24333a;}
QPushButton#primary {background:#44e4a6;color:#0c1816;border-color:#44e4a6;font-weight:700;}
QLineEdit,QComboBox,QPlainTextEdit,QTextEdit,QTableWidget,QTreeWidget,QSpinBox {background:#0d151a;border:1px solid #30434b;border-radius:4px;selection-background-color:#24544b;selection-color:#e5f6f1;padding:5px;}
QTableWidget {gridline-color:#233239;alternate-background-color:#141f24;padding:0;}
QHeaderView::section {background:#1a2a30;color:#a4b7bc;border:0;border-bottom:1px solid #30434b;padding:9px 6px;font-weight:600;}
QTableWidget::item {padding:5px;}
QTableWidget::item:selected {background:#24453e;}
QScrollBar:vertical {width:12px;background:#10181c;}
QScrollBar::handle:vertical {background:#344d54;min-height:25px;border-radius:5px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QTabBar::tab {padding:9px 17px;background:#152329;color:#a4b7bc;}
QTabBar::tab:selected {background:#203936;color:#44e4a6;}
QGroupBox {border:1px solid #30434b;border-radius:6px;margin-top:15px;padding:12px;}
QGroupBox::title {subcontrol-origin:margin;left:9px;padding:0 5px;color:#a4b7bc;}
QStatusBar {background:#0c1217;color:#a4b7bc;}
QSplitter::handle {background:#233239;width:1px;}
"""

def button(text,fn,primary=False):
    b=W.QPushButton(text)
    if primary:b.setObjectName("primary")
    b.clicked.connect(fn)
    return b

def label(text,kind=""):
    x=W.QLabel(text)
    if kind:x.setObjectName(kind)
    x.setWordWrap(True)
    return x

def heading(layout,title,hint=""):
    layout.addWidget(label(title,"section"))
    if hint:layout.addWidget(label(hint,"hint"))

def row(layout,*widgets):
    r=W.QHBoxLayout()
    r.setSpacing(8)
    for w in widgets:
        if w is None:r.addStretch(1)
        elif isinstance(w,W.QWidget):r.addWidget(w)
        else:r.addLayout(w)
    layout.addLayout(r)
    return r

def table(headers, widths=None):
    t=W.QTableWidget(0,len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.setAlternatingRowColors(True)
    t.setSelectionBehavior(W.QAbstractItemView.SelectRows)
    t.setSelectionMode(W.QAbstractItemView.SingleSelection)
    t.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
    t.setWordWrap(False)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(34)
    h=t.horizontalHeader()
    h.setStretchLastSection(True)
    if widths:
        for i,w in enumerate(widths):
            if i<len(headers)-1:t.setColumnWidth(i,w)
    return t

def fill(t,rows):
    t.setRowCount(len(rows))
    for i,values in enumerate(rows):
        for j,v in enumerate(values):
            item=W.QTableWidgetItem(str(v))
            item.setToolTip(str(v))
            t.setItem(i,j,item)

def selected(t):
    idx=t.currentRow()
    if idx<0:raise ValueError("Select a row first.")
    return idx

def dialog_buttons(layout,d):
    bb=W.QDialogButtonBox(W.QDialogButtonBox.Ok|W.QDialogButtonBox.Cancel)
    bb.accepted.connect(d.accept);bb.rejected.connect(d.reject)
    layout.addWidget(bb)

def quote(s):
    return '"'+s.replace("\\","\\\\").replace('"','\\"')+'"'

@dataclass
class Entry:
    path:Path
    original:object
    doc:M.Document
    @property
    def bytes(self):return self.doc.text.encode("utf-8")
    @property
    def dirty(self):return self.original!=self.bytes

class Capture(W.QDialog):
    def __init__(self,parent):
        super().__init__(parent)
        self.setWindowTitle("Capture key combination")
        self.setModal(True); self.resize(420,170)
        self.result_key=""
        l=W.QVBoxLayout(self)
        heading(l,"Press a shortcut","Use modifiers and a key. Escape without modifiers cancels. Capture is a suggestion; use the text field for exact X11 keysyms.")
        cancel=button("Cancel",self.reject);cancel.setFocusPolicy(C.Qt.NoFocus);l.addWidget(cancel);self.setFocusPolicy(C.Qt.StrongFocus);self.setFocus()
    def keyPressEvent(self,e):
        key=e.key()
        if key in (C.Qt.Key_Shift,C.Qt.Key_Control,C.Qt.Key_Meta,C.Qt.Key_Alt,C.Qt.Key_AltGr):
            return
        if key==C.Qt.Key_Escape and not e.modifiers():
            self.reject();return
        mods=[]
        for bit,name in ((C.Qt.MetaModifier,"Mod4"),(C.Qt.AltModifier,"Mod1"),(C.Qt.ControlModifier,"Control"),(C.Qt.ShiftModifier,"Shift")):
            if e.modifiers()&bit:mods.append(name)
        special={C.Qt.Key_Return:"Return",C.Qt.Key_Enter:"KP_Enter",C.Qt.Key_Escape:"Escape",C.Qt.Key_Backspace:"BackSpace",C.Qt.Key_Delete:"Delete",C.Qt.Key_Tab:"Tab",C.Qt.Key_Backtab:"Tab",C.Qt.Key_Space:"space",C.Qt.Key_Left:"Left",C.Qt.Key_Right:"Right",C.Qt.Key_Up:"Up",C.Qt.Key_Down:"Down",C.Qt.Key_Home:"Home",C.Qt.Key_End:"End",C.Qt.Key_PageUp:"Prior",C.Qt.Key_PageDown:"Next",C.Qt.Key_Print:"Print",C.Qt.Key_Insert:"Insert",C.Qt.Key_Minus:"minus",C.Qt.Key_Equal:"equal",C.Qt.Key_Plus:"plus",C.Qt.Key_Semicolon:"semicolon",C.Qt.Key_Comma:"comma",C.Qt.Key_Period:"period",C.Qt.Key_Slash:"slash"}
        if key in special:name=special[key]
        elif C.Qt.Key_A<=key<=C.Qt.Key_Z:name=chr(key).lower()
        elif C.Qt.Key_0<=key<=C.Qt.Key_9:name=chr(key)
        elif C.Qt.Key_F1<=key<=C.Qt.Key_F35:name=f"F{key-C.Qt.Key_F1+1}"
        else:name=G.QKeySequence(key).toString(G.QKeySequence.PortableText)
        if name:
            self.result_key="+".join(mods+[name]); self.accept()

class BindingDialog(W.QDialog):
    def __init__(self,parent,doc,record=None,scope=()):
        super().__init__(parent)
        self.setWindowTitle("Key or mouse binding")
        self.resize(640,420)
        l=W.QVBoxLayout(self)
        heading(l,"Configure binding","A binding can invoke any i3 command, execute an application, use a variable, or enter a named mode.")
        self.scope=W.QComboBox()
        self.scope.addItem("Global",())
        for s,b in doc.blocks.items():
            if b.header.startswith(("mode ","bar")):self.scope.addItem(doc.scope_name(s),s)
        if record:scope=record.scope
        ix=self.scope.findData(scope);self.scope.setCurrentIndex(max(0,ix))
        self.kind=W.QComboBox();self.kind.addItems(["bindsym","bindcode"])
        self.flags=W.QLineEdit();self.flags.setPlaceholderText("Optional flags, e.g. --release --whole-window")
        self.key=W.QLineEdit();self.key.setPlaceholderText("$mod+Return, button1, or keycode")
        self.command=W.QPlainTextEdit();self.command.setPlaceholderText("exec --no-startup-id xterm")
        if record:
            self.kind.setCurrentText(record.directive)
            # Keep all command text verbatim; only split leading flags/key.
            match=re.match(r"^((?:--\S+\s+)*)((?:\S+))\s+(.*)$",record.value,re.S)
            if match:
                self.flags.setText(match.group(1).strip());self.key.setText(match.group(2));self.command.setPlainText(match.group(3))
            else:self.command.setPlainText(record.value)
        f=W.QFormLayout();f.addRow("Scope",self.scope);f.addRow("Binding type",self.kind);f.addRow("Flags",self.flags)
        rr=W.QHBoxLayout();rr.addWidget(self.key);rr.addWidget(button("Capture…",self.capture))
        f.addRow("Key / button",rr)
        suggestions=W.QComboBox();suggestions.addItem("Choose a command example…");suggestions.addItems(COMMANDS)
        suggestions.activated[str].connect(lambda s:self.command.setPlainText(s) if s in COMMANDS else None)
        f.addRow("Command examples",suggestions);f.addRow("Action",self.command);l.addLayout(f)
        dialog_buttons(l,self)
    def capture(self):
        d=Capture(self)
        if d.exec_()==W.QDialog.Accepted:
            self.kind.setCurrentText("bindsym")
            self.key.setText(d.result_key)
    def accept(self):
        if not self.key.text().strip() or not self.command.toPlainText().strip():
            W.QMessageBox.warning(self,"Incomplete binding","Enter a key and an action.");return
        if "\n" in self.command.toPlainText():
            W.QMessageBox.warning(self,"One logical command","Use a single-line action here, or edit a multiline command in Source.");return
        super().accept()
    def result_data(self):
        return self.scope.currentData(), " ".join(x for x in [self.kind.currentText(),self.flags.text().strip(),self.key.text().strip(),self.command.toPlainText().strip()] if x)

class RuleDialog(W.QDialog):
    def __init__(self,parent,record=None):
        super().__init__(parent);self.resize(610,330);self.setWindowTitle("Window rule")
        l=W.QVBoxLayout(self);heading(l,"Window matching rule","Use i3 criteria and regular expressions. Existing criteria and commands are kept as written.")
        self.kind=W.QComboBox();self.kind.addItems(["assign","for_window","no_focus"])
        self.criteria=W.QLineEdit();self.criteria.setPlaceholderText('[class="(?i)^wireshark$"]')
        self.action=W.QLineEdit();self.action.setPlaceholderText('workspace "4:NET" or floating enable')
        if record:
            self.kind.setCurrentText(record.directive)
            parts=M.split_criteria(record.value)
            if parts:self.criteria.setText(parts[0]);self.action.setText(parts[1])
            else:self.criteria.setText(record.value)
        f=W.QFormLayout();f.addRow("Rule",self.kind);f.addRow("Criteria",self.criteria);f.addRow("Target / action",self.action);l.addLayout(f)
        l.addWidget(label('Examples: [class="Firefox"], [window_type="dialog"], [instance="nightwire-scratch"]. For no_focus leave action blank.',"hint"))
        dialog_buttons(l,self)
    def accept(self):
        if not self.criteria.text().strip().startswith("[") or not self.criteria.text().strip().endswith("]"):
            W.QMessageBox.warning(self,"Incomplete","Criteria must be enclosed in square brackets.");return
        if self.kind.currentText()!="no_focus" and not self.action.text().strip():
            W.QMessageBox.warning(self,"Incomplete","Enter a target or action.");return
        super().accept()
    def result_text(self):
        return " ".join(x for x in (self.kind.currentText(),self.criteria.text().strip(),self.action.text().strip() if self.kind.currentText()!="no_focus" else "") if x)

class Syntax(G.QSyntaxHighlighter):
    def highlightBlock(self,text):
        if text.lstrip().startswith("#"):
            fmt=G.QTextCharFormat();fmt.setForeground(G.QColor("#6f8a95"));self.setFormat(0,len(text),fmt);return
        match=re.match(r"\s*(\S+)",text)
        if match:
            fmt=G.QTextCharFormat();fmt.setForeground(G.QColor(ACCENT));fmt.setFontWeight(G.QFont.Bold);self.setFormat(match.start(1),len(match.group(1)),fmt)
        for match in re.finditer(r'"(?:\\.|[^"\\])*"|#[0-9a-fA-F]{6,8}\b|\$[\w-]+',text):
            fmt=G.QTextCharFormat();fmt.setForeground(G.QColor("#54c8e8" if match.group().startswith("$") else "#ffb45e"));self.setFormat(match.start(),len(match.group()),fmt)

class Center(W.QMainWindow):
    NAV=["General","Keybindings","Workspaces","Window Rules","Appearance","i3bar","Startup & Includes","Variables & Resources","All Directives","Source Editor","Live Session","Backups & Restore"]
    def __init__(self,path=None):
        super().__init__();self.setWindowTitle("NIGHTWIRE Control Center 2.0");self.resize(1240,805);self.setMinimumSize(850,580)
        self.entries={};self.root_path=None;self.active=None;self.extra={};self.extra_original={};self.page=None;self.raw=None;self.suspend=False;self.bar_index=0
        central=W.QWidget();self.setCentralWidget(central);main=W.QVBoxLayout(central);main.setContentsMargins(16,12,16,10);main.setSpacing(10)
        head=W.QHBoxLayout()
        brand=label("NIGHTWIRE","brand");head.addWidget(brand)
        subtitle=label("CONTROL CENTER  /  i3", "hint");subtitle.setWordWrap(False);head.addWidget(subtitle);head.addStretch()
        self.badge=label("LOCAL CONFIGURATION","pill");self.badge.setWordWrap(False);head.addWidget(self.badge)
        main.addLayout(head)
        self.file_combo=W.QComboBox();self.file_combo.setSizeAdjustPolicy(W.QComboBox.AdjustToMinimumContentsLengthWithIcon);self.file_combo.setMinimumContentsLength(30)
        self.file_combo.currentIndexChanged.connect(self.select_entry)
        rr=row(main,label("File","hint"),self.file_combo,button("Open root…",self.open_root_dialog),button("Open include…",self.open_include),None)
        rr.setStretch(1,1)
        split=W.QSplitter(C.Qt.Horizontal);main.addWidget(split,1)
        self.nav=W.QListWidget();self.nav.setObjectName("nav");self.nav.addItems(self.NAV);self.nav.setMinimumWidth(190);self.nav.setMaximumWidth(235)
        split.addWidget(self.nav)
        self.frame=W.QWidget();self.frame_layout=W.QVBoxLayout(self.frame);self.frame_layout.setContentsMargins(19,9,5,6);split.addWidget(self.frame);split.setStretchFactor(1,1)
        self.nav.currentRowChanged.connect(self.refresh)
        self.info=label("Ready","hint")
        r=row(main,self.info,None,button("Validate draft",self.validate),button("Save",lambda:self.save(False)),button("Save && Reload",lambda:self.save(True),True))
        r.setStretch(0,1)
        self.statusBar().showMessage("No settings are applied until you save.")
        self.load_root(path or M.discover(),initial=True)
        self.nav.setCurrentRow(0)
        W.QShortcut(G.QKeySequence("Ctrl+S"),self,activated=lambda:self.save(False))
        W.QShortcut(G.QKeySequence("Ctrl+Shift+S"),self,activated=lambda:self.save(True))
    @property
    def entry(self):return self.entries[self.active]
    @property
    def doc(self):return self.entry.doc
    def safe(self,fn):
        try:return fn()
        except Exception as exc:
            W.QMessageBox.critical(self,"NIGHTWIRE",str(exc))
    def dirty(self):
        return any(e.dirty for e in self.entries.values()) or bool(self.extra)
    def update_state(self):
        if not self.root_path:return
        n=sum(e.dirty for e in self.entries.values())+len(self.extra)
        self.info.setText(f"{n} unsaved file(s)  ·  {len(self.doc.records)} directives" if n else f"Saved state  ·  {len(self.doc.records)} directives")
        self.badge.setText("UNSAVED CHANGES" if n else "LOCAL CONFIGURATION")
    def confirm_discard(self):
        return not self.dirty() or W.QMessageBox.question(self,"Discard edits?","There are unsaved edits. Discard them?",W.QMessageBox.Yes|W.QMessageBox.No)==W.QMessageBox.Yes
    def add_entry(self,path,seed=None):
        path=M.local_path(path)
        if path not in self.entries:
            data=M.read_bytes(path)
            if data is None and seed is None:raise ValueError(f"File does not exist: {path}")
            text=(data.decode("utf-8") if data is not None else seed)
            self.entries[path]=Entry(path,data,M.Document(text))
        return path
    def load_root(self,path,initial=False):
        if not initial and not self.confirm_discard():return
        path=M.local_path(path)
        original=M.read_bytes(path)
        # Seed only an absent user config. A new one remains a draft until saved.
        if original is None:
            system=next((p for p in (Path("/etc/i3/config"),Path("/usr/local/etc/i3/config")) if p.is_file()),None)
            seed=system.read_text() if system else (ROOT/"default-config").read_text()
        else:seed=original.decode("utf-8")
        self.entries={path:Entry(path,original,M.Document(seed))}
        self.root_path=path;self.active=path;self.extra={};self.extra_original={}
        self.sync_combo();self.refresh();self.update_state()
    def sync_combo(self):
        self.suspend=True
        self.file_combo.clear()
        for p in self.entries:self.file_combo.addItem(("MAIN   " if p==self.root_path else "INCLUDE   ")+("~/" + str(p.relative_to(M.HOME)) if M.HOME in p.parents else str(p)),str(p))
        self.file_combo.setCurrentIndex(list(self.entries).index(self.active))
        self.suspend=False
    def select_entry(self,index):
        if self.suspend or index<0:return
        self.active=Path(self.file_combo.currentData());self.refresh();self.update_state()
    def open_root_dialog(self):
        path,_=W.QFileDialog.getOpenFileName(self,"Open main i3 configuration",str(self.root_path.parent))
        if path:self.safe(lambda:self.load_root(path))
    def open_include(self):
        path,_=W.QFileDialog.getOpenFileName(self,"Open included i3 configuration",str(self.active.parent))
        if path:self.safe(lambda:self.switch_to(path))
    def switch_to(self,path):
        p=self.add_entry(path)
        self.active=p;self.sync_combo();self.refresh();self.update_state()
    def refresh(self,*args):
        if not self.root_path:return
        idx=max(0,self.nav.currentRow())
        if self.page:
            self.frame_layout.removeWidget(self.page);self.page.hide();self.page.setParent(None);self.page.deleteLater()
        self.raw=None
        self.page=W.QWidget();self.frame_layout.addWidget(self.page)
        l=W.QVBoxLayout(self.page);l.setContentsMargins(0,0,0,0);l.setSpacing(11)
        funcs=[self.general,self.keybindings,self.workspaces,self.rules,self.appearance,self.bar,self.startup,self.variables,self.all_directives,self.source,self.live,self.backups]
        funcs[idx](l)
        self.update_state()
    def change(self,fn):
        self.safe(fn);self.refresh();self.update_state()
    def edit_record(self,record=None,default="",scope=(),scope_options=True):
        d=W.QDialog(self);d.resize(680,350);d.setWindowTitle("Edit directive" if record else "Add directive or block")
        l=W.QVBoxLayout(d);heading(l,"i3 directive","Enter complete i3 syntax. Comments, variables, regex criteria and unknown directives are allowed.")
        cb=W.QComboBox();cb.addItem("Global",())
        if scope_options:
            for s in self.doc.blocks:cb.addItem(self.doc.scope_name(s),s)
        cb.setCurrentIndex(max(0,cb.findData(record.scope if record else scope)))
        l.addWidget(cb);edit=W.QPlainTextEdit(record.text if record else default);edit.setFont(G.QFont("DejaVu Sans Mono",10));l.addWidget(edit,1);dialog_buttons(l,d)
        if d.exec_()!=W.QDialog.Accepted:return
        val=edit.toPlainText();dest=cb.currentData()
        def apply():
            if not val.strip():raise ValueError("Enter a directive.")
            if record and dest==record.scope:self.doc.replace(record,val)
            elif record:
                # Insert before removing the old record only if scopes are stable;
                # moving is instead explicit via remove/add to preserve block identity.
                raise ValueError("To move a directive between blocks, add it in the destination then remove the original.")
            else:self.doc.add(dest,val)
        self.change(apply)
    def remove_record(self,r):
        if W.QMessageBox.question(self,"Remove directive?",r.text,W.QMessageBox.Yes|W.QMessageBox.No)==W.QMessageBox.Yes:self.change(lambda:self.doc.remove(r))
    def record_view(self,l,records,default="",custom_add=None,custom_edit=None,search=True,scope=(),extra_buttons=()):
        t=table(["Line","Scope","Directive","Value"],[60,210,135])
        filtered=list(records)
        field=W.QLineEdit();field.setPlaceholderText("Filter by directive, scope, value…")
        def populate():
            nonlocal filtered
            term=field.text().casefold()
            filtered=[r for r in records if term in (r.text+" "+self.doc.scope_name(r.scope)).casefold()]
            fill(t,[(r.start+1,self.doc.scope_name(r.scope),r.directive,r.value) for r in filtered])
        field.textChanged.connect(populate)
        get=lambda:filtered[selected(t)]
        def edit():self.safe(lambda:(custom_edit or self.edit_record)(get()))
        def add():(custom_add or (lambda:self.edit_record(default=default,scope=scope)))()
        controls=[button("Add…",add),button("Edit…",edit),button("Remove",lambda:self.safe(lambda:self.remove_record(get())))]
        controls.extend(extra_buttons)
        row(l,field,*controls)
        t.doubleClicked.connect(lambda *_:edit());l.addWidget(t,1);populate()
        return t
    def value_table(self,l,catalog,scope=(),color=False):
        t=table(["Setting","Configured value","Purpose"],[215,300])
        fill(t,[(p,self.doc.get(scope,p) or "— not set —",desc) for p,desc,_,_ in catalog])
        if color:
            for i,(p,_,_,_) in enumerate(catalog):
                v=self.doc.get(scope,p).split()
                if v and re.fullmatch(r"#[0-9a-fA-F]{6}",v[0]):t.item(i,1).setBackground(G.QColor(v[0]));t.item(i,1).setForeground(G.QColor("#000000" if G.QColor(v[0]).lightness()>145 else "#ffffff"))
        def edit():
            def run():
                p,desc,example,choices=catalog[selected(t)]
                self.setting_dialog(scope,p,desc,example,choices,color)
            self.safe(run)
        def remove():
            def run():
                prefix=catalog[selected(t)][0]
                recs=self.doc.matching(scope,prefix)
                if recs:self.remove_record(recs[-1])
            self.safe(run)
        hint=label("Unset = i3 default or inherited value","hint");hint.setWordWrap(False)
        row(l,button("Edit selected…",edit),button("Unset selected",remove),None,hint)
        t.doubleClicked.connect(lambda *_:edit());l.addWidget(t,1)
    def setting_dialog(self,scope,p,desc,example,choices,color):
        d=W.QDialog(self);d.setWindowTitle("Edit "+p);d.resize(560,230 if not color else 340)
        l=W.QVBoxLayout(d);heading(l,p,desc)
        old=self.doc.get(scope,p)
        if color:
            form=W.QFormLayout();l.addLayout(form);fields=[]
            defaults=(old or example).split()
            names=["Color"] if len(defaults)==1 else (["Border","Background","Text","Indicator","Child border"] if p.startswith("client.") else ["Border","Background","Text"])
            if len(defaults)>len(names):names += ["Value"]*(len(defaults)-len(names))
            for i,v in enumerate(defaults):
                line=W.QLineEdit(v);fields.append(line)
                def pick(_=False,le=line):
                    q=G.QColor(le.text())
                    c=W.QColorDialog.getColor(q if q.isValid() else G.QColor(ACCENT),self,"Choose color")
                    if c.isValid():le.setText(c.name())
                rr=W.QHBoxLayout();rr.addWidget(line);rr.addWidget(button("Pick…",pick));form.addRow(names[min(i,len(names)-1)],rr)
            get=lambda:" ".join(f.text().strip() for f in fields)
            l.addWidget(label("Variables and custom values are supported; type RGBA hex manually if required.","hint"))
        else:
            field=W.QComboBox();field.setEditable(True)
            for c in choices:field.addItem(c)
            field.setEditText(old or example)
            l.addWidget(field);get=lambda:field.currentText().strip()
            l.addWidget(label("The installed i3 version determines which values are accepted. You can enter a custom value.","hint"))
        dialog_buttons(l,d)
        if d.exec_()==W.QDialog.Accepted:
            v=get()
            if v:self.change(lambda:self.doc.set_value(scope,p,v))
            else:W.QMessageBox.warning(self,"No value","Use Unset to remove an existing directive.")
    def general(self,l):
        heading(l,"Window manager","Configure focus, orientation, borders, gaps, mouse behavior, IPC and other global settings.")
        self.value_table(l,GENERAL)
    def keybindings(self,l):
        heading(l,"Keybindings & modes","Edit global, mouse, bar and nested mode bindings. Key capture translates common Qt keys to i3/X11 names; exact syntax stays editable.")
        def edit(r=None):
            if r and r.directive not in ("bindsym","bindcode"):self.edit_record(r);return
            d=BindingDialog(self,self.doc,r)
            if d.exec_()==W.QDialog.Accepted:
                scope,val=d.result_data()
                def apply():
                    if r and r.scope!=scope:raise ValueError("Use Add in the new mode, then Remove the old binding.")
                    if r:self.doc.replace(r,val)
                    else:self.doc.add(scope,val)
                self.change(apply)
        def add_mode():
            name,ok=W.QInputDialog.getText(self,"New binding mode","Mode name:")
            if ok and name.strip():
                if name=="default":W.QMessageBox.warning(self,"Reserved name","default is built in.");return
                self.change(lambda:self.doc.add((),f'mode {quote(name.strip())} {{\n    bindsym Escape mode "default"\n    bindsym Return mode "default"\n}}'))
        def manage_modes():
            blocks=[b for b in self.doc.blocks.values() if b.header.startswith("mode ")]
            if not blocks:
                W.QMessageBox.information(self,"Binding modes","No custom mode blocks in this file.");return
            options=[self.doc.scope_name(b.scope) for b in blocks]
            name,ok=W.QInputDialog.getItem(self,"Manage mode","Mode block",options,0,False)
            if not ok:return
            b=blocks[options.index(name)]
            d=W.QDialog(self);d.setWindowTitle("Edit mode block");d.resize(680,460)
            lay=W.QVBoxLayout(d);heading(lay,b.header,"Edit the entire mode including nested bindings. If you rename a mode, also update activation bindings referencing its former name.")
            txt=W.QPlainTextEdit("".join(self.doc.lines[b.start:b.close+1]));txt.setFont(G.QFont("DejaVu Sans Mono",10));lay.addWidget(txt,1)
            row(lay,button("Remove mode…",lambda:remove_mode(d,b)),None)
            dialog_buttons(lay,d)
            if d.exec_()==W.QDialog.Accepted:
                value=txt.toPlainText()
                if not value.strip():return
                if not value.endswith("\n"):value+="\n"
                self.change(lambda:self.doc._update(self.doc.lines[:b.start]+value.splitlines(keepends=True)+self.doc.lines[b.close+1:]))
        def remove_mode(dialog,b):
            if W.QMessageBox.question(self,"Remove mode?","Remove the entire mode? Update any activation binding that references it.")==W.QMessageBox.Yes:
                dialog.reject();self.change(lambda:self.doc._update(self.doc.lines[:b.start]+self.doc.lines[b.close+1:]))
        rs=[r for r in self.doc.records if r.directive in ("bindsym","bindcode","unbindsym","unbindcode")]
        self.record_view(l,rs,custom_add=lambda:edit(),custom_edit=edit,extra_buttons=[button("New mode…",add_mode),button("Manage modes…",manage_modes)])
        duplicates=[]
        keys={}
        for r in rs:
            if not r.directive.startswith("bind"):continue
            m=re.match(r"((?:--\S+\s+)*)(\S+)",r.value)
            if m:
                key=(r.scope,r.directive,m.group(1).strip(),m.group(2))
                if key in keys:duplicates.append(f"{m.group(2)} (lines {keys[key]+1}, {r.start+1})")
                else:keys[key]=r.start
        if duplicates:l.addWidget(label("Possible duplicate bindings: "+", ".join(duplicates[:8]),"hint"))
    def workspaces(self,l):
        heading(l,"Workspaces & displays","Rename workspace variables without changing their references; edit workspace switching, moves, output pins and per-workspace gaps.")
        def is_ws(r):
            return r.directive=="workspace" or (r.directive in ("set","set_from_resource") and re.match(r"\$(?:ws|workspace)",r.value,re.I)) or (r.directive in ("bindsym","bindcode") and re.search(r"\bworkspace\b",r.value))
        def rename(r):
            if r.directive!="set" or not re.match(r"\$(?:ws|workspace)",r.value,re.I):
                self.edit_record(r);return
            name,_,raw=r.value.partition(" ")
            try:old=" ".join(__import__("shlex").split(raw))
            except ValueError:old=raw
            new,ok=W.QInputDialog.getText(self,"Workspace name",f"Value of {name} (e.g. 4:NET):",text=old)
            if ok and new.strip():self.change(lambda:self.doc.replace(r,f"set {name} {quote(new.strip())}"))
        self.record_view(l,[r for r in self.doc.records if is_ws(r)],default='set $ws11 "11:NEW"',custom_edit=rename)
        l.addWidget(label('Direct workspace names in bindings or assignments can be edited on their respective pages. For existing running workspaces, use Live Session to rename them explicitly.',"hint"))
    def rules(self,l):
        heading(l,"Window rules","Assign applications to workspaces, float dialogs, set sizes and run arbitrary i3 window commands using criteria.")
        def edit(r=None):
            d=RuleDialog(self,r)
            if d.exec_()==W.QDialog.Accepted:self.change(lambda:self.doc.replace(r,d.result_text()) if r else self.doc.add((),d.result_text()))
        self.record_view(l,[r for r in self.doc.records if r.directive in ("assign","for_window","no_focus")],custom_add=lambda:edit(),custom_edit=edit,extra_buttons=[button("Inspect WM_CLASS",self.inspect_window)])
    def inspect_window(self):
        if not shutil.which("xprop"):
            W.QMessageBox.information(self,"xprop","Install xprop to inspect an X11 window.");return
        W.QMessageBox.information(self,"Window inspection","After closing this message, click the desired X11 window.")
        p=C.QProcess(self);self.inspector=p
        def done(*_):
            out=bytes(p.readAllStandardOutput()).decode("utf-8","replace")+bytes(p.readAllStandardError()).decode("utf-8","replace")
            W.QMessageBox.information(self,"X11 properties",out or "No properties returned.");p.deleteLater()
        p.finished.connect(done);p.start("xprop",["WM_CLASS","WM_NAME","_NET_WM_WINDOW_TYPE","WM_WINDOW_ROLE"])
    def appearance(self,l):
        heading(l,"Appearance","Window colors and persistent wallpaper. Wallpaper is handled by feh (an X11 utility), not by i3 itself.")
        tabs=W.QTabWidget();l.addWidget(tabs,1)
        color=W.QWidget();cl=W.QVBoxLayout(color);tabs.addTab(color,"Window colors");self.value_table(cl,CLIENT_COLORS,color=True)
        wall=W.QWidget();wl=W.QVBoxLayout(wall);tabs.addTab(wall,"Wallpaper")
        self.wallpreview=W.QLabel("No preview");self.wallpreview.setAlignment(C.Qt.AlignCenter);self.wallpreview.setMinimumHeight(240);self.wallpreview.setStyleSheet("background:#0c1217;border:1px solid #30434b;border-radius:5px;")
        wl.addWidget(self.wallpreview,1)
        path=M.WALLPAPER
        candidate=self.extra.get(path)
        if candidate:
            pix=G.QPixmap();pix.loadFromData(candidate)
        else:
            default=ROOT.parent/"assets/nightwire.png"
            pix=G.QPixmap(str(path if path.exists() else default))
        def preview(pix):
            if not pix.isNull():self.wallpreview.setPixmap(pix.scaled(750,360,C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation))
        preview(pix)
        self.wallmode=W.QComboBox();self.wallmode.addItems(["fill","scale","center","tile","max"])
        for r in self.entries[self.root_path].doc.records:
            match=re.search(r"--bg-(fill|scale|center|tile|max) ~/.config/nightwire/gui/wallpaper.png",r.text)
            if match:self.wallmode.setCurrentText(match.group(1))
        def choose():
            f,_=W.QFileDialog.getOpenFileName(self,"Choose wallpaper",str(M.HOME),"Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif);;All files (*)")
            if not f:return
            def run():
                p=Path(f)
                if p.stat().st_size>50*1024*1024:raise ValueError("Choose an image smaller than 50 MB.")
                data=p.read_bytes();im=G.QPixmap()
                if not im.loadFromData(data):raise ValueError("Unsupported image.")
                if im.width()*im.height()>60_000_000:raise ValueError("Wallpaper dimensions are too large.")
                buf=C.QBuffer();buf.open(C.QIODevice.WriteOnly)
                if not im.save(buf,"PNG"):raise ValueError("Could not encode the wallpaper.")
                self.extra_original.setdefault(path,M.read_bytes(path));self.extra[path]=bytes(buf.data())
                self.entries[self.root_path].doc.configure_wallpaper(self.wallmode.currentText());preview(im);self.update_state()
            self.safe(run)
        def mode_change(_):
            if path.exists() or path in self.extra:
                self.entries[self.root_path].doc.configure_wallpaper(self.wallmode.currentText());self.update_state()
        self.wallmode.currentTextChanged.connect(mode_change)
        row(wl,label("Image fit","hint"),self.wallmode,button("Choose image…",choose),None)
        wl.addWidget(label("The selected image is copied into NIGHTWIRE at save time. The managed startup line runs feh on login/restart; other wallpaper commands may need disabling in Startup & Includes.","hint"))
    def bar(self,l):
        heading(l,"i3bar configuration","Select a bar instance; manage its settings, output, workspace buttons, status command and colors. Multiple independent bars are supported.")
        cb=W.QComboBox()
        for s,b in self.doc.blocks.items():
            if b.header=="bar":cb.addItem(self.doc.get(s,"id") or self.doc.scope_name(s),s)
        def addbar():
            self.change(lambda:self.doc.add((),'bar {\n    position top\n    status_command i3status\n    colors {\n        background #0c1217\n        statusline #e5f6f1\n    }\n}'))
        def removebar():
            s=cb.currentData()
            if not s:return
            if W.QMessageBox.question(self,"Remove bar?","Remove this bar and all directives inside it?")==W.QMessageBox.Yes:
                b=self.doc.blocks[s];self.change(lambda:self.doc._update(self.doc.lines[:b.start]+self.doc.lines[b.close+1:]))
        row(l,cb,button("Add bar",addbar),button("Remove bar",removebar),None)
        content=W.QWidget();cl=W.QVBoxLayout(content);cl.setContentsMargins(0,0,0,0);l.addWidget(content,1)
        def render(_=None):
            while cl.count():
                item=cl.takeAt(0);w=item.widget()
                if w:w.hide();w.setParent(None);w.deleteLater()
            scope=cb.currentData()
            if not scope:cl.addWidget(label("No bar block. Choose Add bar to create one.","hint"));cl.addStretch();return
            tabs=W.QTabWidget();cl.addWidget(tabs,1)
            s=W.QWidget();sl=W.QVBoxLayout(s);tabs.addTab(s,"Settings");self.value_table(sl,BAR,scope)
            c=W.QWidget();col=W.QVBoxLayout(c);tabs.addTab(c,"Colors")
            color_scope=next((k for k,b in self.doc.blocks.items() if k[:-1]==scope and b.header=="colors"),None)
            if color_scope:self.value_table(col,BAR_COLORS,color_scope,True)
            else:col.addWidget(button("Create colors block",lambda:self.change(lambda:self.doc.add(scope,"colors {\n    background #0c1217\n}"))));col.addStretch()
            a=W.QWidget();al=W.QVBoxLayout(a);tabs.addTab(a,"All bar directives")
            self.record_view(al,[r for r in self.doc.records if r.scope[:len(scope)]==scope],scope=scope,default="output primary")
        cb.setCurrentIndex(min(self.bar_index,max(0,cb.count()-1)))
        def selected_bar(i):
            self.bar_index=i;render()
        cb.currentIndexChanged.connect(selected_bar);render()
    def startup(self,l):
        heading(l,"Startup & included files","Manage exec, exec_always and include statements. Included files can be opened and edited in the same transaction.")
        self.record_view(l,[r for r in self.doc.records if r.directive in ("exec","exec_always","include")],default="exec --no-startup-id xterm")
        files=M.include_files(self.doc,self.active.parent)
        combo=W.QComboBox()
        for p in files:combo.addItem(str(p),str(p))
        row(l,label("Resolved includes","hint"),combo,button("Open selected",lambda:self.safe(lambda:self.switch_to(combo.currentData())) if combo.currentData() else None),button("Browse…",self.open_include))
        l.addWidget(label("Static includes and globs are resolved without running shell expressions. For dynamic includes, browse to the actual file yourself. Validation uses the real main config.","hint"))
    def variables(self,l):
        heading(l,"Variables & X resources","Set, change or remove any i3 variable and X resource lookup. Rename workspace values from the Workspaces page.")
        self.record_view(l,[r for r in self.doc.records if r.directive in ("set","set_from_resource")],default="set $mod Mod4")
    def all_directives(self,l):
        heading(l,"All directives","Universal line editor for every directive in the selected file, including unknown or future settings. Blocks, continued lines and raw config remain accessible.")
        self.record_view(l,self.doc.records,default="")
    def source(self,l):
        heading(l,"Configuration source","Full UTF-8 text editor. Any syntax accepted by your i3 version is available here, including custom blocks, comments, variables and included directives.")
        ed=W.QPlainTextEdit();self.raw=ed;ed.setFont(G.QFont("DejaVu Sans Mono",10));ed.setLineWrapMode(W.QPlainTextEdit.NoWrap);ed.setPlainText(self.doc.text);self.highlighter=Syntax(ed.document())
        def changed():
            if ed is self.raw:
                self.doc.text=ed.toPlainText();self.doc.parse();self.update_state()
        ed.textChanged.connect(changed);l.addWidget(ed,1)
        field=W.QLineEdit();field.setPlaceholderText("Find text…")
        def find():
            if not ed.find(field.text()):
                ed.moveCursor(G.QTextCursor.Start);ed.find(field.text())
        row(l,field,button("Find next",find),button("Undo",ed.undo),button("Redo",ed.redo))
    def live(self,l):
        heading(l,"Live i3 session","Inspect running i3 using local IPC. Runtime changes are separate from persistent configuration.")
        combo=W.QComboBox()
        combo.addItems(["get_version","get_workspaces","get_outputs","get_tree","get_bar_config","get_binding_modes","get_binding_state","get_marks","get_config"])
        out=W.QPlainTextEdit();out.setReadOnly(True);out.setFont(G.QFont("DejaVu Sans Mono",10))
        def inspect():
            try:
                data=M.ipc(combo.currentText());out.setPlainText(json.dumps(data,indent=2,ensure_ascii=False) if not isinstance(data,str) else data)
            except Exception as exc:out.setPlainText(str(exc))
        row(l,combo,button("Read session",inspect),None)
        l.addWidget(out,1)
        cmd=W.QLineEdit();cmd.setPlaceholderText('Any i3 command, e.g. rename workspace "1:TERM" to "1:SHELL"')
        def send():
            value=cmd.text().strip()
            if not value:return
            if W.QMessageBox.question(self,"Run i3 command?",value,W.QMessageBox.Yes|W.QMessageBox.No)!=W.QMessageBox.Yes:return
            try:data=M.ipc("command",value);out.setPlainText(json.dumps(data,indent=2))
            except Exception as exc:out.setPlainText(str(exc))
        row(l,cmd,button("Execute…",send))
        l.addWidget(label("Runtime commands can change windows, workspaces or the desktop immediately. Commands are sent only after confirmation.","hint"))
    def backups(self,l):
        heading(l,"Backups & restore","Every validated save makes a private snapshot of the files being changed. A rejected configuration is automatically rolled back.")
        t=table(["Snapshot","Root configuration","Files"],[245,440])
        folders=[]
        if M.BACKUPS.is_dir():
            for p in sorted(M.BACKUPS.iterdir(),reverse=True):
                try:m=json.loads((p/"manifest.json").read_text())
                except (OSError,ValueError):continue
                folders.append((p,m))
        fill(t,[(p.name,m["root"],len(m["files"])) for p,m in folders]);l.addWidget(t,1)
        def restore():
            def do():
                p,_=folders[selected(t)]
                if not self.confirm_discard():return
                if W.QMessageBox.question(self,"Restore snapshot?",str(p)+"\nThis replaces the listed configuration files after preserving their current state.")!=W.QMessageBox.Yes:return
                root,(backup,out)=M.restore_snapshot(p)
                self.entries.clear();self.extra.clear();self.extra_original.clear()
                self.load_root(root,initial=True)
                W.QMessageBox.information(self,"Restored",out+f"\nCurrent-state backup: {backup}\nReload i3 separately when ready.")
            self.safe(do)
        row(l,button("Restore selected…",restore),button("Refresh",self.refresh),None)
    def collect_edits(self):
        edits={p:e.bytes for p,e in self.entries.items() if e.dirty};expected={p:self.entries[p].original for p in edits}
        edits.update(self.extra);expected.update(self.extra_original)
        return edits,expected
    def validate(self):
        def check():
            edits,_=self.collect_edits()
            if any(p!=self.root_path and p in self.entries for p in edits):
                raise ValueError("Included-file drafts require validation in their actual locations. Use Save; all changed files will be backed up and automatically restored if i3 rejects them.")
            W.QApplication.setOverrideCursor(C.Qt.WaitCursor)
            try:out=M.validate_draft(self.root_path,self.entries[self.root_path].bytes)
            finally:W.QApplication.restoreOverrideCursor()
            W.QMessageBox.information(self,"Validation passed",out)
        self.safe(check)
    def save(self,reload=False):
        def go():
            edits,expected=self.collect_edits()
            if not edits and not reload:
                self.statusBar().showMessage("No changes to save.",5000);return
            if any(p!=self.root_path and p in self.entries for p in edits):
                if W.QMessageBox.question(self,"Validate included files?","Included-file edits must temporarily be written to their real locations for i3's validator. All files are backed up first; failed validation restores the originals. Continue?")!=W.QMessageBox.Yes:return
            W.QApplication.setOverrideCursor(C.Qt.WaitCursor)
            try:
                backup,output=M.commit(self.root_path,edits,expected)
            finally:W.QApplication.restoreOverrideCursor()
            for path,e in self.entries.items():
                if path in edits:e.original=e.bytes
            self.extra={};self.extra_original={};self.update_state()
            msg=output+(f"\nBackup: {backup}" if backup else "")
            if reload:
                try:
                    version=M.ipc("get_version")
                    active=version.get("loaded_config_file_name")
                    if not active or Path(active).resolve()!=self.root_path.resolve():
                        raise RuntimeError("The running i3 session uses a different or unknown config path. Saved, but not reloaded.")
                    M.ipc("command","reload");msg+="\nReload command accepted by running i3."
                except Exception as exc:msg+="\nSaved successfully; reload not performed: "+str(exc)
            W.QMessageBox.information(self,"Saved",msg)
        self.safe(go)
    def closeEvent(self,event):
        if self.confirm_discard():event.accept()
        else:event.ignore()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config",help="User's main i3 config")
    args=parser.parse_args()
    app=W.QApplication(sys.argv[:1]);app.setApplicationName("NIGHTWIRE Control Center");app.setStyle("Fusion");app.setStyleSheet(STYLE)
    app.setFont(G.QFont("DejaVu Sans",10))
    try:window=Center(Path(args.config) if args.config else None)
    except Exception as exc:
        W.QMessageBox.critical(None,"NIGHTWIRE",str(exc));return 1
    window.show()
    return app.exec_()

if __name__=="__main__":sys.exit(main())

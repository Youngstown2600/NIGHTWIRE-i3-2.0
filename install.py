#!/usr/bin/env python3
"""NIGHTWIRE user-only installer with validation and reversible backups."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

SOURCE = Path(__file__).resolve().parent
HOME = Path.home()
ASSETS = HOME / ".config/nightwire"
STATE = Path(os.environ.get("XDG_STATE_HOME", str(HOME / ".local/state"))) / "nightwire/backups"
PAYLOAD = ("assets", "theme", "bin", "docs", "gui")

def stop(message):
    raise RuntimeError(message)

def run(args):
    return subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

def config_target(override):
    if override:
        return Path(override).expanduser().absolute()
    xdg = Path(os.environ.get("XDG_CONFIG_HOME", str(HOME / ".config"))) / "i3/config"
    legacy = HOME / ".i3/config"
    # Prefer the file actually used in the running i3 session, if it is in HOME.
    if shutil.which("i3-msg") and os.environ.get("DISPLAY"):
        try:
            proc = run(["i3-msg", "-t", "get_version"])
            name = json.loads(proc.stdout).get("loaded_config_file_name")
            if name:
                active = Path(name).absolute()
                if active == legacy or active == xdg:
                    return active
                if HOME in active.parents:
                    stop(f"Running i3 uses a custom file: {active}. Specify --config explicitly.")
        except (ValueError, OSError):
            pass
    if legacy.exists() and xdg.exists():
        stop(f"Both {legacy} and {xdg} exist. Specify --config for the file you use.")
    return legacy if legacy.exists() else xdg

def check_targets(config):
    if config.is_symlink() or ASSETS.is_symlink():
        stop("Refusing to overwrite a symlink. Resolve the configuration/assets path first.")
    if config.exists() and not config.is_file():
        stop(f"Not a regular configuration file: {config}")
    if ASSETS.exists() and not ASSETS.is_dir():
        stop(f"Not a directory: {ASSETS}")
    if HOME.resolve() not in config.resolve().parents:
        stop("Config must be inside your home directory; system files are never edited.")
    if config.resolve() == ASSETS.resolve() or ASSETS.resolve() in config.resolve().parents:
        stop("Choose an i3 config outside the NIGHTWIRE assets directory.")

def render(no_gaps):
    content = (SOURCE / "config").read_text()
    if not no_gaps:
        return content
    return re.sub(r"^# NIGHTWIRE-GAPS\n.*?^# END NIGHTWIRE-GAPS\n", "", content, flags=re.M | re.S)

def check_version():
    if not shutil.which("i3"):
        stop("i3 is not installed. See README.md for package prerequisites.")
    proc = run(["i3", "--version"])
    version = re.search(r"\b(\d+)\.(\d+)(?:\.\d+)?\b", proc.stdout)
    if proc.returncode or not version:
        stop("Could not detect i3 version: " + proc.stdout)
    major, minor = map(int, version.groups())
    if major != 4 or minor < 20:
        stop("NIGHTWIRE needs i3 4.20 or newer in the 4.x series. Upgrade i3 first.")
    return (major, minor), proc.stdout.strip()

def validate(content):
    with tempfile.TemporaryDirectory(prefix="nightwire-check-") as temp:
        candidate = Path(temp) / "config"
        candidate.write_text(content)
        proc = run(["i3", "-C", "-c", str(candidate)])
        if proc.returncode:
            stop("i3 rejected the candidate; no configuration changed.\n" + proc.stdout)
        if proc.stdout.strip():
            print(proc.stdout.strip())
        print("i3 configuration validation passed.")

def backup(config):
    STATE.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-")
    folder = Path(tempfile.mkdtemp(prefix=stamp, dir=STATE))
    meta = {"config": str(config), "config_existed": config.exists(),
            "assets_existed": ASSETS.exists()}
    if meta["config_existed"]:
        shutil.copy2(config, folder / "config")
    if meta["assets_existed"]:
        shutil.copytree(ASSETS, folder / "nightwire", symlinks=True)
    (folder / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n")
    return folder

def atomic_config(config, text=None, source=None):
    config.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".nightwire-config-", dir=config.parent)
    os.close(fd)
    candidate = Path(name)
    try:
        if source is not None:
            shutil.copy2(source, candidate)
        else:
            candidate.write_text(text)
            candidate.chmod(0o600)
        os.replace(candidate, config)
    finally:
        if candidate.exists():
            candidate.unlink()

def replace_assets(source, from_package=False):
    ASSETS.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".nightwire-stage-", dir=ASSETS.parent) as tmp:
        stage = Path(tmp) / "new"
        if source is not None:
            if from_package:
                stage.mkdir()
                for item in PAYLOAD:
                    shutil.copytree(source / item, stage / item, symlinks=True)
                for item in (stage / "bin").iterdir():
                    item.chmod(0o755)
            else:
                shutil.copytree(source, stage, symlinks=True)
        old = Path(tmp) / "old"
        if ASSETS.exists():
            ASSETS.rename(old)
        try:
            if source is not None:
                stage.rename(ASSETS)
        except OSError:
            if old.exists():
                old.rename(ASSETS)
            raise

def install_control_center(config, dry_run=False):
    print("NIGHTWIRE Control Center // GUI-only upgrade")
    print(f"Existing i3 configuration will not be modified: {config}")
    print(f"GUI location: {ASSETS / 'gui'}")
    if dry_run:
        print("Dry run complete; no files installed.")
        return
    folder=backup(config)
    with tempfile.TemporaryDirectory(prefix="nightwire-gui-upgrade-") as name:
        stage=Path(name)/"new"
        if ASSETS.exists():
            shutil.copytree(ASSETS,stage,symlinks=True)
        else:
            stage.mkdir()
            for item in PAYLOAD:
                shutil.copytree(SOURCE/item,stage/item,symlinks=True)
        for sub in ("gui","bin"):
            target=stage/sub
            if target.is_symlink():stop(f"Refusing to overlay symlink: {target}")
            target.mkdir(exist_ok=True)
        # Overlay shipped GUI source only; keep an existing user wallpaper and other assets.
        for item in (SOURCE/"gui").iterdir():
            if not item.is_file():continue
            dest=stage/"gui"/item.name
            if dest.is_symlink():stop(f"Refusing to overwrite symlink: {dest}")
            shutil.copy2(item,dest)
        dest=stage/"bin/control-center"
        if dest.is_symlink():stop(f"Refusing to overwrite symlink: {dest}")
        shutil.copy2(SOURCE/"bin/control-center",dest)
        dest.chmod(0o755)
        replace_assets(stage)
    print(f"Control Center installed. Backup: {folder}")
    print(f"Launch: {ASSETS / 'bin/control-center'}")
    print("Your i3 config was not changed. Add a binding from the GUI if desired.")

def restore(folder, prebackup=True):
    folder = Path(folder).expanduser().resolve()
    meta = json.loads((folder / "manifest.json").read_text())
    config = Path(meta["config"])
    check_targets(config)
    if meta["config_existed"] and not (folder / "config").is_file():
        stop("Backup configuration missing.")
    if meta["assets_existed"] and not (folder / "nightwire").is_dir():
        stop("Backup assets missing.")
    current = backup(config) if prebackup else None
    try:
        replace_assets(folder / "nightwire" if meta["assets_existed"] else None)
        if meta["config_existed"]:
            atomic_config(config, source=folder / "config")
        elif config.exists():
            config.unlink()
    except Exception:
        if current:
            print(f"Restore interrupted. Current-state backup: {current}", file=sys.stderr)
        raise
    print(f"Restored {config} from {folder}")
    if current:
        print(f"Pre-restore backup: {current}")
    print("Restart i3 (Super+Shift+r) or log out and back in to apply.")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gui-only", action="store_true", help="Install or upgrade the Control Center without changing the i3 config.")
    p.add_argument("--no-gaps", action="store_true", help="Never use native gaps.")
    p.add_argument("--dry-run", action="store_true", help="Validate only, without writing to HOME.")
    p.add_argument("--config", help="Explicit i3 config inside your home directory.")
    p.add_argument("--restore", metavar="BACKUP_DIRECTORY", help="Restore a prior installer snapshot.")
    args = p.parse_args()
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        stop("Run as your ordinary desktop user, never with sudo/root.")
    if args.restore:
        if args.dry_run or args.config or args.no_gaps or args.gui_only:
            stop("--restore cannot be combined with other options.")
        restore(args.restore)
        return
    config = config_target(args.config)
    check_targets(config)
    if args.gui_only:
        install_control_center(config,args.dry_run)
        return
    version, label = check_version()
    no_gaps = args.no_gaps or version < (4, 22)
    content = render(no_gaps)
    print("NIGHTWIRE // i3 workstation")
    print(label)
    print(f"Config: {config}")
    print(f"Assets: {ASSETS}")
    print(f"Native gaps: {'off' if no_gaps else 'on'}")
    validate(content)
    for exe in ("xterm", "feh", "rofi", "dmenu_run", "i3lock", "xrdb"):
        print(f"  {exe:<14} {'available' if shutil.which(exe) else 'optional / not found'}")
    if args.dry_run:
        print("Dry run complete; no files installed.")
        return
    folder = backup(config)
    try:
        replace_assets(SOURCE, from_package=True)
        atomic_config(config, text=content)
    except Exception:
        print("Install interrupted; attempting to restore original state.", file=sys.stderr)
        try:
            restore(folder, prebackup=False)
        except Exception as exc:
            print(f"Automatic restore failed: {exc}\nBackup: {folder}", file=sys.stderr)
        raise
    print(f"Installed. Backup: {folder}")
    print(f"Rollback: ./install.sh --restore '{folder}'")
    print("Restart i3 using i3-msg restart, or select i3 at login. No services were started.")

if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError) as error:
        print(f"NIGHTWIRE: {error}", file=sys.stderr)
        sys.exit(1)

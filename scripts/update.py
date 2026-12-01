#!/usr/bin/env python3
"""Keeps the skill up to date from GitHub (public repo, no git or GitHub account needed).

  update.py check      compare VERSION with GitHub's; if different, download and install the new one
  update.py version    print the installed version

Prints one of:
  UP_TO_DATE <version>
  UPDATE_CHECK_SKIPPED (<reason>)          offline / GitHub unreachable: carry on with the installed copy
  UPDATED <old> -> <new>                   followed by the CHANGELOG entries since <old>
  UPDATE_FAILED (<reason>)                 the installed copy is unchanged (or was put back)

Safety net: the current version is copied to ~/.eb-meta-ads/backup first. After the new files are in,
the self-test runs; if it fails, the previous version is put back and that release is skipped until a
newer one is published.

Only the skill folder is replaced. The buyer's own things (~/.eb-meta-ads: logins, sessions, profile,
work files) are never touched. The installer (Python packages, browser) only re-runs when the
install/ files changed.
"""
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
CFG = json.load(open(os.path.join(SKILL, "config.json"), encoding="utf-8"))
REPO = CFG["update"]["repo"]
BRANCH = CFG["update"].get("branch", "main")
# (the EB_UPDATE_* / EB_META_ADS_HOME variables exist only so the updater itself can be tested)
RAW = os.environ.get("EB_UPDATE_RAW") or f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/"
ZIP = os.environ.get("EB_UPDATE_ZIP") or f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"
SKIP = {"__pycache__", ".git", ".DS_Store"}


def get(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "eb-meta-ads-updater", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def local_version(root=SKILL):
    try:
        return open(os.path.join(root, "VERSION"), encoding="utf-8").read().strip()
    except OSError:
        return "0"


def vkey(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)) or (0,)


def tree_hash(root, sub):
    h = hashlib.sha256()
    base = os.path.join(root, sub)
    for dp, dn, fn in sorted(os.walk(base)):
        dn[:] = sorted(d for d in dn if d not in SKIP)
        for f in sorted(fn):
            if f in SKIP:
                continue
            p = os.path.join(dp, f)
            h.update(os.path.relpath(p, base).encode())
            h.update(open(p, "rb").read())
    return h.hexdigest()


def files(root):
    out = set()
    for dp, dn, fn in os.walk(root):
        dn[:] = [d for d in dn if d not in SKIP]
        out.update(os.path.relpath(os.path.join(dp, f), root) for f in fn if f not in SKIP)
    return out


def changes_since(changelog, old):
    """CHANGELOG sections ('## <version>') newer than old."""
    keep, out = False, []
    for line in changelog.splitlines():
        m = re.match(r"^##\s+(\S+)", line)
        if m:
            keep = vkey(m.group(1)) > vkey(old)
        if keep:
            out.append(line)
    return "\n".join(out).strip()


ENVDIR = os.environ.get("EB_META_ADS_HOME") or os.path.join(os.path.expanduser("~"), ".eb-meta-ads")
BACKUP = os.path.join(ENVDIR, "backup")
SKIPFILE = os.path.join(ENVDIR, "skip-version")


def copy_tree(src, dst):
    """Make dst hold exactly src's files (ignoring caches), without ever removing the folder itself."""
    src_files = files(src)
    for rel in sorted(src_files):
        d = os.path.join(dst, rel)
        os.makedirs(os.path.dirname(d), exist_ok=True)
        shutil.copy2(os.path.join(src, rel), d)
    for rel in files(dst) - src_files:
        os.remove(os.path.join(dst, rel))


def selftest():
    r = subprocess.run([sys.executable, os.path.join(SKILL, "scripts", "selftest.py")],
                       cwd=os.path.expanduser("~"), capture_output=True, text=True, timeout=300)
    bad = [l.strip() for l in (r.stdout + r.stderr).splitlines() if "!!" in l or "Error" in l]
    return r.returncode == 0, (bad[0] if bad else f"exit {r.returncode}")


def run_installer():
    if os.name == "nt":
        cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", os.path.join(SKILL, "install", "install.ps1")]
    else:
        cmd = ["bash", os.path.join(SKILL, "install", "install.sh")]
    r = subprocess.run(cmd, cwd=os.path.expanduser("~"), capture_output=True, text=True)
    if r.returncode:
        tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-6:])
        raise RuntimeError(f"installer failed:\n{tail}")


def check(force=False):
    old = local_version()
    try:
        remote = get(RAW + "VERSION").decode().strip()
    except Exception as e:
        print(f"UPDATE_CHECK_SKIPPED ({e.__class__.__name__}: {e})")
        return 0
    if remote == old and not force:
        print(f"UP_TO_DATE {old}")
        return 0
    try:
        if open(SKIPFILE).read().strip() == remote and not force:
            print(f"UP_TO_DATE {old} (release {remote} failed its self-test here and is skipped)")
            return 0
    except OSError:
        pass
    tmp = tempfile.mkdtemp(prefix="eb-meta-ads-update-")
    try:
        zipfile.ZipFile(io.BytesIO(get(ZIP, timeout=60))).extractall(tmp)
        tops = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        new = os.path.join(tmp, tops[0]) if len(tops) == 1 else tmp
        for must in ("SKILL.md", "VERSION", "config.json", os.path.join("scripts", "update.py")):
            if not os.path.exists(os.path.join(new, must)):
                raise RuntimeError(f"download looks incomplete (no {must})")
        need_install = tree_hash(SKILL, "install") != tree_hash(new, "install")

        # keep the current version, then put the new files in place
        shutil.rmtree(BACKUP, ignore_errors=True)
        copy_tree(SKILL, BACKUP)
        try:
            copy_tree(new, SKILL)
            if os.name != "nt":
                os.chmod(os.path.join(SKILL, "install", "install.sh"), 0o755)
            if need_install:
                run_installer()
            ok, why = selftest()
            if not ok:
                raise RuntimeError(f"self-test failed on {remote}: {why}")
        except Exception as e:
            copy_tree(BACKUP, SKILL)  # put the previous version back
            if os.name != "nt":
                os.chmod(os.path.join(SKILL, "install", "install.sh"), 0o755)
            os.makedirs(ENVDIR, exist_ok=True)
            open(SKIPFILE, "w").write(remote)
            print(f"UPDATE_FAILED ({e}; version {old} was put back and still works)")
            return 1
        newv = local_version()
        print(f"UPDATED {old} -> {newv}" + (" (installer re-ran)" if need_install else ""))
        try:
            notes = changes_since(open(os.path.join(SKILL, "CHANGELOG.md"), encoding="utf-8").read(), old)
            if notes:
                print(notes)
        except OSError:
            pass
        return 0
    except Exception as e:
        print(f"UPDATE_FAILED ({e})")
        return 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "check":
        sys.exit(check(force="--force" in sys.argv))
    if cmd == "version":
        print(local_version())
        sys.exit(0)
    print(__doc__)
    sys.exit(1)

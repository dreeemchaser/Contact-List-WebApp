#!/usr/bin/env python3
"""EmployeeHub archaeology: Phase 0 (extract), Phase 1 (skeleton notes), validate.

Python 3 standard library only. Git is used strictly read-only.

  python3 archaeology.py extract  --repo /path/to/repo-copy --vault /path/to/employeeHub-Obsidian-Graph
  python3 archaeology.py validate --repo /path/to/repo-copy --vault /path/to/employeeHub-Obsidian-Graph

Safe to re-run: notes whose analysis_status is no longer "pending" are never overwritten.
"""
import argparse, hashlib, json, os, re, subprocess, sys, time
from collections import Counter
from pathlib import Path

ENV = dict(os.environ, GIT_OPTIONAL_LOCKS="0")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
ALLOWED = {"log", "show", "diff", "diff-tree", "rev-list", "rev-parse",
           "for-each-ref", "status", "cat-file", "ls-tree"}

MAX_DIFF_FILES = 30        # files packed per commit diff
MAX_LINES_PER_FILE = 40
MAX_DIFF_CHARS = 12000
MAX_FILES_LISTED = 300

LOCKFILES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock",
             "composer.lock", "Gemfile.lock", "gradle.lockfile", "Pipfile.lock"}
EXCL_DIRS = ("node_modules/", "dist/", "build/", "target/", ".next/", "out/", "vendor/",
             "__pycache__/", ".gradle/", ".idea/")
EXCL_SUFFIX = (".min.js", ".min.css", ".map", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".pdf",
               ".zip", ".jar", ".class", ".woff", ".woff2", ".ttf", ".eot", ".svg", ".lock",
               ".jks", ".p12", ".pem", ".key", ".keystore", ".mp4", ".mov")

# ---------------------------------------------------------------- redaction
REDACTIONS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), "[REDACTED]"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[REDACTED]"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), "[REDACTED]"),
    (re.compile(r"(?i)((?:password|passwd|secret|token|api[_-]?key|apikey)[\w.-]*[\"']?\s*[:=]\s*)[\"']?[^\s\"',;]+"),
     r"\1[REDACTED]"),
    (re.compile(r"://[^/\s:@]+:[^/\s@]+@"), "://[REDACTED]@"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[REDACTED-EMAIL]"),
]
PHONE = re.compile(r"\+?\d[\d\s().-]{8,}\d")


def redact(text, phones=False):
    for pat, rep in REDACTIONS:
        text = pat.sub(rep, text)
    if phones:
        text = PHONE.sub("[REDACTED-PHONE]", text)
    return text


# ---------------------------------------------------------------- git (read-only)
def git(src, *args, literal=False):
    assert args[0] in ALLOWED, f"git subcommand not allowed: {args[0]}"
    cmd = ["git", "-C", src] + (["--literal-pathspecs"] if literal else []) + list(args)
    r = subprocess.run(cmd, capture_output=True, env=ENV)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace")[:300])
    return r.stdout


def gtext(src, *args, **kw):
    return git(src, *args, **kw).decode("utf-8", "replace")


def parse_name_status(raw):
    toks, i, out = raw.decode("utf-8", "replace").split("\0"), 0, []
    while i < len(toks):
        t = toks[i]; i += 1
        if not t:
            continue
        if t[0] in "RC":
            out.append((t[0], toks[i], toks[i + 1])); i += 2
        else:
            out.append((t[0], None, toks[i])); i += 1
    return out


def parse_numstat(raw):
    toks, i, out = raw.decode("utf-8", "replace").split("\0"), 0, {}
    while i < len(toks):
        t = toks[i]; i += 1
        if not t or "\t" not in t:
            continue
        a, d, p = t.split("\t", 2)
        if p == "":
            p = toks[i + 1]; i += 2
        out[p] = (None if a == "-" else int(a), None if d == "-" else int(d))
    return out


def commit_changes(src, h, parents):
    base = ["-r", "-M", "--no-commit-id", "-z"]
    tail = [parents[0], h] if parents else ["--root", h]
    ns = parse_name_status(git(src, "diff-tree", *base, "--name-status", *tail))
    st = parse_numstat(git(src, "diff-tree", *base, "--numstat", *tail))
    files = []
    for status, old, new in ns:
        a, d = st.get(new, (None, None))
        files.append({"status": status, "old": old, "path": new, "add": a, "del": d,
                      "binary": a is None and d is None})
    return files


def is_excluded(path):
    name = path.rsplit("/", 1)[-1]
    return (name in LOCKFILES or name.startswith(".env")
            or any(path.startswith(d) or ("/" + d) in path for d in EXCL_DIRS)
            or path.endswith(EXCL_SUFFIX))


def pack_diff(src, h, parents, files):
    cand = [f for f in files if not f["binary"] and f["status"] != "D" and not is_excluded(f["path"])]
    cand.sort(key=lambda f: (f["add"] or 0) + (f["del"] or 0), reverse=True)
    chosen = cand[:MAX_DIFF_FILES]
    cov = {"shown": [], "truncated": [], "excluded": sum(1 for f in files if is_excluded(f["path"]) or f["binary"]),
           "not_shown": max(0, len(cand) - len(chosen))}
    if not chosen:
        return "", cov
    base = parents[0] if parents else EMPTY_TREE
    try:
        raw = gtext(src, "diff", "--unified=2", "-M", base, h, "--", *[f["path"] for f in chosen], literal=True)
    except RuntimeError as e:
        cov["error"] = str(e)
        return "", cov
    out, total = [], 0
    for block in re.split(r"(?m)^(?=diff --git )", raw):
        if not block.strip():
            continue
        lines = block.splitlines()
        m = re.match(r"diff --git a/.* b/(.*)", lines[0])
        name = m.group(1) if m else "?"
        if len(lines) > MAX_LINES_PER_FILE:
            lines = lines[:MAX_LINES_PER_FILE] + [f"... [truncated {len(block.splitlines()) - MAX_LINES_PER_FILE} lines]"]
            cov["truncated"].append(name)
        text = "\n".join(lines) + "\n"
        if total + len(text) > MAX_DIFF_CHARS:
            cov["not_shown"] += 1
            continue
        total += len(text); out.append(text); cov["shown"].append(name)
    return redact("".join(out)), cov


# ---------------------------------------------------------------- helpers
def atomic_write(path, text):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8"); os.replace(tmp, path)


def slugify(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:50].strip("-")
    return s or "no-subject"


def resolve_paths(repo, vault):
    src = os.path.realpath(gtext(repo, "rev-parse", "--show-toplevel").strip())
    vault = os.path.realpath(vault)
    if os.path.commonpath([src, vault]) == src:
        sys.exit(f"REFUSING: vault {vault} is inside the repository {src}")
    return src, vault


def snapshot(src):
    return gtext(src, "rev-parse", "--all") + "\n--status--\n" + gtext(src, "status", "--porcelain")


def jl(v):
    return json.dumps(v, ensure_ascii=False)


# ---------------------------------------------------------------- note rendering
def render_note(c, prev_name, next_name, name_by_hash):
    byst = {}
    for f in c["files"]:
        byst.setdefault(f["status"], []).append(f)
    label = {"A": "Added", "M": "Modified", "D": "Deleted", "R": "Renamed", "C": "Copied", "T": "Type changed"}
    lines = []
    shown = 0
    for k in ["A", "M", "D", "R", "C", "T"] + sorted(set(byst) - set("AMDRCT")):
        if k not in byst:
            continue
        lines.append(f"**{label.get(k, k)} ({len(byst[k])})**")
        for f in byst[k]:
            if shown >= MAX_FILES_LISTED:
                break
            shown += 1
            ls = f"- `{f['old']}` -> `{f['path']}`" if f["old"] else f"- `{f['path']}`"
            ls += " (binary)" if f["binary"] else f" (+{f['add']}/-{f['del']})"
            lines.append(ls)
        lines.append("")
    if len(c["files"]) > MAX_FILES_LISTED:
        lines.append(f"...and {len(c['files']) - MAX_FILES_LISTED} more files (see `_data/commits.jsonl`).")
    dirs = "\n".join(f"- `{d}`: {n} files" for d, n in sorted(c["top_dirs"].items(), key=lambda x: -x[1])[:15]) or "- (none)"
    cov = c["diff_coverage"]
    cov_txt = (f"Shown: {len(cov['shown'])} files. Truncated: {len(cov['truncated'])}. "
               f"Excluded (lockfiles, binaries, build output): {cov['excluded']}. Not shown (over cap): {cov['not_shown']}.")
    msg = "\n".join("> " + l for l in c["message"].splitlines()) or "> (empty)"
    nav = " | ".join(x for x in [
        f"Previous: [[{prev_name}]]" if prev_name else "Previous: (first commit)",
        f"Next: [[{next_name}]]" if next_name else "Next: (latest commit)"])
    parents = ", ".join(f"[[{name_by_hash[p]}]]" for p in c["parents"] if p in name_by_hash) or "(none, root commit)"
    fm = [
        "---", "type: commit", f"hash: {c['hash']}", f"short_hash: {c['hash'][:10]}",
        f"date: {c['date']}", f"datetime: {c['datetime']}", f"author: {c['author']}",
        f"parents: {jl([p[:10] for p in c['parents']])}", f"is_merge: {str(len(c['parents']) > 1).lower()}",
        f"branches: {jl(c['branches'])}", 'phase: ""', "modules: []", "features: []", "change_types: []",
        f"files_changed: {len(c['files'])}", f"insertions: {c['insertions']}", f"deletions: {c['deletions']}",
        "analysis_status: pending", "tags: [commit]", "---"]
    body = f"""# {c['hash'][:10]} {c['subject']}

{nav}

## Facts (generated by script)

| Field | Value |
|---|---|
| Hash | `{c['hash']}` |
| Date | {c['datetime']} |
| Author | {c['author']} |
| Parents | {parents} |
| Branches (best effort) | {', '.join(c['branches']) or 'unknown'} |
| Files changed | {len(c['files'])} (+{c['insertions']}/-{c['deletions']}) |

**Commit message (redacted)**

{msg}

## Files

{chr(10).join(lines)}

## Changes by top-level directory

{dirs}

## Diff coverage

{cov_txt}

## Interpretation (model)

PENDING

## Technical significance

PENDING

## Relationships (generated by script)

Parents: {parents}
"""
    return "\n".join(fm) + "\n" + body


# ---------------------------------------------------------------- extract
def cmd_extract(a):
    src, vault = resolve_paths(a.repo, a.vault)
    data = Path(vault) / "_data"
    for d in ("_data/diffs", "Commits", "Reports", "_scripts"):
        (Path(vault) / d).mkdir(parents=True, exist_ok=True)
    snap = data / "repo-snapshot.txt"
    if not snap.exists():
        atomic_write(snap, snapshot(src))
    expected = int(gtext(src, "rev-list", "--all", "--count").strip())
    print(f"SRC={src}\nVAULT={vault}\ncommits (all refs): {expected}")

    fmt = "%H%x1f%P%x1f%an%x1f%ae%x1f%aI%x1f%s%x1f%b%x1e"
    raw = gtext(src, "log", "--all", "--reverse", "--topo-order", f"--format={fmt}")
    records = [r.strip("\n") for r in raw.split("\x1e") if r.strip()]
    if len(records) != expected:
        print(f"WARNING: parsed {len(records)} records but rev-list counts {expected}")

    authors_path = data / "authors.json"
    authors = json.loads(authors_path.read_text()) if authors_path.exists() else {}
    commits = []
    for rec in records:
        h, parents, an, ae, dt, subj, body = (rec.split("\x1f") + [""] * 7)[:7]
        key = hashlib.sha256(ae.strip().lower().encode()).hexdigest()[:16]
        if key not in authors:
            authors[key] = {"alias": f"Author-{len(authors) + 1:02d}", "commits": 0}
        authors[key]["commits"] = 0  # recounted below
        commits.append({"hash": h.strip(), "parents": parents.split(), "author_key": key,
                        "datetime": dt, "date": dt[:10], "subject": redact(subj, True).strip(),
                        "message": redact((subj + "\n\n" + body).strip(), True)})
    for c in commits:
        authors[c["author_key"]]["commits"] += 1
        c["author"] = authors[c["author_key"]]["alias"]
    atomic_write(authors_path, json.dumps(authors, indent=2))

    name_by_hash = {c["hash"]: f"{c['hash'][:10]}-{slugify(c['subject'])}" for c in commits}
    progress_path = data / "progress.json"
    progress = json.loads(progress_path.read_text()) if progress_path.exists() else {}
    t0 = time.time()
    with open(data / "commits.jsonl", "w", encoding="utf-8") as jf:
        for i, c in enumerate(commits):
            try:
                c["files"] = commit_changes(src, c["hash"], c["parents"])
                c["diff_error"] = None
            except RuntimeError as e:
                c["files"], c["diff_error"] = [], str(e)
            c["insertions"] = sum(f["add"] or 0 for f in c["files"])
            c["deletions"] = sum(f["del"] or 0 for f in c["files"])
            c["top_dirs"] = dict(Counter(f["path"].split("/")[0] if "/" in f["path"] else "(root)" for f in c["files"]))
            c["extensions"] = dict(Counter(os.path.splitext(f["path"])[1] or "(none)" for f in c["files"]))
            try:
                c["branches"] = [b for b in gtext(src, "for-each-ref", "--contains", c["hash"],
                                                  "--format=%(refname:short)", "refs/heads", "refs/remotes").split()][:6]
            except RuntimeError:
                c["branches"] = []
            diff_text, c["diff_coverage"] = pack_diff(src, c["hash"], c["parents"], c["files"])
            atomic_write(data / "diffs" / f"{c['hash']}.diff", diff_text)

            name = name_by_hash[c["hash"]]
            note = vault_note = Path(vault) / "Commits" / f"{name}.md"
            keep = note.exists() and "analysis_status: pending" not in note.read_text(encoding="utf-8")
            if not keep:
                prev_n = name_by_hash[commits[i - 1]["hash"]] if i > 0 else None
                next_n = name_by_hash[commits[i + 1]["hash"]] if i + 1 < len(commits) else None
                atomic_write(note, render_note(c, prev_n, next_n, name_by_hash))
            progress.setdefault(f"interpret:{c['hash']}", {"status": "pending", "attempts": 0})
            c["note"] = name
            out = {k: v for k, v in c.items() if k != "message"}
            out["message"] = c["message"]
            jf.write(json.dumps(out, ensure_ascii=False) + "\n")
            if (i + 1) % 25 == 0 or i + 1 == len(commits):
                print(f"  {i + 1}/{len(commits)} commits ({time.time() - t0:.0f}s)")
    atomic_write(progress_path, json.dumps(progress, indent=1))
    print("Extraction done. Next: run the validate command.")


# ---------------------------------------------------------------- validate
def cmd_validate(a):
    src, vault = resolve_paths(a.repo, a.vault)
    problems = []
    expected = set(gtext(src, "rev-list", "--all").split())
    notes = list((Path(vault) / "Commits").glob("*.md"))
    seen = {}
    status = Counter()
    for n in notes:
        t = n.read_text(encoding="utf-8")
        m = re.search(r"(?m)^hash: ([0-9a-f]{40})$", t)
        if not m:
            problems.append(f"no valid hash: {n.name}"); continue
        if m.group(1) in seen:
            problems.append(f"duplicate hash {m.group(1)[:10]}: {n.name} and {seen[m.group(1)]}")
        seen[m.group(1)] = n.name
        s = re.search(r"(?m)^analysis_status: (\w+)$", t)
        status[s.group(1) if s else "missing"] += 1
    missing = expected - set(seen)
    extra = set(seen) - expected
    if missing:
        problems.append(f"{len(missing)} commits have no note, e.g. {sorted(missing)[:3]}")
    if extra:
        problems.append(f"{len(extra)} notes with unknown hashes")
    # privacy / secrets scan over the whole vault (markdown + data)
    leak = re.compile(r"[\w.+-]+@[\w-]+\.[a-zA-Z]{2,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.")
    for p in Path(vault).rglob("*"):
        if p.is_file() and p.suffix in (".md", ".json", ".jsonl", ".diff", ".txt") and "_scripts" not in p.parts:
            if leak.search(p.read_text(encoding="utf-8", errors="replace")):
                problems.append(f"possible email or secret in {p.relative_to(vault)}")
    snap = Path(vault) / "_data" / "repo-snapshot.txt"
    if snap.exists() and snap.read_text() != snapshot(src):
        problems.append("SOURCE REPOSITORY CHANGED since the first snapshot")
    report = [f"# Validation Report", "", f"- Commits in repo (all refs): {len(expected)}",
              f"- Commit notes: {len(notes)}", f"- Status counts: {dict(status)}",
              f"- Problems: {len(problems)}", ""] + [f"- {p}" for p in problems]
    atomic_write(Path(vault) / "Reports" / "Validation-Report.md", "\n".join(report) + "\n")
    print("\n".join(report))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["extract", "validate"])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--vault", required=True)
    args = ap.parse_args()
    {"extract": cmd_extract, "validate": cmd_validate}[args.command](args)

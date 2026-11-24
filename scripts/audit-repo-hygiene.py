#!/usr/bin/env python3
"""Audit a Git repository working tree and full history for AI leftovers, bloat, and privacy leaks."""

import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict

AI_TERM_RE = re.compile(
    r"("
    r"claude|anthropic|codex|chatgpt|gpt-4|gpt-5|gemini|antigravity|\bagy\b|kimi|opencode|"
    r"copilot|windsurf|aider|hallmark|sloplint|anti-?slop|taste-skill|"
    r"subagent|subagente|token-optimizer|AGENTS\.md|CLAUDE\.md|GEMINI\.md|KIMI\.md|"
    r"\.agents/|\.claude|\.codex|\.cursor/|SKILL\.md|skills\.zip|docs/skills|"
    r"multi-cli|impeccable|awesome-design-md|beautiful-ui|kill-ai-slop|"
    r"redesign-skill|pre-emit\s+critique|rtk\s+proxy|"
    r"co-authored-by|generated\s+with|\bworktree|\bwt1\b|\bwt2\b|\bwt3\b|\bwt-"
    r")",
    re.I,
)

PRIVATE_INFRA_RE = re.compile(
    r"("
    r"\b(?!(?:127\.0\.0\.1|0\.0\.0\.0)\b)(?:\d{1,3}\.){3}\d{1,3}\b|"
    r"/Users/[A-Za-z0-9._-]+/|"
    r"/home/[A-Za-z0-9._-]+/"
    r")",
    re.I,
)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".ico",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp3", ".m4a", ".wav", ".ogg", ".flac",
    ".mp4", ".webm", ".mov", ".avi",
    ".pdf", ".zip", ".tar", ".gz", ".7z", ".rar",
    ".db", ".db-shm", ".db-wal", ".sqlite", ".sqlite3",
}

MEDIA_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".webm", ".mov",
    ".mp3", ".m4a", ".wav", ".ogg", ".zip", ".pdf",
}

AI_PATH_RE = re.compile(
    r"(^|/)(?:\.agents|\.claude|\.codex|\.cursor|\.gemini|\.windsurf|\.token-optimizer|"
    r"AGENTS\.md|CLAUDE\.md|GEMINI\.md|KIMI\.md|SKILL\.md|skills\.zip|skills|"
    r"AI-AUDIT.*|HANDOFF.*|CHECKPOINT.*|ORCHESTRATION.*|.*anti-?slop.*)",
    re.I,
)


def run_git(repo: str, *args: str, binary: bool = False):
    cmd = ["git", "-C", repo, *args]
    if binary:
        return subprocess.check_output(cmd)
    return subprocess.check_output(cmd, text=True, errors="replace")


def classify_path(path: str) -> str:
    low = path.lower()
    ext = os.path.splitext(low)[1]
    if AI_PATH_RE.search(path):
        return "ai_artifacts"
    if ext in {".db", ".db-shm", ".db-wal", ".sqlite", ".sqlite3", ".log"}:
        return "local_db_or_logs"
    if any(tok in low for tok in ("screenshot", "capture", "print", "recording", "mockup")) or ext in MEDIA_EXTS:
        return "media_captures_zips"
    if low.startswith("docs/") or ext in {".md", ".txt"}:
        return "docs_and_text"
    return "code_and_config"


def cmd_inventory(repo: str, ref: str, extra_re):
    print(f"=== REPO INVENTORY ({repo} @ {ref}) ===")
    worktrees = run_git(repo, "worktree", "list").strip().splitlines()
    print(f"Worktrees: {len(worktrees)}")
    for wt in worktrees:
        print(f"  {wt}")

    status = run_git(repo, "status", "--porcelain").strip().splitlines()
    print(f"Dirty paths: {len(status)}")

    files = [f for f in run_git(repo, "ls-tree", "-r", "--name-only", ref).splitlines() if f.strip()]
    cat_counts = defaultdict(int)
    cat_bytes = defaultdict(int)
    cat_samples = defaultdict(list)

    ai_text_hits = []
    infra_hits = []
    emails = defaultdict(set)

    for f in files:
        cat = classify_path(f)
        cat_counts[cat] += 1
        full = os.path.join(repo, f)
        if os.path.isfile(full) and ref == "HEAD":
            cat_bytes[cat] += os.path.getsize(full)
        if len(cat_samples[cat]) < 8:
            cat_samples[cat].append(f)

        ext = os.path.splitext(f.lower())[1]
        if ext in BINARY_EXTS:
            continue
        try:
            raw = run_git(repo, "show", f"{ref}:{f}", binary=True)
        except subprocess.CalledProcessError:
            continue
        if b"\x00" in raw:
            continue
        txt = raw.decode("utf-8", errors="ignore")

        ai_m = AI_TERM_RE.findall(txt)
        if ai_m:
            ai_text_hits.append((f, sorted(set(x.lower() for x in ai_m))))

        infra_m = PRIVATE_INFRA_RE.findall(txt)
        if extra_re:
            infra_m.extend(extra_re.findall(txt))
        if infra_m:
            infra_hits.append((f, sorted(set(x.lower() for x in infra_m))))

        for em in EMAIL_RE.findall(txt):
            emails[em].add(f)

    print(f"\nTracked files at {ref}: {len(files)}")
    for cat in sorted(cat_counts):
        mb = cat_bytes[cat] / (1024 * 1024)
        print(f"  {cat:22s}: {cat_counts[cat]:4d} files | {mb:7.2f} MB | e.g. {', '.join(cat_samples[cat][:3])}")

    print(f"\nFiles with AI/agent/lint terms ({len(ai_text_hits)}):")
    for f, terms in ai_text_hits[:40]:
        print(f"  {f}: {', '.join(terms)}")
    if len(ai_text_hits) > 40:
        print(f"  ... +{len(ai_text_hits) - 40} more")

    print(f"\nFiles with infra/path/custom patterns ({len(infra_hits)}):")
    for f, terms in infra_hits[:40]:
        print(f"  {f}: {', '.join(terms)}")
    if len(infra_hits) > 40:
        print(f"  ... +{len(infra_hits) - 40} more")

    print(f"\nUnique emails found ({len(emails)}):")
    for em in sorted(emails)[:30]:
        print(f"  {em}: {', '.join(sorted(emails[em])[:3])}")
    if len(emails) > 30:
        print(f"  ... +{len(emails) - 30} more")
    return 0


def cmd_audit_history(repo: str, ref: str, extra_re) -> int:
    rev_arg = "--all" if ref == "--all" else ref
    objs = run_git(repo, "rev-list", "--objects", rev_arg).splitlines()
    all_paths = {}
    blob_to_paths = defaultdict(set)
    for line in objs:
        parts = line.split(" ", 1)
        if len(parts) == 2:
            sha, path = parts
            all_paths[path] = sha
            blob_to_paths[sha].add(path)

    def match_text(txt: str):
        hits = [x.lower() for x in AI_TERM_RE.findall(txt)]
        if extra_re:
            hits.extend(x.lower() for x in extra_re.findall(txt))
        return sorted(set(hits))

    path_hits = []
    for p in sorted(all_paths):
        ms = match_text(p)
        if ms:
            path_hits.append((p, ms))

    msg_raw = run_git(repo, "log", rev_arg, "--format=@@C@@%H%n%B")
    msg_hits = []
    for blk in msg_raw.split("@@C@@"):
        blk = blk.strip()
        if not blk:
            continue
        lines = blk.splitlines()
        h = lines[0]
        body = "\n".join(lines[1:])
        ms = match_text(body)
        if ms:
            msg_hits.append((h[:8], ms, lines[1] if len(lines) > 1 else ""))

    authors = sorted(set(run_git(repo, "log", rev_arg, "--format=%an <%ae> | %cn <%ce>").splitlines()))

    cat_in = "\n".join(blob_to_paths.keys()) + "\n"
    meta = subprocess.run(
        ["git", "-C", repo, "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
        input=cat_in,
        text=True,
        capture_output=True,
        check=True,
    ).stdout

    blobs = []
    for ln in meta.splitlines():
        parts = ln.split()
        if len(parts) == 3 and parts[1] == "blob" and int(parts[2]) < 5_000_000:
            blobs.append(parts[0])

    blob_hits = []
    for sha in blobs:
        paths = sorted(blob_to_paths[sha])
        if all(os.path.splitext(p.lower())[1] in BINARY_EXTS for p in paths):
            continue
        raw = run_git(repo, "cat-file", "blob", sha, binary=True)
        if b"\x00" in raw:
            continue
        try:
            txt = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        ms = match_text(txt)
        if ms:
            sample_lines = []
            for i, l in enumerate(txt.splitlines(), 1):
                if AI_TERM_RE.search(l) or (extra_re and extra_re.search(l)):
                    sample_lines.append((i, l.strip()[:120]))
                    if len(sample_lines) >= 3:
                        break
            blob_hits.append((sha[:8], paths[0], ms, sample_lines))

    print(f"PATH_HITS={len(path_hits)}")
    for p, ms in path_hits[:20]:
        print(f"  {p} -> {ms}")
    print(f"MSG_HITS={len(msg_hits)}")
    for h, ms, subj in msg_hits[:20]:
        print(f"  {h} {ms}: {subj}")
    print(f"AUTHORS={len(authors)}")
    for a in authors:
        print(f"  {a}")
    print(f"BLOB_HITS={len(blob_hits)}")
    for sha, p0, ms, lines in blob_hits[:25]:
        print(f"  {sha} ({p0}) -> {ms}")
        for ln, ltxt in lines:
            print(f"    L{ln}: {ltxt}")

    return 1 if (path_hits or msg_hits or blob_hits) else 0


def main():
    parser = argparse.ArgumentParser(description="Audit Git repo for AI artifacts, bloat, and privacy leaks.")
    parser.add_argument("--repo", default=".", help="Path to Git repository")
    parser.add_argument("--ref", default="HEAD", help="Git ref (HEAD, main, or --all for history)")
    parser.add_argument("--inventory", action="store_true", help="Inspect working tree / ref categories and patterns")
    parser.add_argument("--audit-history", action="store_true", help="Scan all paths, commits, and blobs in history")
    parser.add_argument("--extra-regex", default="", help="Additional case-insensitive regex for PII or infra checks")
    args = parser.parse_args()

    extra_re = re.compile(args.extra_regex, re.I) if args.extra_regex else None
    if args.audit_history:
        ref = "--all" if args.ref == "HEAD" else args.ref
        sys.exit(cmd_audit_history(args.repo, ref, extra_re))
    else:
        sys.exit(cmd_inventory(args.repo, args.ref, extra_re))


if __name__ == "__main__":
    main()

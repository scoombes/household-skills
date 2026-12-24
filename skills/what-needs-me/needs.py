#!/usr/bin/env python3
"""Mark a chat as waiting on Sean: a star on its name, and an entry the HouseHold panel lists.

  needs.py add "<what Sean has to do>" [--minutes N] [--where any|computer|mini] [--chat ID]
  needs.py done [--chat ID]
  needs.py list          JSON; first clears entries Sean has replied to, or whose chat was closed
  needs.py replied       for the hook that runs when Sean sends a message: clears this chat's entry
"""
import argparse, json, os, re, sqlite3, subprocess, sys, time
from pathlib import Path

STATE = Path(os.environ.get("NEEDS_SEAN_DIR") or Path.home() / ".local/state/needs-sean")
CHATS_DB = Path.home() / "Library/Application Support/orca/agent-session-domain.db"
ORCA = os.environ.get("NEEDS_SEAN_ORCA") or "/Applications/Orca.app/Contents/Resources/bin/orca"
STAR = "\u2b50 "


def orca(*args):
    p = subprocess.run([ORCA, *args, "--environment", "local", "--json"], capture_output=True, text=True, timeout=20)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[-300:])
    return json.loads(p.stdout)["result"]


def title(chat):
    return next((p.get("title") for p in orca("agent", "show", chat).get("places", []) if p.get("title")), None)


def path_of(chat):
    if not re.fullmatch(r"[\w-]+", chat or ""):
        sys.exit("needs.py: no chat ID. Run it inside an Orca chat, or pass --chat.")
    return STATE / f"{chat}.json"


def save(path, entry):
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = path.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(entry, ensure_ascii=False))
    os.replace(tmp, path)


def add(chat, what, minutes, where):
    path = path_of(chat)
    old = json.loads(path.read_text()) if path.exists() else {}
    name = title(chat)
    before = old.get("before") if old and name == old.get("starred") else name
    before = (before or "Chat").removeprefix(STAR)
    entry = {"chat": chat, "what": " ".join(what.split())[:300], "minutes": minutes, "where": where,
             "since": int(time.time() * 1000), "before": before, "starred": STAR + before}
    save(path, entry)
    orca("chat", "rename", "--session", chat, "--name", entry["starred"])
    return entry


def clear(chat):
    path = path_of(chat)
    if not path.exists():
        return False
    entry = json.loads(path.read_text())
    try:
        if title(chat) == entry["starred"]:  # leave a name someone changed since
            orca("chat", "rename", "--session", chat, "--name", entry["before"])
    except RuntimeError as e:
        if "not_found" not in str(e) and "not found" not in str(e).lower():
            raise  # keep the entry, so a later run can still restore the name
    path.unlink(missing_ok=True)
    return True


def last_typed():
    """When Sean last typed in each chat. A message another agent sent does not count."""
    db = sqlite3.connect("file:" + str(CHATS_DB).replace(" ", "%20") + "?mode=ro", uri=True, timeout=2)
    try:
        return dict(db.execute(
            "select session_id, max(submitted_at) from journal_submission_attempts where "
            "json_extract(admission_body_json,'$.typedBy.by')='device' or (json_extract(admission_body_json,'$.typedBy.by')='host' "
            "and json_extract(payload_json,'$.source.kind')='user') group by session_id"))
    finally:
        db.close()


def listing():
    entries = [json.loads(p.read_text()) for p in sorted(STATE.glob("*.json"))] if STATE.exists() else []
    if not entries:
        return []
    typed = last_typed()
    kept = []
    for e in entries:
        if typed.get(e["chat"], 0) > e["since"]:
            try:
                clear(e["chat"])
                continue
            except Exception:
                pass
        kept.append(e)
    return sorted(kept, key=lambda e: e["since"])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("add")
    a.add_argument("what")
    a.add_argument("--minutes", type=int)
    a.add_argument("--where", choices=["any", "computer", "mini"], default="any")
    for x in (a, s.add_parser("done"), s.add_parser("replied")):
        x.add_argument("--chat", default=os.environ.get("ORCA_AGENT_SESSION_ID", ""))
    s.add_parser("list")
    o = p.parse_args()
    chat = getattr(o, "chat", "").removeprefix("orca_session_id:")
    if o.cmd == "add":
        print("listed for Sean:", add(chat, o.what, o.minutes, o.where)["starred"])
    elif o.cmd == "list":
        print(json.dumps(listing(), ensure_ascii=False))
    else:
        print("cleared" if clear(chat) else "nothing was listed for this chat")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Print what may be waiting on Sean: chats that stopped, and pull requests ready for review. Read-only."""
import concurrent.futures as cf, json, os, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path

HOME = Path.home()
ORCA = HOME / "Library/Application Support/orca"
TOKEN = HOME / "household/household-infra/tools/agent-token/agent-token"
APP_REPOS = ["household-api", "household-infra", "household-web", "household-ios", "household-site", "household-translations"]
OWN_LOGIN_REPOS = ["housetools", "household-skills"]  # the only repos where agents may use Sean's gh login
RECENT_DAYS = 7


def run(cmd, timeout=45):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        raise RuntimeError((p.stderr or p.stdout).strip()[-200:])
    return p.stdout


def ago(ms):
    m = int((time.time() * 1000 - ms) / 60000)
    return f"{m} min ago" if m < 90 else f"{m // 60} h ago" if m < 2880 else f"{m // 1440} days ago"


def typed_by_sean():
    """Chats Sean typed in recently, with the time of the last message."""
    db = sqlite3.connect("file:" + str(ORCA / "agent-session-domain.db").replace(" ", "%20") + "?mode=ro", uri=True, timeout=2)
    try:
        return dict(db.execute(
            "select session_id, max(submitted_at) from journal_submission_attempts where submitted_at > ? and ("
            "json_extract(admission_body_json,'$.typedBy.by')='device' or (json_extract(admission_body_json,'$.typedBy.by')='host' "
            "and json_extract(payload_json,'$.source.kind')='user')) group by session_id",
            ((time.time() - RECENT_DAYS * 86400) * 1000,)))
    finally:
        db.close()


def coordinators():
    """Chats that coordinate work: Sean may only ever answer their question pickers, which Orca does not tag as typed."""
    db = sqlite3.connect("file:" + str(ORCA / "orchestration.db").replace(" ", "%20") + "?mode=ro", uri=True, timeout=2)
    try:
        return {r[0] for r in db.execute("select coordinator_orca_session_id from runs where coordinator_orca_session_id is not null")}
    finally:
        db.close()


def last_message(a):
    """Orca's list cuts messages short, so read the chat's own last reply."""
    try:
        rows = json.loads(run(["orca", "agent", "read", a["orcaSessionId"], "--limit", "12", "--json"]))["result"]
        rows = next(v for v in rows.values() if isinstance(v, list))
        texts = [x.get("text") or x.get("content") for x in rows if (x.get("role") or x.get("type")) == "assistant"]
        texts = [t for t in texts if isinstance(t, str) and t.strip()]
        return texts[-1].strip()
    except Exception:
        return (a.get("lastAssistantMessage") or "(no message)").strip() + "\n[cut short: read this chat before relying on it]"


def chats():
    mine, leads, me = typed_by_sean(), coordinators(), os.environ.get("ORCA_AGENT_SESSION_ID")
    out, working = [], []
    for w in json.loads(run(["orca", "worktree", "ps", "--json"]))["result"]["worktrees"]:
        for a in w["agents"]:
            sid = a.get("orcaSessionId")
            if not sid or sid == me:
                continue
            state = a["state"]
            name = a.get("conversationName") or a.get("displayName") or a.get("taskTitle") or "untitled"
            if state == "working":
                if sid in mine or sid in leads:
                    working.append(f"{w['displayName']} / {name}")
            elif sid in mine or (sid in leads and time.time() * 1000 - a["stateStartedAt"] < RECENT_DAYS * 864e5) or (state != "done" and not a.get("parentPaneKey")):
                out.append((state == "done", -a["stateStartedAt"], w["displayName"], name, state, a, mine.get(sid)))
    out.sort(key=lambda x: x[:2])
    with cf.ThreadPoolExecutor(6) as pool:
        for row, text in zip(out, pool.map(last_message, [x[5] for x in out])):
            row[5]["lastAssistantMessage"] = text
    return out, working


def prs(repo, folder):
    cmd = ["gh", "pr", "list", "--repo", f"scoombes/{repo}", "--state", "open", "--limit", "50",
           "--json", "number,title,url,isDraft,reviewDecision,mergeStateStatus"]
    if repo in APP_REPOS:
        cmd = [str(TOKEN), "run", "--receipt-file", f"{folder}/{repo}.json", "--task", "WHAT-NEEDS-ME", "--repo", repo,
               "--allow-nondefault-repos", "--"] + cmd
    return [(repo, p) for p in json.loads(run(cmd)) if not p["isDraft"]]


def main():
    failed = []
    with tempfile.TemporaryDirectory() as folder, cf.ThreadPoolExecutor(9) as pool:
        chat_job = pool.submit(chats)
        jobs = {r: pool.submit(prs, r, folder) for r in APP_REPOS + OWN_LOGIN_REPOS}
        try:
            stopped, working = chat_job.result()
        except Exception as e:
            stopped, working = [], []
            failed.append(f"chats ({e})")
        found = []
        for repo, job in jobs.items():
            try:
                found += job.result()
            except Exception as e:
                failed.append(f"pull requests of {repo} ({str(e)[-120:]})")
    print(f"# STOPPED CHATS ({len(stopped)}): waiting ones first, then Sean's own chats and coordinators from the last {RECENT_DAYS} days")
    for _, _, space, name, state, a, typed in stopped:
        print(f"\n## {space} / {name}\nstate={state}, stopped {ago(a['stateStartedAt'])}, Sean last typed {ago(typed) if typed else 'never'}, id={a.get('orcaSessionId')}")
        text = (a.get("lastAssistantMessage") or "(no message)").strip()
        print(text if len(text) <= 1800 else text[:900] + "\n[...]\n" + text[-900:])
        if a.get("interactivePrompt"):
            print("OPEN QUESTION:", json.dumps(a["interactivePrompt"])[:1500])
    print("\n# STILL WORKING (Sean's chats and coordinators)\n" + ("\n".join(working) or "none"))
    print(f"\n# PULL REQUESTS NOT IN DRAFT ({len(found)})")
    for repo, p in found:
        print(f"{repo} #{p['number']} {p['title']} | review={p['reviewDecision'] or 'none'} merge={p['mergeStateStatus']} | {p['url']}")
    print("\n# COULD NOT CHECK\n" + ("\n".join(failed) or "nothing failed"))


if __name__ == "__main__":
    sys.exit(main())

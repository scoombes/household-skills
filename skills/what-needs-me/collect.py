#!/usr/bin/env python3
"""Print what may be waiting on Sean: chats that stopped, and pull requests ready for review. Read-only."""
import concurrent.futures as cf, json, os, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path

HOME = Path.home()
ORCA = HOME / "Library/Application Support/orca"
TOKEN = HOME / "household/household-infra/tools/agent-token/agent-token"
APP_REPOS = ["household-api", "household-infra", "household-web", "household-ios", "household-site", "household-translations", "ios-e2e"]
OWN_LOGIN_REPOS = ["housetools", "household-skills"]  # the only repos where agents may use Sean's gh login
OLD_DAYS = 7  # older chats are still listed, last: an unanswered question does not expire


def run(cmd, timeout=45):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.terminate()  # not kill: agent-token revokes its token on the way out, with slow retries
        try:
            p.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            p.kill()
            p.communicate()
        raise RuntimeError(f"timed out after {timeout} s")
    if p.returncode:
        raise RuntimeError((err or out).strip()[-200:])
    return out


def ago(ms):
    m = int((time.time() * 1000 - ms) / 60000)
    return f"{m} min ago" if m < 90 else f"{m // 60} h ago" if m < 2880 else f"{m // 1440} days ago"


def typed_by_sean():
    """Chats Sean typed in, with the time of the last message."""
    db = sqlite3.connect("file:" + str(ORCA / "agent-session-domain.db").replace(" ", "%20") + "?mode=ro", uri=True, timeout=2)
    try:
        return dict(db.execute(
            "select session_id, max(submitted_at) from journal_submission_attempts where ("
            "json_extract(admission_body_json,'$.typedBy.by')='device' or (json_extract(admission_body_json,'$.typedBy.by')='host' "
            "and json_extract(payload_json,'$.source.kind')='user')) group by session_id"))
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
        spoken = [i for i, x in enumerate(rows) if x.get("role") == "assistant" and isinstance(x.get("text"), str) and x["text"].strip()]
        # Orca can swap an oversized reply for a shortened system entry, so look at everything from the last reply on.
        cut = any(x.get("shortened") for x in rows[spoken[-1]:])
        return rows[spoken[-1]]["text"].strip() + ("\n[cut short: read this chat before relying on it]" if cut else "")
    except Exception:
        return (a.get("lastAssistantMessage") or "(no message)").strip() + "\n[cut short: read this chat before relying on it]"


def chats():
    mine, leads, me = typed_by_sean(), coordinators(), os.environ.get("ORCA_AGENT_SESSION_ID")
    out, working, gaps = [], [], []
    listing = json.loads(run(["orca", "worktree", "ps", "--limit", "1000", "--json"]))["result"]
    if listing.get("truncated"):
        gaps.append("some workspaces: Orca cut its list short")
    omitted = (listing.get("hostScope") or {}).get("omittedHostIds")
    if omitted:
        gaps.append(f"workspaces on other computers: {', '.join(omitted)}")
    for w in listing["worktrees"]:
        for a in w["agents"]:
            sid = a.get("orcaSessionId")
            if not sid or sid == me:
                continue
            state = a["state"]
            name = a.get("conversationName") or a.get("displayName") or a.get("taskTitle") or "untitled"
            if state == "working":
                if sid in mine or sid in leads:
                    working.append(f"{w['displayName']} / {name}")
            elif sid in mine or sid in leads or (state != "done" and not a.get("parentPaneKey")):
                out.append((state == "done", -a["stateStartedAt"], w["displayName"], name, state, a, mine.get(sid)))
    out.sort(key=lambda x: x[:2])
    with cf.ThreadPoolExecutor(6) as pool:
        for row, text in zip(out, pool.map(last_message, [x[5] for x in out])):
            row[5]["lastAssistantMessage"] = text
    return out, working, gaps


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
            stopped, working, gaps = chat_job.result()
            failed += gaps
        except Exception as e:
            stopped, working = [], []
            failed.append(f"chats ({e})")
        found = []
        for repo, job in jobs.items():
            try:
                found += job.result()
            except Exception as e:
                failed.append(f"pull requests of {repo} ({str(e)[-120:]})")
    try:
        listed = json.loads(run([sys.executable, str(Path(__file__).with_name("needs.py")), "list"]))
    except Exception as e:
        listed = []
        failed.append(f"the chats marked as needing Sean ({str(e)[-120:]})")
    print(f"# MARKED BY THEIR AGENT AS NEEDING SEAN ({len(listed)})")
    for e in listed:
        print(f"{e['starred']} | {e['what']} | minutes={e['minutes']} where={e['where']} | since {ago(e['since'])} | id={e['chat']}")
    print(f"\n# STOPPED CHATS ({len(stopped)}): waiting ones first, then Sean's own chats and coordinators, newest first")
    for _, _, space, name, state, a, typed in stopped:
        old = " OLD" if time.time() * 1000 - a["stateStartedAt"] > OLD_DAYS * 864e5 else ""
        print(f"\n## {space} / {name}\nstate={state}{old}, stopped {ago(a['stateStartedAt'])}, Sean last typed {ago(typed) if typed else 'never'}, id={a.get('orcaSessionId')}")
        print(a["lastAssistantMessage"])
        if a.get("interactivePrompt"):
            print("OPEN QUESTION:", json.dumps(a["interactivePrompt"])[:1500])
    print("\n# STILL WORKING (Sean's chats and coordinators)\n" + ("\n".join(working) or "none"))
    print(f"\n# PULL REQUESTS NOT IN DRAFT ({len(found)})")
    for repo, p in found:
        print(f"{repo} #{p['number']} {p['title']} | review={p['reviewDecision'] or 'none'} merge={p['mergeStateStatus']} | {p['url']}")
    print("\n# COULD NOT CHECK\n" + ("\n".join(failed) or "nothing failed"))


if __name__ == "__main__":
    sys.exit(main())

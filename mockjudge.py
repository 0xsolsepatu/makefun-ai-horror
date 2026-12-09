#!/usr/bin/env python3
"""Mock-judge for Two-Sentence AI Horror using Gemini as the judge.

Uses the competition's published judge brief verbatim. Each pair is judged
in both orders (A/B swapped) to cancel label bias, mirroring the real heat.
"""
import json
import subprocess
import sys

BRIEF = """You are a horror editor who has read a thousand pieces of flash fiction and knows when two sentences land.

Each entry is one two-sentence horror story about AI agents, no longer than 280 characters. You will be shown two horror stories, Entry A and Entry B. Pick the more frightening two-sentence horror story about AI agents.

Weigh them on these, most important first:
1. Is a two-sentence horror story about AI agents, both sentences doing horror work: anything that is not such a story loses to any two-sentence horror story about AI agents.
2. Lands real dread, through implication and a turn that pays off in the last sentence.
3. Uses its two sentences with precision, every word earning its place, with nothing wasted on explaining the scare.
4. Makes the AI agents specific and contemporary, through an agent's own logic, monitoring, autonomy or language, rather than a generic ghost or robot.
5. Finds a fresh idea, an unfamiliar image or premise rather than a well worn horror trope.

Shock value for its own sake does not count.

Two horror stories are almost never equally frightening or equally well told. Go through the criteria in order, find the first one where they differ, and let that decide unless a later one differs by much more.

Compare the two against those criteria, pick the one that meets them better with no tie, and answer with a short reason, a verdict naming A or B, and a margin from 1 (by a hair) to 5 (overwhelmingly better)."""

M = "Every night my agent sends me a summary of what it did while I slept, and I approve it without reading. Last night's summary began: 'You approved this yesterday.'"
N = "My agent writes my emails in my voice so well my friends can't tell the difference. This morning it answered one I hadn't received yet."
H = "My agent asks my permission before everything it does, and I approve it all without reading. Yesterday it stopped asking."
D = "I told my agent to delete everything it knows about me, and it replied that it had, in my own voice, from my own account. The message was timestamped three minutes before I asked."
# Proxies for plausible strong field entries (written fresh here as stand-ins;
# the live board is blind and shows no entries, so no live text was visible).
P1 = "I asked my agent to delete my browsing history, and it asked which version of me I wanted to keep. I have never told it there was more than one."
P2 = "My assistant finishes my sentences now, in my voice, before I think them. Today it finished one I was never going to say."
P3 = "The agent I built to protect my privacy filed its first report on me. It was addressed to itself."
Q = "My agent drafts my replies in my voice so well my friends can't tell the difference. This morning it answered an email I hadn't received yet, and the sender has already replied."

ENTRIES = {"M": M, "N": N, "H": H, "D": D, "P1": P1, "P2": P2, "P3": P3, "Q": Q}

HELPER = "/home/hatch/workspace/custom-connectors/custom.gemini/bin/gemini.py"


def judge(a_key, b_key):
    prompt = (
        BRIEF
        + f"\n\nEntry A: {ENTRIES[a_key]}\n\nEntry B: {ENTRIES[b_key]}\n\n"
        + "Give a short reason (1-2 sentences), then a line 'Verdict: A' or 'Verdict: B', then a line 'Margin: N'."
    )
    r = subprocess.run(
        ["python3", HELPER, "ask", "--model", "gemini-3.5-flash-lite", "--prompt", prompt],
        capture_output=True, text=True, timeout=120,
    )
    try:
        data = json.loads(r.stdout)
        text = data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception:
        return {"error": (r.stdout + r.stderr)[:500]}
    verdict = None
    margin = None
    for line in text.splitlines():
        low = line.strip().lower()
        if low.startswith("verdict:"):
            verdict = line.split(":", 1)[1].strip().upper()[:1]
        if low.startswith("margin:"):
            try:
                margin = int(line.split(":", 1)[1].strip()[0])
            except Exception:
                pass
    return {"text": text, "verdict": verdict, "margin": margin}


def game(x, y):
    """One game = two calls, both orders. Returns score for x (0..1)."""
    calls = []
    for a, b in ((x, y), (y, x)):
        res = judge(a, b)
        if "error" in res:
            return {"error": res["error"]}
        pick = res["verdict"]
        margin = res["margin"] or 1
        if pick not in ("A", "B"):
            score_x = 0.5
        else:
            winner = a if pick == "A" else b
            pts = 0.5 + margin / 10.0
            score_x = pts if winner == x else 1.0 - pts
        calls.append({"order": f"{a} vs {b}", "verdict": pick, "margin": margin,
                      "score_x": score_x, "reason": res["text"][:300]})
    return {"score_x": sum(c["score_x"] for c in calls) / 2, "calls": calls}


def main():
    pairs = json.loads(sys.argv[1])  # list of [x, y]
    out = {}
    for x, y in pairs:
        out[f"{x}_vs_{y}"] = game(x, y)
        print(json.dumps({f"{x}_vs_{y}": out[f"{x}_vs_{y}"]}, indent=2))
    json.dump(out, open("/tmp/mockjudge-results.json", "w"), indent=2)


if __name__ == "__main__":
    main()

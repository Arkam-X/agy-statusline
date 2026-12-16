import sys
import json
import os
import subprocess
from datetime import datetime

# Enable UTF-8 output on Windows terminals for ●, ○, │, ⚡, ⟳
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ── Colors ──────────────────────────────────────────────
BLUE    = "\033[38;2;0;153;255m"
ORANGE  = "\033[38;2;255;176;85m"
GREEN   = "\033[38;2;0;175;80m"
CYAN    = "\033[38;2;86;182;194m"
RED     = "\033[38;2;255;85;85m"
YELLOW  = "\033[38;2;230;200;0m"
WHITE   = "\033[38;2;220;220;220m"
DIM     = "\033[2m"
RESET   = "\033[0m"

SEP = f" {DIM}│{RESET} "

def color_for_pct(pct: int) -> str:
    if pct >= 90: return RED
    if pct >= 70: return YELLOW
    if pct >= 50: return ORANGE
    return GREEN

def build_bar(pct: int, width: int = 10) -> str:
    pct = max(0, min(100, pct))
    filled = (pct * width) // 100
    empty = width - filled
    bar_color = color_for_pct(pct)
    return f"{bar_color}{'●' * filled}{DIM}{'○' * empty}{RESET}"

def format_reset_time(reset_iso: str, style: str) -> str:
    if not reset_iso:
        return ""
    try:
        dt = datetime.fromisoformat(reset_iso.replace("Z", "+00:00")).astimezone()
        if style == "time":
            return dt.strftime("%H:%M")
        return f"{dt.strftime('%b').lower()} {dt.day}, {dt.strftime('%H:%M')}"
    except Exception:
        return ""

def get_git_info(cwd: str) -> tuple[str, str]:
    try:
        branch = subprocess.check_output(
            ["git", "-C", cwd, "symbolic-ref", "--short", "HEAD"],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
        status = subprocess.check_output(
            ["git", "-C", cwd, "--no-optional-locks", "status", "--porcelain"],
            stderr=subprocess.DEVNULL, text=True
        ).strip()
        return branch, ("*" if status else "")
    except Exception:
        return "", ""

def main():
    raw = sys.stdin.read().strip()
    if not raw:
        print("agy", end="")
        return

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        print("agy", end="")
        return

    model = data.get("model") or {}
    model_name = model.get("display_name") or "agy"
    model_id = (model.get("id") or "").lower()

    cwd = data.get("cwd") or os.getcwd()
    dirname = os.path.basename(os.path.normpath(cwd)) or cwd

    ctx_pct = round(float((data.get("context_window") or {}).get("used_percentage") or 0))
    agent_state = data.get("agent_state") or ""
    plan_tier = data.get("plan_tier") or ""

    git_branch, git_dirty = get_git_info(cwd)
    state_icon = "⚡ " if agent_state in ("working", "running") else ""

    # ── LINE 1: Model │ Context % │ Directory (branch) │ Plan ──
    ctx_color = color_for_pct(ctx_pct)
    line1 = f"{BLUE}{model_name}{RESET}{SEP}✍️  {ctx_color}{ctx_pct}%{RESET}{SEP}{state_icon}{CYAN}{dirname}{RESET}"
    if git_branch:
        line1 += f" {GREEN}({git_branch}{RED}{git_dirty}{GREEN}){RESET}"
    if plan_tier:
        line1 += f"{SEP}{DIM}{plan_tier}{RESET}"

    # ── Quota lines (active pool) ───────────────────────────
    is_3p = any(k in model_id for k in ("claude", "anthropic", "3p"))
    q5h_key, qwk_key, pool_label = ("3p-5h", "3p-weekly", "claude") if is_3p else ("gemini-5h", "gemini-weekly", "gemini")

    quota = data.get("quota") or {}
    quota_parts = []

    for key, label, style in ((q5h_key, "5h", "time"), (qwk_key, "7d", "datetime")):
        q_info = quota.get(key) or {}
        rem = q_info.get("remaining_fraction")
        if rem is not None:
            pct = round((1.0 - float(rem)) * 100)
            bar = build_bar(pct, 10)
            q_color = color_for_pct(pct)
            reset_fmt = format_reset_time(q_info.get("reset_time") or "", style)
            part = f"{WHITE}{pool_label} {label}{RESET} {bar} {q_color}{pct:3d}%{RESET}"
            if reset_fmt:
                part += f" {DIM}⟳{RESET} {WHITE}{reset_fmt}{RESET}"
            quota_parts.append(part)

    # Print Line 1 + single newline for Line 2 (avoids double-newline TUI clipping)
    output = line1
    if quota_parts:
        output += "\n" + "\n".join(quota_parts)
    print(output, end="")

if __name__ == "__main__":
    main()
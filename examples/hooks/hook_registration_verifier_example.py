#!/usr/bin/env python3
"""
Claude Code Hook: Hook Registration Verifier
============================================
This hook runs as a SessionStart hook. It reads the settings files that registered
your hooks and reports any whose command points at a script that is missing or not
executable.

Hook registration fails open. A hook whose script has been moved, renamed, or left
without the execute bit is not reported at startup and does not fire -- so a session
with a broken guard looks exactly like a session with a working one. "I configured a
hook" and "a hook is armed" are two different claims, and only the second one matters.

It writes to stderr, which SessionStart shows to the user only, because a person has to
fix a broken path and Claude cannot. It writes nothing to stdout: stdout from a
SessionStart hook is added to Claude's context, and the state of your hook registration
is not something the model needs or should act on.

It is silent when every hook is reachable. A hook that speaks on every session gets
uninstalled. The cost of that silence is worth stating plainly: silence means either
"all reachable" or "this verifier did not run either". Break one path on purpose once
and confirm you see the warning -- that is the only way to know it works.

What it does NOT check: whether a reachable hook does the right thing. A script that
exists, is executable, and exits 0 on everything passes here. Whether it refuses what
it should refuse is a question for that script's own test.

Read more about hooks here: https://code.claude.com/docs/en/hooks

Make sure to change your path to your actual script.

{
  "hooks": {
    "SessionStart": [
      {
        "matcher": "startup",
        "hooks": [
          {
            "type": "command",
            "command": "python3 /path/to/claude-code/examples/hooks/hook_registration_verifier_example.py"
          }
        ]
      }
    ]
  }
}

"""

import json
import os
import shlex
import sys
from pathlib import Path

# Settings files are merged by Claude Code, lowest precedence first. A hook registered
# in a file this list omits is invisible to this check.
_SETTINGS_FILES = [
    Path.home() / ".claude" / "settings.json",
    Path(".claude") / "settings.json",
    Path(".claude") / "settings.local.json",
]

# Interpreters and launchers are not the script whose reachability matters.
_LAUNCHERS = {"python", "python3", "bash", "sh", "zsh", "node", "env", "uv", "uvx"}


def _script_from_command(command: str):
    """Return (script path, was_launched) for a hook command, or None if there isn't one.

    `was_launched` is True when an interpreter precedes the script. That decides which
    permission matters: a launched script only needs to be readable, a directly invoked
    one needs the execute bit.

    A hook command is a shell string: it may carry an interpreter, flags, a pipeline, or
    an inline expression. Anything this cannot resolve is reported as unresolved rather
    than guessed at, because a wrong guess here reads as a passing check.
    """
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    launched = False
    for token in tokens:
        if token.startswith("-"):
            continue
        if Path(token).name in _LAUNCHERS:
            launched = True
            continue
        if "/" in token or token.endswith((".py", ".sh", ".js", ".ts")):
            # Claude Code sets CLAUDE_PROJECT_DIR and friends in the hook's environment,
            # so expand before testing. An unexpanded variable looks exactly like a
            # missing file, which is a false alarm that teaches people to ignore this.
            return Path(os.path.expandvars(token)).expanduser(), launched
    return None


def _problems():
    found = []
    for settings_file in _SETTINGS_FILES:
        try:
            data = json.loads(settings_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        for event, entries in (data.get("hooks") or {}).items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                for hook in entry.get("hooks", []):
                    if hook.get("type") != "command":
                        continue
                    command = hook.get("command", "")
                    resolved = _script_from_command(command)
                    if resolved is None:
                        found.append((event, "unresolved path in command", command))
                        continue
                    script, launched = resolved
                    if not script.exists():
                        found.append((event, "missing", str(script)))
                    elif launched and not os.access(script, os.R_OK):
                        # An interpreter reads the file, so the execute bit is irrelevant
                        # here -- only readability is. Requiring +x would report the
                        # documented "python3 script.py" form as broken.
                        found.append((event, "not readable", str(script)))
                    elif not launched and not os.access(script, os.X_OK):
                        found.append((event, "not executable", str(script)))
    return found


def main():
    try:
        json.load(sys.stdin)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON input: {e}", file=sys.stderr)
        # Exit code 1 shows stderr to the user but not to Claude
        sys.exit(1)

    problems = _problems()
    if problems:
        print("Hook registration check: these hooks will not fire.", file=sys.stderr)
        for event, reason, detail in problems:
            print(f"• {event}: {reason} -- {detail}", file=sys.stderr)
        print("A hook that cannot run does not warn and does not block.", file=sys.stderr)

    # Always exit 0. SessionStart cannot block, and a non-zero exit here would report a
    # configuration problem as a failure of the session that found it.
    sys.exit(0)


if __name__ == "__main__":
    main()

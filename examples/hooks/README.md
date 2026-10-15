# Hook Examples

Example Claude Code hooks. Use these as starting points — adjust them to fit your needs.

Hooks are shell commands that run at points in Claude Code's lifecycle. They receive JSON on stdin and signal back through their exit code and output. See the [hooks documentation](https://code.claude.com/docs/en/hooks) for the available events, the input fields for each, and what each exit code means for that event.

## Examples

> [!WARNING]
> These examples are community-maintained snippets which may be unsupported or incorrect. You are responsible for the correctness of your own hook configuration.

| Example | Event | What it does |
|---------|-------|--------------|
| [`bash_command_validator_example.py`](./bash_command_validator_example.py) | `PreToolUse` | Blocks bash commands that match validation rules, suggesting `rg` over `grep` |
| [`hook_registration_verifier_example.py`](./hook_registration_verifier_example.py) | `SessionStart` | Warns the user if any registered hook points at a script that is missing or unreadable |

Each file's docstring carries the `settings.json` block that registers it. Change the path in that block to wherever you actually keep the script.

## Tips

- **Hook registration fails open.** A hook whose script has been moved, renamed, or left unreadable does not warn at startup and does not fire — so a session with a broken guard looks the same as a session with a working one. `hook_registration_verifier_example.py` exists for that reason.
- **Which permission a script needs depends on how it is invoked.** `python3 /path/to/hook.py` only needs the file to be readable, because the interpreter reads it. `/path/to/hook.py` on its own needs the execute bit.
- **Test a hook by piping its input to it directly**, rather than by starting a session and hoping. The documented input fields for each event are in the hooks documentation, and a hook that cannot parse a payload exits non-zero on a one-line probe:
  ```
  printf '%s' '{"tool_name":"Bash","tool_input":{"command":"grep foo"}}' | python3 bash_command_validator_example.py
  ```
- **Probe both directions.** Confirm the hook refuses what it should refuse *and* allows what it should allow. A hook that refuses everything passes any check that only looks for refusals.
- **Exit code meanings differ by event.** Exit 2 blocks the tool call for `PreToolUse`, but several events cannot block at all — `SessionStart` among them. Check the per-event table in the documentation before relying on a blocking exit.

## Full Documentation

See https://code.claude.com/docs/en/hooks for complete documentation on hook events, input fields, output handling, and configuration.

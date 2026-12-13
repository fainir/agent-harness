# Check the release notes before closing a task

A release note should say what changed. Use this exercise in a disposable checkout to see a missing note fail its check, then have Agent Harness finish the task and show the passing check.

Create a sandbox with a one-line release note and an acceptance command. These commands work in Bash or Zsh with Git.

```bash
trial_dir=$(mktemp -d)
cd "$trial_dir"
git init -q
printf '%s\n' '# Release notes' > RELEASE_NOTES.md
grep -Fx 'Exported reports keep their original dates.' RELEASE_NOTES.md
```

The check exits with status 1 because the expected line is absent. Start your agent with Agent Harness installed in this sandbox. Give it this task.

```text
Update RELEASE_NOTES.md with the line
Exported reports keep their original dates.
Run grep -Fx 'Exported reports keep their original dates.' RELEASE_NOTES.md.
In the closing report, give the command and its exit status.
```

Check the result yourself from the same directory.

```bash
grep -Fx 'Exported reports keep their original dates.' RELEASE_NOTES.md
```

It prints the new line and exits with status 0. If the agent's report omits the check, ask it to run the command and show the result before closing.

## Run a second release check

Open a fresh session on the next release. Change the expected line to `PDF previews show the page count.` and repeat the check. It should fail before the new note and pass afterward. Carry the verification into a release in your own repository by using its documented docs command.

If you share the result in [Issues](https://github.com/fainir/agent-harness/issues), a failed check followed by a pass is enough. Leave out release text from private repositories.

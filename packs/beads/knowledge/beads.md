# Beads (bd)

Beads keeps a list of tasks inside a project folder, in `.beads/`. It needs a Git repository.

```
git init myproject
cd myproject
bd init --skip-agents
bd create "Write the report" -p 1
bd list
bd ready
bd close <id>
```

`bd ready` lists the tasks that nothing blocks. `bd dep add <id> <other id>` says that one task waits for another.
`bd --help` lists every command.

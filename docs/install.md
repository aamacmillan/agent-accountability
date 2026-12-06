# Install

The plugin root is this repository. The skill is `skills/agent-accountability/`. The Python package is installed from the same checkout.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Python 3.10 or newer is required. The package depends on `jsonschema`. Development installs add pytest, coverage, PyYAML, and Ruff.

The repository is private. A GitHub install works for an account that can read `aamacmillan/agent-accountability`.

## Claude Code

The marketplace file is `.claude-plugin/marketplace.json`. The plugin manifest is `.claude-plugin/plugin.json`. From a shell, with a checkout or with access to the private repository:

```bash
claude plugin marketplace add aamacmillan/agent-accountability
claude plugin install agent-accountability@agent-accountability
```

From a local checkout, add the directory that contains `.claude-plugin/`:

```bash
claude plugin marketplace add /absolute/path/to/agent-accountability
claude plugin install agent-accountability@agent-accountability
```

Inside a Claude Code session the same marketplace add is `/plugin marketplace add` with the same argument. Loading the checkout in place also works:

```bash
claude --plugin-dir /absolute/path/to/agent-accountability
```

The skill's scripts call `agent_accountability`. Install the package into the environment that will run them.

## Cursor

Cursor reads `SKILL.md` directories from the project folders `.cursor/skills/` and `.agents/skills/`, and from the user folder `~/.cursor/skills/`. Copy the skill directory and keep `scripts/`, `references/`, and `assets/` with `SKILL.md`:

```bash
mkdir -p .cursor/skills
cp -a skills/agent-accountability .cursor/skills/agent-accountability
```

The `name` in the frontmatter is `agent-accountability`, which matches the folder name. Install the Python package in the environment the agent uses when it runs the scripts.

## Other readers of SKILL.md

The layout follows the Agent Skills specification at <https://agentskills.io/specification>: one directory, `SKILL.md` with `name` and `description`, plus `scripts/`, `references/`, and `assets/`. Point the reader at `skills/agent-accountability/SKILL.md`.

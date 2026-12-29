"""Copy .agents/skills, which Codex and Antigravity read, to .claude/skills, which Claude Code reads."""

import shutil
from pathlib import Path

root = Path(__file__).resolve().parent.parent
shutil.rmtree(root / ".claude/skills", ignore_errors=True)
shutil.copytree(root / ".agents/skills", root / ".claude/skills")

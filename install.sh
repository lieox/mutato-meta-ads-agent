#!/usr/bin/env bash
# mutato: התקנה ל-Claude Code.
# קבצים קיימים מגובים. הקבצים שלך (זיכרון, מוסכמות, חוקי חשבון, תיקי לקוחות, מספרי עסק, .env, דוחות) לא נדרסים.
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_DIR="$HOME/.claude"
HOME_DIR="$CLAUDE_DIR/mutato"
BACKUP_DIR="$CLAUDE_DIR/.mutato-backups/$(date +%Y%m%d-%H%M%S)"

backup() {  # נתיב יחסי ל-~/.claude
  if [ -e "$CLAUDE_DIR/$1" ]; then
    mkdir -p "$BACKUP_DIR/$(dirname "$1")"
    cp -R "$CLAUDE_DIR/$1" "$BACKUP_DIR/$1"
  fi
}

backup "mutato/knowledge"
backup "mutato/tools"
mkdir -p "$CLAUDE_DIR/agents" "$CLAUDE_DIR/commands" "$CLAUDE_DIR/skills" \
         "$HOME_DIR/knowledge/playbooks" "$HOME_DIR/knowledge/clients" "$HOME_DIR/tools"

for f in agents/mutato.md commands/mutato.md; do
  backup "$f"
  rm -f "$CLAUDE_DIR/$f"
  cp "$SRC/$f" "$CLAUDE_DIR/$f"
done

for skill in "$SRC"/skills/*/; do
  name="$(basename "$skill")"
  backup "skills/$name"
  rm -rf "$CLAUDE_DIR/skills/$name"
  cp -R "$SRC/skills/$name" "$CLAUDE_DIR/skills/$name"
done

cp "$SRC"/tools/*.py "$HOME_DIR/tools/"
cp "$SRC"/knowledge/playbooks/*.md "$HOME_DIR/knowledge/playbooks/"
for f in index.md work-rules.md account-rules.example.json; do
  cp "$SRC/knowledge/$f" "$HOME_DIR/knowledge/$f"
done
for f in memory.md conventions.md clients/index.md; do
  [ -e "$HOME_DIR/knowledge/$f" ] || cp "$SRC/knowledge/$f" "$HOME_DIR/knowledge/$f"
done

echo "הותקן ב-$CLAUDE_DIR"
[ -d "$BACKUP_DIR" ] && echo "גיבוי של מה שהיה: $BACKUP_DIR"
cat <<MSG

הצעדים הבאים:
1. טוקן:        cp "$SRC/.env.example" "$HOME_DIR/.env" && chmod 600 "$HOME_DIR/.env"  ואז למלא אותו
2. חוקי חשבון:  cp "$HOME_DIR/knowledge/account-rules.example.json" "$HOME_DIR/knowledge/account-rules.json"  ואז למלא אותו
3. להפעיל מחדש את Claude Code ולכתוב /mutato
MSG

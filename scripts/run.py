"""Cross-platform launcher. Reads only known variables; never shell-evaluates .env."""
import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
os.chdir(root)
sys.path.insert(0, str(root))
if (root / '.env').exists():
    for line in (root / '.env').read_text().splitlines():
        key, sep, value = line.partition('=')
        if sep and key in {'APP_TOKEN', 'AGENT_MODE', 'ANTHROPIC_API_KEY', 'CLAUDE_MODEL', 'DB_PATH'}:
            os.environ.setdefault(key, value.strip().strip('"').strip("'"))
if not os.getenv('APP_TOKEN'):
    sys.exit('Create .env from .env.example and set APP_TOKEN first. See README.md.')
import uvicorn
uvicorn.run('app.main:create_app', factory=True, host='127.0.0.1', port=8000, workers=1)

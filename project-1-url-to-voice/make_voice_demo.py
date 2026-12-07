"""Prepare a static Retell widget page using a PUBLIC key, never an API secret."""
import json
import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

root = Path(__file__).resolve().parent
load_dotenv(root.parent / '.env')
load_dotenv(root / '.env', override=True)
key = os.getenv('RETELL_PUBLIC_KEY', '').strip()
agent = os.getenv('RETELL_DEMO_AGENT_ID', '').strip()
if not key or not agent:
    raise SystemExit('Set RETELL_PUBLIC_KEY and RETELL_DEMO_AGENT_ID in .env first. Do not use your secret API key.')
if key == os.getenv('RETELL_API_KEY', '').strip():
    raise SystemExit('RETELL_PUBLIC_KEY must be a separate public key, not your secret API key.')
if not agent.startswith('agent_'):
    raise SystemExit('RETELL_DEMO_AGENT_ID should start with agent_.')
output = root / 'voice-demo-output'
output.mkdir(exist_ok=True)
shutil.copyfile(root / 'voice_demo' / 'index.html', output / 'index.html')
# Escape HTML-sensitive characters so configuration cannot break out of a script context.
config = json.dumps({'publicKey': key, 'agentId': agent}, ensure_ascii=True).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
(output / 'config.js').write_text('window.VOICE_DEMO = ' + config + ';\n', encoding='utf-8')
print('Voice page ready in voice-demo-output/. Serve over localhost or HTTPS.')

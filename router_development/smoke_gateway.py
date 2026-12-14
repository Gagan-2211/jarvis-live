"""Smoke real Qwen and durable chat through the canonical gateway in a temporary Hermes profile."""

import asyncio
import json
import os
import signal
import time
from pathlib import Path
from uuid import uuid4

from hermes_cli.gateway_client import connect_gateway

home = Path(os.environ['HERMES_HOME']).resolve()
if home.name != 'profile' or home.parent.parent != Path('/tmp') or not home.parent.name.startswith('jarvis-route.'):
    raise SystemExit('Use a new /tmp/jarvis-route.*/profile fixture for this smoke test.')
if (home / 'gateway.pid').exists():
    raise SystemExit('The smoke test needs a fresh fixture with no existing gateway.')
route = {'provider': 'jarvis-local', 'model': 'qwen2.5:3b'}


async def turn(client, session, text, request_id):
    start = time.monotonic()
    accepted = await client.rpc('prompt.submit', session_id=session, text=text, submission_id=request_id,
                                model_override=route)
    admission = accepted['admission_id']
    async with asyncio.timeout(65):
        while True:
            event = await client.events.get()
            if isinstance(event, Exception):
                raise event
            params = event.get('params') or {}
            payload = params.get('payload') or {}
            if params.get('type') == 'message.complete' and (params.get('admission_id') or payload.get('admission_id')) == admission:
                assert payload.get('status') == 'complete', {k: payload.get(k) for k in ('status', 'outcome', 'text')}
                print(f'Qwen admission completed in {time.monotonic()-start:.1f}s', flush=True)
                return payload['text'], accepted


async def test():
    async with connect_gateway() as client:
        description = await client.rpc('runtime.describe')
        assert 'jarvis-local-ollama-v1' in description['capabilities']
        created = await client.rpc('session.create', source='gui', cwd=str(home.parent/'workspace'), title='Routing smoke')
        session = created.get('session_id') or created['ref']['session_id']
        await client.rpc('session.resume', session_id=session)
        first_id = str(uuid4())
        first, accepted = await turn(client, session, 'Remember that the project codeword is AMBER-17. Reply "Stored" only.', first_id)
        replayed = await client.rpc('prompt.submit', session_id=session,
            text='Remember that the project codeword is AMBER-17. Reply "Stored" only.',
            submission_id=first_id, model_override=route)
        assert replayed['admission_id'] == accepted['admission_id']
        second, _ = await turn(client, session, 'What is the exact project codeword? Reply with the codeword only.', str(uuid4()))
        assert 'AMBER-17' in second.upper(), second
    async with connect_gateway() as client:
        resumed = await client.rpc('session.resume', session_id=session)
        rows = resumed['messages']
        assert sum(row.get('role') == 'user' for row in rows) == 2, [row.get('role') for row in rows]
        assert sum(row.get('role') == 'assistant' for row in rows) == 2, [row.get('role') for row in rows]
        assert any('AMBER-17' in str(row.get('content', '')) for row in rows if row.get('role') == 'assistant')
        print('Actual local Qwen context, durable same-session transcript, reconnect and deduplication passed.', flush=True)


def clean():
    try:
        pid = json.loads((home/'gateway.pid').read_text())['pid']
        proc = Path('/proc')/str(pid)
        argv = (proc/'cmdline').read_bytes().split(b'\0')
        env = (proc/'environ').read_bytes().split(b'\0')
        if b'gateway' in argv and b'run' in argv and f'HERMES_HOME={home}'.encode() in env:
            os.kill(pid, signal.SIGTERM)
    except (OSError, KeyError, ValueError):
        pass


try:
    asyncio.run(test())
finally:
    clean()

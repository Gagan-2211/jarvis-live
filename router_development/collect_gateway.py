from pathlib import Path
import subprocess, zipfile
root=Path.home()/ 'JARVIS_LIVE/interfaces/jarvis-hud'
patterns=['apps/desktop/src/app/session/hooks/use-prompt-actions*','apps/desktop/src/app/session/hooks/use-model-controls*','apps/desktop/src/api/canonical*','apps/desktop/src/api/*gateway*','apps/desktop/src/app/gateway/hooks/use-gateway-request*','apps/desktop/src/app/chat/session-view*','apps/shared/src/gateway-contract*','gateway/session_cli_turn.py','gateway/session_authority.py','gateway/session_controls.py','gateway/run_turn_prepare.py','gateway/run_turn_runner.py','gateway/run_agent_cache.py','gateway/session_local_inventory.py','gateway/session_mutation_model.py','hermes_cli/gateway_agent.py','agent/agent_runtime_helpers.py','hermes_cli/fallback_config.py']
import fnmatch
tracked=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
files=[p for p in tracked if any(fnmatch.fnmatchcase(p,x) for x in patterns) and (root/p).is_file() and not (root/p).is_symlink()]
# Include tracked files that define or relay the canonical override, usage and prompt contract.
search=subprocess.run(['git','grep','-l','-E',r'model_override|session\.account_usage|prompt\.submit','--','apps/desktop/src/api','apps/desktop/src/app/session/hooks/use-prompt-actions','apps/shared/src','gateway/session*'],cwd=root,capture_output=True,text=True)
for p in search.stdout.splitlines():
    if p in tracked and (root/p).is_file() and not (root/p).is_symlink(): files.append(p)
out=Path.home()/'Downloads/JARVIS_gateway_contract.zip';out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(set(files)): z.write(root/p,p)
print(f'Exported {len(set(files))} source files to {out}')

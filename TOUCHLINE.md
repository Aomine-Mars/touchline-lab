# Touchline Lab TL-001 — owner preview

Derived from FM27 Analyst by Moj, version 1.0.3f (upstream commit 69265a6aba3710c3c39cdafcb9b14e61b59cb9ac). GPL-3.0 applies; the upstream LICENSE and attribution are retained. This preview does not modify the game reader, capture engine or offset profiles.

## Install separately on Windows

1. Download the **tl-001-foundation** branch ZIP, extract to a new folder e.g. Documents\Touchline-Lab. Never extract over FM27 Analyst.
2. With the original Analyst closed (Settings > App > Quit), run `install.bat` in the new folder. This creates Touchline Lab shortcuts, not FM27 Analyst shortcuts.
3. Run Touchline Lab. Alternatively double-click `start.bat`. Open http://127.0.0.1:8785/touchline.
4. Load your Leicester save. Search for and select your club, then capture. The first capture can take time.
5. Keep Ollama running. The default uses http://127.0.0.1:11434/v1 and qwen3:4b-instruct, no API key. Generate a rotation brief on the new dashboard.

Local data: `data-touchline/` (ignored by Git). Original data is not imported or migrated. Port 8785, hotkey Ctrl+Alt+T; auto capture is initially off. Remote services off initially. Existing full-feature upstream screens are retained under the navigation links, including coach settings. Do not enable remote access during this preview. The compact brief is restricted to a loopback provider and does not use full squad context/history or tools. The local HTTP read timeout is 600 seconds, not an end-to-end latency guarantee.

## Acceptance checklist

- Original installation and data remain intact; both folders distinct.
- Touchline Lab opens on port 8785, shortcut name is distinct.
- Game build 038b16511c29 self-check passes and Leicester capture completes.
- Compare three player attributes/condition and one fixture with the game.
- Search and filter squad readiness; verify injury flags.
- AI status shows local model; generate brief and record elapsed time, any errors and whether advice matches captured data. Test cancel.
- Quit and restart; the captured squad persists. Old Analyst history still available separately.
- Run `.venv\Scripts\python.exe -m pip install -r requirements-dev.txt` and `.venv\Scripts\python.exe -m pytest -q` from the new folder.

Stop at owner acceptance. No production/main merge or remote deployment. Native Windows testing is required; Linux checks alone do not validate game capture.

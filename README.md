# WinSCP Suite

A consolidated WinSCP automation toolkit for FTPS transfers. It provides GUI apps and CLI commands for download, upload, and mirroring workflows, all driven by a single config file.

## Highlights
- One shared `config.json` for all tools
- GUI apps for scheduled download/upload and two-way mirroring
- CLI entrypoint for one-shot tasks
- Logs written to local files (no secrets in repo)

## Tools
- **Simple Download**: One-shot download of a specific file.
- **Porttable Download (GUI)**: Periodic download of a specific remote file.
- **Porttable Upload (GUI)**: Periodic upload of a selected file.
- **MMR Transfer (GUI)**: Mirror source to local and then to destination, with drag-and-drop into `Others/`.

## Requirements
- Python 3.10+
- WinSCP `WinSCP.com` placed under `WinSCP/`
- Optional: `tkinterdnd2` for drag-and-drop

## Install
```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuration
1. Copy `config.example.json` to `config.json`.
2. Fill in your server details and credentials.
3. Keep `config.json` local only (gitignored).

## Run
```
$env:PYTHONPATH = "src"
python -m winscp_suite.cli simple-download --config config.json
python -m winscp_suite.cli porttable-download --config config.json
python -m winscp_suite.cli porttable-upload --config config.json
python -m winscp_suite.cli mmr-transfer --config config.json
```

You can also use:
```
.\scripts\run.ps1
```

## Logs
- `process.log`: Latest WinSCP output
- `history.log`: Sync history for periodic tools
- `errors.txt`: Errors for MMR tool

## Project Layout
- `src/winscp_suite/cli.py`: CLI entrypoint
- `src/winscp_suite/tools/`: Individual tools
- `src/winscp_suite/config.py`: Config loader
- `config.example.json`: Template config

## Security
- Never commit `config.json`.
- Use placeholders in templates only.

## Roadmap
- Add SFTP support
- Add retry/backoff and checksum verification
- Add multi-profile configs
- Add background tray mode

# Email Monitor — Design Spec

**Date**: 2026-06-10
**Scope**: Python IMAP-based email monitoring tool, starting with QQ mailbox attachment download.

## Requirements

- Monitor QQ mailbox via IMAP (SSL, imap.qq.com:993)
- Poll every 60 seconds for new (UNSEEN) emails
- Download attachments to local directory, organized by date
- Extensible handler architecture for future features (email classification, webhook callbacks)
- Testing phase: credentials hardcoded, no external dependencies beyond Python stdlib

## Directory Structure

```
email_monitor/
├── main.py              # Entry point
├── config.py             # Email account config (hardcoded)
├── imap_client.py        # IMAP connection, search, fetch emails
├── monitor.py            # 60s polling loop
└── handlers/
    ├── __init__.py       # Handler registry
    └── attachment.py     # Attachment download handler
```

## Component Design

### config.py

Hardcoded constants — server, port, credentials, download path, poll interval. To be migrated to .env/yaml later.

### imap_client.py — ImapClient

Wraps stdlib `imaplib.IMAP4_SSL`. Four public methods:

- `connect()` — SSL connect + login. Raises on failure.
- `search_unseen()` — Returns list of unseen email IDs.
- `fetch_email(email_id)` — Returns dict: `{subject, from_addr, date, body, attachments[]}` where each attachment is `{filename, data}`.
- `mark_seen(email_id)` — Marks email as seen after processing.

### monitor.py — Monitor

- Holds a reference to ImapClient and a list of handlers.
- `start()`: infinite loop — ensure connected, search unseen, for each email run all handlers, mark seen, sleep 60s.
- `_ensure_connected()`: auto-reconnect on connection drop.
- Graceful shutdown on `KeyboardInterrupt` (Ctrl+C).

### handlers/attachment.py — AttachmentHandler

- Extracts attachments from email dict.
- Saves to `{DOWNLOAD_DIR}/{YYYY-MM-DD}/`.
- Deduplicates filenames: `report.pdf` → `report_1.pdf`.
- Logs each saved file.

## Data Flow

```
main.py
  → config (hardcoded values)
  → ImapClient(config)
  → AttachmentHandler(config)
  → Monitor(client, [handlers])
  → monitor.start()
      → connect()
      → loop:
          search_unseen() → [email_ids]
          for each id:
              fetch_email() → email dict
              handler.handle(email_dict)  # save attachments
              mark_seen(id)
          sleep(60)
```

## Error Handling

| Scenario | Behavior |
|----------|----------|
| Connection failure | Log error, wait, retry next cycle |
| IMAP search error | Log and skip this cycle |
| Single attachment save failure | Log, skip that attachment, continue |
| Ctrl+C | Graceful disconnect and exit |

## Dependencies

- `imaplib` (stdlib)
- `email` (stdlib)
- `ssl` (stdlib)
- No third-party packages required.

## Future Extension Points

- Replace hardcoded config with .env/yaml
- Add `handlers/classifier.py` for email classification
- Add `handlers/webhook.py` for callback to external systems
- Add multi-mailbox support (163, Gmail, etc.)
- Switch to IMAP IDLE for real-time monitoring

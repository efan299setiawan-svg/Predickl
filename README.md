# KINGADIB Bot

Telegram bot Python + Rule Engine + JSON memory + Groq fallback.

## Railway variables
TELEGRAM_BOT_TOKEN, GROQ_API_KEY, GROQ_MODEL (optional), PORT (optional), ENABLE_MINUTE_RULE=false.

## Commands
/start /pred [data] /rekap [device] /stats /history /gacor [device] /waspada /stop /reset

## Input
`IP13 32 B`

`Device: IP13 | Mode: Safari | LD: 32 | LW: B`

## Rekap
```text
REKAP DEV: RENSA IP 15
GAME 01: B 2-0 | M1 32 M2 38
GAME 02: K 2-1 | M1 27 M2 33 M3 26
```

Minute rules are disabled by default. Confidence is an internal signal-strength score, not a guarantee for random outcomes.
